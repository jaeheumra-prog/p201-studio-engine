from __future__ import annotations

import asyncio
import json
import os
import zipfile
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .adapters import ComfyUIAdapter, ManualAdapter, MockAdapter, prepare_comfy
from .audio import probe_audio, resolve_duration
from .blender import (
    BlenderAdapter,
    check_blender,
    discover_blender,
    export_job_bundle,
    job_request,
    validate_executable,
)
from .compiler import compile_prompt, demo_project, plan_script, route
from .exporter import archive_project, export_otio, import_archive, media_ids, render_preview
from .models import (
    SCHEMAS,
    AssetSpec,
    AudioSpec,
    GenerationRun,
    ProjectSpec,
    Protocol,
    ReviewSpec,
    SceneSpec,
    SequenceSpec,
    ShotSpec,
    TakeSpec,
    now,
    uid,
)
from .planner import PlannerConfig, PlannerDraft, config_token, plan_with_llm, request_json
from .qc import inspect_media
from .store import ConflictError, Store


class CreateProject(Protocol):
    title: str = Field(min_length=1, max_length=200)
    logline: str = ""


class PlanRequest(Protocol):
    script: str = Field(min_length=1, max_length=100000)
    shot_seconds: float = Field(default=4, gt=0, le=120)
    apply: bool = False
    revision: int = Field(ge=1)
    planner: Literal["baseline", "llm"] = "baseline"
    allow_external: bool = False
    planner_config_token: str | None = None


class GenerateRequest(Protocol):
    adapter: str = "mock"
    revision: int = Field(ge=1)


class ImportTake(Protocol):
    media_id: str
    label: str = Field(default="Imported take", max_length=200)
    run_id: str | None = None
    revision: int = Field(ge=1)


class ReviewRequest(Protocol):
    take_id: str
    decision: str
    notes: str = ""
    preserve: list[str] = Field(default_factory=list)
    change: list[str] = Field(default_factory=list)
    revision: int = Field(ge=1)


class RevisionRequest(Protocol):
    revision: int = Field(ge=1)


class ComfyConfig(Protocol):
    base_url: str = "http://127.0.0.1:8188"
    workflow: dict = Field(default_factory=dict)
    bindings: list[dict[str, str]] = Field(default_factory=list)


class AudioPlacement(Protocol):
    audio: AudioSpec
    revision: int = Field(ge=1)


class BlenderConfig(Protocol):
    executable: str | None = None
    width: int = Field(default=640, ge=256, le=1280)
    samples: int = Field(default=8, ge=1, le=32)
    frames: int = Field(default=1, ge=1, le=8)
    timeout: int = Field(default=240, ge=30, le=600)


def create_app(data_dir: Path | None = None):
    store = Store(data_dir or Path(os.environ.get("P201_DATA_DIR", "data")))
    tasks: dict[str, asyncio.Task] = {}
    refreshing: set[str] = set()
    blender = BlenderAdapter(store)

    def blender_config():
        config = store.setting("blender", BlenderConfig().model_dump())
        if not config.get("executable"):
            config["executable"] = discover_blender()
        return config

    @asynccontextmanager
    async def lifespan(app):
        # An uncertain external submission is never retried automatically (avoids duplicate charges).
        for item in store.list_projects():
            with store.lock:
                project = store.get(item["project_id"])
                changed = False
                for run in project.runs:
                    if run.status in {"queued", "running"} and (
                        not run.provider_job_id or run.adapter == "blender"
                    ):
                        run.status, run.error = (
                            "failed",
                            "Application restarted before submission was confirmed. Review before retrying.",
                        )
                        run.updated_at = now()
                        changed = True
                if changed:
                    store.save(project)
        for job in store.exports():
            if job["status"] == "running":
                store.set_setting(
                    job["export_id"],
                    {
                        **job,
                        "status": "failed",
                        "error": "Application restarted during preview. Render again.",
                    },
                )
        yield
        await blender.shutdown()
        for task in tasks.values():
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks.values(), return_exceptions=True)

    app = FastAPI(title="P201 Studio Engine", version=__version__, lifespan=lifespan)
    app.state.store = store
    hosts = ["localhost", "127.0.0.1", "[::1]", "testserver"]
    hosts += [h.strip() for h in os.environ.get("P201_ALLOWED_HOSTS", "").split(",") if h.strip()]
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @app.middleware("http")
    async def local_origin(request: Request, call_next):
        if request.method in {"POST", "PUT", "DELETE", "PATCH"}:
            origin = request.headers.get("origin")
            if origin and urlparse(origin).netloc != request.headers.get("host"):
                return JSONResponse({"detail": "Cross-origin writes are not allowed"}, status_code=403)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        if request.url.path in {"/", "/index.html", "/app.js", "/compare.js", "/style.css"}:
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=404)

    @app.exception_handler(ConflictError)
    async def conflict(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=409)

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=422)

    @app.exception_handler(httpx.HTTPError)
    async def upstream_error(request, exc):
        return JSONResponse({"detail": "ComfyUI connection failed: " + str(exc)}, status_code=502)

    def get_shot(project, shot_id):
        shot = next((s for s in project.shots if s.shot_id == shot_id), None)
        if not shot:
            raise KeyError("Shot not found")
        return shot

    def checked_project(project_id, revision):
        project = store.get(project_id)
        if project.revision != revision:
            raise ConflictError("Project changed. Reload before saving.")
        return project

    def launch(key, coroutine):
        task = asyncio.create_task(coroutine)
        tasks[key] = task
        task.add_done_callback(lambda done: tasks.pop(key, None))

    def update_run(project_id, run_id, **changes):
        with store.lock:
            project = store.get(project_id)
            run = next((r for r in project.runs if r.run_id == run_id), None)
            if run is None:
                return None
            if run.status == "cancelled":
                return run
            for key, value in changes.items():
                setattr(run, key, value)
            run.updated_at = now()
            if run.status in {"failed", "cancelled"}:
                shot = get_shot(project, run.shot_id)
                active = any(
                    r.shot_id == run.shot_id and r.status in {"queued", "running"} for r in project.runs
                )
                if not active and shot.status == "generating":
                    previous = run.workflow_snapshot.get("shot", {}).get("status", "planned")
                    shot.status = previous if previous != "generating" else "planned"
            store.save(project)
            return run

    async def execute(project_id, shot_id, run_id):
        try:
            project = store.get(project_id)
            run = next(r for r in project.runs if r.run_id == run_id)
            shot = ShotSpec.model_validate(run.workflow_snapshot["shot"])
            project.title = run.workflow_snapshot["project_title"]
            if run.status == "cancelled":
                return
            if run.adapter == "manual":
                update_run(project_id, run_id, status="awaiting_import")
                return
            update_run(project_id, run_id, status="running")
            if run.adapter == "mock":
                content = await run_in_threadpool(MockAdapter.storyboard, project, shot, run.seed)
                media = store.add_media(f"{shot_id}_{run.seed}.png", content)
                with store.lock:
                    project = store.get(project_id)
                    current = next(r for r in project.runs if r.run_id == run_id)
                    if current.status == "cancelled":
                        return
                    project.takes.append(
                        TakeSpec(
                            shot_id=shot_id,
                            run_id=run_id,
                            media_id=media["id"],
                            mime_type=media["mime"],
                            label=f"Mock / seed {run.seed}",
                            provider="mock",
                            prompt=run.prompt,
                            seed=run.seed,
                        )
                    )
                    current.status, current.cost, current.updated_at = "succeeded", 0, now()
                    get_shot(project, shot_id).status = "review"
                    store.save(project)
            elif run.adapter == "blender":
                config = run.workflow_snapshot["config"]
                update_run(project_id, run_id, provider_job_id=run_id)
                await blender.submit(
                    {"run_id": run_id, "config": config, "job": job_request(project, shot, config)}
                )
                files = await blender.collect(run_id)
                imported = [(item, store.add_media(item["filename"], item["content"])) for item in files]
                with store.lock:
                    current_project = store.get(project_id)
                    current = next(r for r in current_project.runs if r.run_id == run_id)
                    if current.status == "cancelled":
                        return
                    for item, media in imported:
                        if item["role"] == "rgb":
                            current_project.takes.append(
                                TakeSpec(
                                    shot_id=shot_id,
                                    run_id=run_id,
                                    media_id=media["id"],
                                    mime_type=media["mime"],
                                    label=f"Blender previs / frame {item['frame']}",
                                    provider="blender",
                                    prompt=run.prompt,
                                    seed=run.seed,
                                )
                            )
                    current_project.assets.append(
                        AssetSpec(
                            kind="3d",
                            name=f"{shot_id} / Blender control pack",
                            description="Generic previs geometry. Multilayer EXR contains Depth, Normal and IndexOB; model-specific conversion required.",
                            references=[media["id"] for _, media in imported],
                            reference_roles={
                                media["id"]: item["role"]
                                + (f" / frame {item['frame']}" if "frame" in item else "")
                                for item, media in imported
                            },
                            tags=["blender", "previs", "multilayer-exr"],
                        )
                    )
                    current.status, current.cost, current.updated_at = "succeeded", 0, now()
                    get_shot(current_project, shot_id).status = "review"
                    store.save(current_project)
            else:
                config = run.workflow_snapshot["config"]
                adapter, workflow = await prepare_comfy(store, run, shot, config, {})
                # Persist exact submitted graph so a configuration edit cannot alter run provenance.
                snapshot = {**run.workflow_snapshot, "submitted_workflow": workflow}
                update_run(project_id, run_id, workflow_snapshot=snapshot)
                job_id = await adapter.submit({"workflow": workflow, "run_id": run_id})
                update_run(project_id, run_id, provider_job_id=job_id)
        except Exception as exc:  # noqa: BLE001 -- provider failures must be persisted at the job boundary
            update_run(project_id, run_id, status="failed", error=str(exc)[:3000])

    async def refresh_run(project_id, run_id):
        if run_id in refreshing:
            return
        refreshing.add(run_id)
        try:
            project = store.get(project_id)
            run = next((r for r in project.runs if r.run_id == run_id), None)
            if not run:
                raise KeyError("Run not found")
            if run.adapter != "comfyui" or run.status not in {"running", "queued"} or not run.provider_job_id:
                return
            adapter = ComfyUIAdapter(run.workflow_snapshot["config"]["base_url"])
            status = await adapter.status(run.provider_job_id)
            if status["status"] == "failed":
                update_run(project_id, run_id, status="failed", error=status.get("error"))
            elif status["status"] == "succeeded":
                files = await adapter.collect(run.provider_job_id)
                media = [store.add_media(f["filename"], f["content"]) for f in files]
                with store.lock:
                    project = store.get(project_id)
                    current = next(r for r in project.runs if r.run_id == run_id)
                    if current.status == "cancelled":
                        return
                    for item in media:
                        if item["mime"].startswith(("image/", "video/")):
                            project.takes.append(
                                TakeSpec(
                                    shot_id=run.shot_id,
                                    run_id=run_id,
                                    media_id=item["id"],
                                    mime_type=item["mime"],
                                    label=item["filename"],
                                    provider="comfyui",
                                    prompt=run.prompt,
                                    seed=run.seed,
                                )
                            )
                    current.status, current.updated_at = "succeeded", now()
                    get_shot(project, run.shot_id).status = "review"
                    store.save(project)
        finally:
            refreshing.discard(run_id)

    @app.get("/api/health")
    def health():
        return {"status": "ok", "version": __version__, "mode": "local", "data_dir": str(store.root)}

    @app.get("/api/schemas")
    def schemas():
        return {name: model.model_json_schema() for name, model in SCHEMAS.items()}

    @app.get("/api/projects")
    def projects():
        return store.list_projects()

    @app.post("/api/projects", status_code=201)
    def create(body: CreateProject):
        seq = SequenceSpec()
        scene = SceneSpec(sequence_id=seq.sequence_id)
        return store.save(
            ProjectSpec(title=body.title, logline=body.logline, sequences=[seq], scenes=[scene]), create=True
        )

    @app.post("/api/demo", status_code=201)
    def demo():
        return store.save(demo_project(), create=True)

    @app.get("/api/projects/{project_id}")
    def project(project_id: str):
        return store.get(project_id)

    @app.put("/api/projects/{project_id}")
    def save(project_id: str, body: ProjectSpec):
        if body.project_id != project_id:
            raise ValueError("Project ID mismatch")
        for media_id in media_ids(body):
            store.media(media_id)
        # Provenance/review history belongs to dedicated endpoints, not the generic editor.
        with store.lock:
            current = checked_project(project_id, body.revision)
            if body.runs != current.runs or body.takes != current.takes or body.reviews != current.reviews:
                raise ValueError(
                    "Use generation, import and review actions to modify run/take/review history"
                )
            active_shots = {r.shot_id for r in current.runs if r.status in {"queued", "running"}}
            existing_shots = {s.shot_id: s for s in current.shots}
            if any(s.shot_id in active_shots and s != existing_shots[s.shot_id] for s in body.shots):
                raise ConflictError("Wait for the active generation before editing this shot")
            return store.save(body)

    @app.get("/api/projects/{project_id}/revisions")
    def revisions(project_id: str):
        store.get(project_id)
        return store.revisions(project_id)

    @app.post("/api/projects/{project_id}/restore/{revision}")
    def restore(project_id: str, revision: int, body: RevisionRequest):
        with store.lock:
            current = checked_project(project_id, body.revision)
            if any(run.status in {"queued", "running"} for run in current.runs):
                raise ConflictError(
                    "Finish or cancel active generations before restoring an earlier revision"
                )
            return store.restore(project_id, revision)

    @app.post("/api/projects/{project_id}/plan")
    async def plan(project_id: str, body: PlanRequest):
        with store.lock:
            p = checked_project(project_id, body.revision)
        if body.planner == "llm":
            if body.apply:
                raise ValueError("Preview the LLM draft and apply its preview ID; do not generate it twice")
            if not body.allow_external:
                raise ValueError("Confirm sending this script and project text to the configured planner")
            config = PlannerConfig.model_validate(store.setting("planner", PlannerConfig().model_dump()))
            if body.planner_config_token != config_token(config):
                raise ConflictError("Planner settings changed. Review the destination and try again.")
            result = await plan_with_llm(p, body.script, body.shot_seconds, config)
        else:
            result = plan_script(p, body.script, body.shot_seconds)
        with store.lock:
            p = checked_project(project_id, body.revision)
            if body.apply:
                p.script = body.script
                p.sequences += [SequenceSpec.model_validate(v) for v in result["sequences"]]
                p.scenes += [SceneSpec.model_validate(v) for v in result["scenes"]]
                p.shots += [ShotSpec.model_validate(v) for v in result["shots"]]
                result["project"] = store.save(p)
            else:
                result["preview_id"] = uid("PLAN")
                store.set_setting(
                    "plan_preview:" + project_id,
                    {
                        "preview_id": result["preview_id"],
                        "revision": p.revision,
                        "script": body.script,
                        "result": result,
                        "created_at": now(),
                    },
                )
            return result

    @app.post("/api/projects/{project_id}/plan/previews/{preview_id}/apply")
    def apply_plan_preview(project_id: str, preview_id: str, body: RevisionRequest):
        with store.lock:
            p = checked_project(project_id, body.revision)
            preview = store.setting("plan_preview:" + project_id, None)
            if not preview or preview["preview_id"] != preview_id:
                raise ConflictError("This preview was replaced or already applied. Generate a new preview.")
            if preview["revision"] != p.revision:
                raise ConflictError("Project changed after planning. Generate a new preview.")
            result = preview["result"]
            p.script = preview["script"]
            p.sequences += [SequenceSpec.model_validate(v) for v in result["sequences"]]
            p.scenes += [SceneSpec.model_validate(v) for v in result["scenes"]]
            p.shots += [ShotSpec.model_validate(v) for v in result["shots"]]
            record = store.add_media(
                preview_id + ".json",
                json.dumps(
                    {
                        "format": "p201-planning-record-1",
                        "created_at": preview["created_at"],
                        "source_revision": preview["revision"],
                        "script": preview["script"],
                        "result": result,
                    },
                    ensure_ascii=False,
                    indent=2,
                ).encode("utf-8"),
            )
            p.assets.append(
                AssetSpec(
                    kind="workflow",
                    name=("Planning record · " + result.get("model", result["planner"]))[:200],
                    description="Accepted shot planning draft, source revision and reported token usage. Not an executable model workflow.",
                    tags=["planning", result["planner"]],
                    references=[record["id"]],
                    reference_roles={record["id"]: "planning_record"},
                )
            )
            saved = store.save(p)
            store.set_setting("plan_preview:" + project_id, None)
            return {"project": saved, "planner": result["planner"]}

    @app.get("/api/settings/planner")
    def get_planner():
        config = PlannerConfig.model_validate(store.setting("planner", PlannerConfig().model_dump()))
        return {
            **config.model_dump(),
            "key_ready": bool(os.environ.get(config.api_key_env)),
            "config_token": config_token(config),
        }

    @app.get("/api/planner/schema")
    def planner_schema():
        return PlannerDraft.model_json_schema()

    @app.put("/api/settings/planner")
    def save_planner(body: PlannerConfig):
        store.set_setting("planner", body.model_dump())
        return body

    @app.post("/api/settings/planner/test")
    async def test_planner(body: PlannerConfig):
        result = await request_json(body, "GET", "/models")
        if not isinstance(result, dict) or not isinstance(result.get("data"), list):
            raise ValueError("Planner models response needs a data array")  # noqa: TRY004
        return {
            "connected": True,
            "models": [
                item["id"][:200]
                for item in result["data"][:100]
                if isinstance(item, dict) and isinstance(item.get("id"), str)
            ],
        }

    @app.get("/api/projects/{project_id}/shots/{shot_id}/compile")
    def compile_shot(project_id: str, shot_id: str, adapter: str = "mock"):
        p = store.get(project_id)
        shot = get_shot(p, shot_id)
        return {**compile_prompt(p, shot, adapter), "routing": route(shot)}

    @app.post("/api/projects/{project_id}/shots/{shot_id}/approve")
    def approve(project_id: str, shot_id: str, body: RevisionRequest):
        with store.lock:
            p = checked_project(project_id, body.revision)
            get_shot(p, shot_id).status = "approved"
            return store.save(p)

    @app.get("/api/adapters")
    def adapters():
        return [
            MockAdapter().capabilities(),
            ManualAdapter().capabilities(),
            ComfyUIAdapter("http://127.0.0.1:8188").capabilities(),
            blender.capabilities(),
        ]

    @app.get("/api/settings/blender")
    def get_blender():
        return blender_config()

    @app.put("/api/settings/blender")
    def save_blender(body: BlenderConfig):
        if body.executable:
            validate_executable(body.executable)
        store.set_setting("blender", body.model_dump())
        return body

    @app.post("/api/settings/blender/test")
    async def test_blender(body: BlenderConfig | None = None):
        config = body.model_dump() if body else blender_config()
        return await run_in_threadpool(check_blender, config["executable"] or discover_blender())

    @app.get("/api/projects/{project_id}/shots/{shot_id}/blender-bundle")
    async def blender_bundle(project_id: str, shot_id: str):
        project = store.get(project_id)
        path = await run_in_threadpool(
            export_job_bundle, store, project, get_shot(project, shot_id), blender_config()
        )
        return FileResponse(path, filename=f"{shot_id}_blender_job.zip")

    @app.get("/api/settings/comfyui")
    def comfy_settings():
        return store.setting("comfyui", ComfyConfig().model_dump())

    @app.put("/api/settings/comfyui")
    def save_comfy(body: ComfyConfig):
        parsed = urlparse(body.base_url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Supply an http(s) origin without credentials, query or fragment")
        for binding in body.bindings:
            if set(binding) != {"node_id", "input", "source"}:
                raise ValueError("Each binding needs node_id, input and source")
        store.set_setting("comfyui", body.model_dump())
        return body

    @app.post("/api/settings/comfyui/test")
    async def test_comfy(body: ComfyConfig | None = None):
        config = body.model_dump() if body else store.setting("comfyui", ComfyConfig().model_dump())
        adapter = ComfyUIAdapter(config["base_url"])
        response = await adapter._request("GET", "/system_stats")
        return {"connected": True, "system": response.json()}

    @app.post("/api/projects/{project_id}/shots/{shot_id}/generate", status_code=202)
    async def generate(project_id: str, shot_id: str, body: GenerateRequest):
        if body.adapter not in {"mock", "manual", "comfyui", "blender"}:
            raise ValueError("Unknown adapter")
        with store.lock:
            p = checked_project(project_id, body.revision)
            shot = get_shot(p, shot_id)
            if body.adapter == "comfyui" and shot.status not in {"approved", "final"}:
                raise ConflictError("Approve the shot before external generation")
            if any(r.shot_id == shot_id and r.status in {"queued", "running"} for r in p.runs):
                raise ConflictError("Shot already has an active generation")
            compiled = compile_prompt(p, shot, body.adapter)
            config = (
                blender_config()
                if body.adapter == "blender"
                else store.setting("comfyui", ComfyConfig().model_dump())
            )
            if body.adapter == "blender":
                validate_executable(config["executable"])
            if body.adapter == "comfyui" and not config.get("workflow"):
                raise ValueError("Configure a ComfyUI API workflow first")
            created = []
            for i in range(1 if body.adapter == "blender" else shot.generation.candidate_count):
                run = GenerationRun(
                    shot_id=shot_id,
                    adapter=body.adapter,
                    prompt=compiled["prompt"],
                    negative_prompt=compiled["negative_prompt"],
                    seed=shot.generation.seed + i,
                    workflow_snapshot={
                        "shot": shot.model_dump(),
                        "project_title": p.title,
                        "project_revision": p.revision,
                        "asset_versions": {a.asset_id: a.version for a in p.assets},
                        "references": compiled["references"],
                        **({"config": config} if body.adapter in {"comfyui", "blender"} else {}),
                    },
                )
                p.runs.append(run)
                created.append(run)
            shot.status = "generating"
            store.save(p)
        for run in created:
            launch(run.run_id, execute(project_id, shot_id, run.run_id))
        return {"run_ids": [r.run_id for r in created]}

    @app.post("/api/projects/{project_id}/runs/{run_id}/refresh")
    async def refresh(project_id: str, run_id: str):
        await refresh_run(project_id, run_id)
        return store.get(project_id)

    @app.post("/api/projects/{project_id}/storyboards", status_code=202)
    async def missing_storyboards(project_id: str, body: RevisionRequest):
        with store.lock:
            p = checked_project(project_id, body.revision)
            existing = {take.shot_id for take in p.takes}
            active = {run.shot_id for run in p.runs if run.status in {"queued", "running"}}
            targets = [shot for shot in p.shots if shot.shot_id not in existing | active][:32]
            created = []
            for shot in targets:
                compiled = compile_prompt(p, shot)
                run = GenerationRun(
                    shot_id=shot.shot_id,
                    adapter="mock",
                    prompt=compiled["prompt"],
                    negative_prompt=compiled["negative_prompt"],
                    seed=shot.generation.seed,
                    workflow_snapshot={
                        "shot": shot.model_dump(),
                        "project_title": p.title,
                        "project_revision": p.revision,
                        "asset_versions": {a.asset_id: a.version for a in p.assets},
                        "references": compiled["references"],
                        "batch": "missing_storyboards",
                    },
                )
                p.runs.append(run)
                shot.status = "generating"
                created.append(run)
            if created:
                store.save(p)
        for run in created:
            launch(run.run_id, execute(project_id, run.shot_id, run.run_id))
        return {
            "run_ids": [run.run_id for run in created],
            "note": "One labelled mock frame per missing shot; at most 32 per batch.",
        }

    @app.post("/api/projects/{project_id}/runs/{run_id}/retry", status_code=202)
    async def retry(project_id: str, run_id: str, body: RevisionRequest):
        with store.lock:
            p = checked_project(project_id, body.revision)
            old = next((run for run in p.runs if run.run_id == run_id), None)
            if not old:
                raise KeyError("Run not found")
            if old.status not in {"failed", "cancelled"}:
                raise ConflictError("Only failed or cancelled runs can be retried")
            shot = get_shot(p, old.shot_id)
            if any(run.shot_id == old.shot_id and run.status in {"queued", "running"} for run in p.runs):
                raise ConflictError("Shot already has an active generation")
            if old.adapter == "comfyui" and shot.status not in {"approved", "final"}:
                raise ConflictError("Approve the shot before retrying external generation")
            if "shot" not in old.workflow_snapshot:
                raise ValueError(
                    "This old run has no input snapshot. Start a new generation from the shot board."
                )
            run = GenerationRun(
                shot_id=old.shot_id,
                adapter=old.adapter,
                prompt=old.prompt,
                negative_prompt=old.negative_prompt,
                seed=old.seed,
                workflow_snapshot={**old.workflow_snapshot, "retry_of": old.run_id},
            )
            p.runs.append(run)
            shot.status = "generating"
            store.save(p)
        launch(run.run_id, execute(project_id, run.shot_id, run.run_id))
        return {"run_ids": [run.run_id]}

    @app.post("/api/projects/{project_id}/runs/{run_id}/cancel")
    async def cancel(project_id: str, run_id: str):
        p = store.get(project_id)
        run = next((r for r in p.runs if r.run_id == run_id), None)
        if not run:
            raise KeyError("Run not found")
        if run.status in {"succeeded", "failed", "cancelled"}:
            raise ConflictError("Run is already terminal")
        if run.adapter == "comfyui":
            if not run.provider_job_id:
                raise ConflictError("Submission in progress; wait until job ID is available")
            await ComfyUIAdapter(run.workflow_snapshot["config"]["base_url"]).cancel(run.provider_job_id)
        elif run.adapter == "blender":
            await blender.cancel(run_id)
        update_run(project_id, run_id, status="cancelled")
        return store.get(project_id)

    @app.post("/api/media", status_code=201)
    async def upload(file: Annotated[UploadFile, File()]):
        content = await file.read(512 * 1024 * 1024 + 1)
        if len(content) > 512 * 1024 * 1024:
            raise HTTPException(413, "Maximum upload size is 512 MiB")
        return store.add_media(file.filename or "upload.bin", content, file.content_type)

    @app.get("/api/media/{media_id}")
    def media_file(media_id: str):
        meta = store.media(media_id)
        return FileResponse(
            store.media_path(media_id),
            media_type=meta["mime"],
            headers={"Content-Security-Policy": "default-src 'none'; sandbox"},
        )

    @app.get("/api/media/{media_id}/info")
    def media_info(media_id: str):
        return store.media(media_id)

    @app.get("/api/media/{media_id}/audio-info")
    async def audio_info(media_id: str):
        return await run_in_threadpool(probe_audio, store, media_id)

    @app.post("/api/projects/{project_id}/audio", status_code=201)
    async def add_audio(project_id: str, body: AudioPlacement):
        p = checked_project(project_id, body.revision)
        duration = sum(clip.duration for clip in p.timeline.clips)
        await run_in_threadpool(resolve_duration, store, body.audio, duration)
        with store.lock:
            p = checked_project(project_id, body.revision)
            p.timeline.audio.append(body.audio)
            return store.save(p)

    @app.post("/api/projects/{project_id}/shots/{shot_id}/takes", status_code=201)
    def import_take(project_id: str, shot_id: str, body: ImportTake):
        meta = store.media(body.media_id)
        if not meta["mime"].startswith(("image/", "video/")):
            raise ValueError("Take must be an image or video")
        with store.lock:
            p = checked_project(project_id, body.revision)
            shot = get_shot(p, shot_id)
            run = next((r for r in p.runs if r.run_id == body.run_id), None)
            if body.run_id and (
                not run
                or run.shot_id != shot_id
                or run.adapter != "manual"
                or run.status != "awaiting_import"
            ):
                raise ValueError("Import needs an awaiting manual run for this shot")
            p.takes.append(
                TakeSpec(
                    shot_id=shot_id,
                    media_id=body.media_id,
                    mime_type=meta["mime"],
                    label=body.label,
                    run_id=body.run_id,
                    prompt=run.prompt if run else "",
                    seed=run.seed if run else None,
                )
            )
            if run:
                run.status, run.updated_at = "succeeded", now()
            shot.status = "review"
            return store.save(p)

    @app.post("/api/projects/{project_id}/shots/{shot_id}/review")
    def review(project_id: str, shot_id: str, body: ReviewRequest):
        with store.lock:
            p = checked_project(project_id, body.revision)
            shot = get_shot(p, shot_id)
            review = ReviewSpec(shot_id=shot_id, **body.model_dump(exclude={"revision"}))
            if not any(t.take_id == review.take_id and t.shot_id == shot_id for t in p.takes):
                raise ValueError("Take does not belong to shot")
            p.reviews.append(review)
            if review.decision == "approve":
                shot.approved_take_id, shot.status = review.take_id, "final"
            elif shot.approved_take_id == review.take_id:
                shot.approved_take_id, shot.status = None, "review"
            return store.save(p)

    @app.post("/api/projects/{project_id}/takes/{take_id}/qc")
    async def technical_qc(project_id: str, take_id: str):
        p = store.get(project_id)
        take = next((take for take in p.takes if take.take_id == take_id), None)
        if not take:
            raise KeyError("Take not found")
        inspected_shot = get_shot(p, take.shot_id)
        info = store.media(take.media_id)
        result = await run_in_threadpool(
            inspect_media, store.media_path(take.media_id), info["mime"], inspected_shot
        )
        with store.lock:
            current = store.get(project_id)
            target = next((t for t in current.takes if t.take_id == take_id), None)
            if not target:
                raise ConflictError("Take was removed during inspection")
            target.technical_qc = result
            return store.save(current)

    @app.post("/api/import", status_code=201)
    async def import_project(file: Annotated[UploadFile, File()]):
        content = await file.read(512 * 1024 * 1024 + 1)
        if len(content) > 512 * 1024 * 1024:
            raise HTTPException(413, "Maximum archive size is 512 MiB")
        try:
            if (file.filename or "").lower().endswith(".zip"):
                return await run_in_threadpool(import_archive, store, content)
            p = ProjectSpec.model_validate_json(content)
            from .exporter import media_ids

            if media_ids(p):
                raise ValueError(
                    "Project contains media references. Import a project ZIP including those files."
                )
            p.project_id, p.revision = uid("IMPORT"), 0
            return store.save(p, create=True)
        except (zipfile.BadZipFile, json.JSONDecodeError, ValidationError) as exc:
            raise ValueError("Invalid project file: " + str(exc)) from exc

    @app.get("/api/projects/{project_id}/export/{format}")
    async def export(project_id: str, format: str):
        p = store.get(project_id)
        if format == "json":
            return Response(
                p.model_dump_json(indent=2),
                media_type="application/json",
                headers={"Content-Disposition": f'attachment; filename="{p.project_id}.json"'},
            )
        if format == "zip":
            path = await run_in_threadpool(archive_project, store, p)
            return FileResponse(path, filename=path.name)
        if format == "otio":
            content = await run_in_threadpool(export_otio, store, p)
            return Response(
                content,
                media_type="application/json",
                headers={"Content-Disposition": f'attachment; filename="{p.project_id}.otio"'},
            )
        raise ValueError("Supported exports: json, zip, otio")

    @app.post("/api/projects/{project_id}/preview", status_code=202)
    async def preview(project_id: str):
        p = store.get(project_id)
        if not p.timeline.clips:
            raise ValueError("Add shots to the timeline first")
        running = next((job for job in store.exports(project_id) if job["status"] == "running"), None)
        if running:
            return {"export_id": running["export_id"]}
        job_id = uid("EXPORT")
        metadata = {"project_id": project_id, "revision": p.revision, "created_at": now()}
        store.set_setting(job_id, {"status": "running", **metadata})

        async def render():
            try:
                path = await run_in_threadpool(render_preview, store, p)
                store.set_setting(
                    job_id,
                    {
                        "status": "succeeded",
                        "path": str(path.relative_to(store.exports_dir)),
                        **metadata,
                        "audio_tracks": len(p.timeline.audio),
                        "note": "1280x720 editorial preview with user-provided AAC audio mix."
                        if p.timeline.audio
                        else "Silent 1280x720 editorial preview.",
                    },
                )
            except Exception as exc:  # noqa: BLE001 -- persist export errors instead of losing a background task
                store.set_setting(job_id, {"status": "failed", "error": str(exc)[:3000], **metadata})

        launch(job_id, render())
        return {"export_id": job_id}

    @app.get("/api/projects/{project_id}/exports")
    def project_exports(project_id: str):
        store.get(project_id)
        return [{k: v for k, v in job.items() if k != "path"} for job in store.exports(project_id)]

    @app.get("/api/exports/{export_id}")
    def export_status(export_id: str):
        if not export_id.startswith("EXPORT_"):
            raise KeyError("Export not found")
        status = store.setting(export_id)
        if not status:
            raise KeyError("Export not found")
        return {k: v for k, v in status.items() if k != "path"}

    @app.get("/api/exports/{export_id}/file")
    def export_file(export_id: str):
        if not export_id.startswith("EXPORT_"):
            raise KeyError("Export not found")
        status = store.setting(export_id)
        if not status or status["status"] != "succeeded":
            raise ConflictError("Export is not ready")
        path = (store.exports_dir / status["path"]).resolve()
        if not path.is_relative_to(store.exports_dir):
            raise ValueError("Invalid export path")
        return FileResponse(path, filename="P201_preview.mp4", media_type="video/mp4")

    static = Path(__file__).parent / "static"
    app.mount("/", StaticFiles(directory=static, html=True), name="workspace")
    return app
