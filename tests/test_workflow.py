import asyncio
import io
import json
import time
import zipfile

import httpx
import opentimelineio as otio
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from p201.adapters import ComfyUIAdapter, inject_workflow
from p201.app import create_app
from p201.compiler import compile_prompt, demo_project
from p201.exporter import import_archive, render_preview
from p201.models import GenerationRun, ProjectSpec, StyleSpec, TechnicalQC, TimelineClip
from p201.store import ConflictError, Store


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        yield client


def demo(client):
    response = client.post("/api/demo")
    assert response.status_code == 201, response.text
    return response.json()


def test_static_update_cache_and_compare_assets(client):
    from p201 import __version__

    page = client.get("/")
    assert page.headers["cache-control"] == "no-cache"
    for path in ("style.css", "compare.js", "app.js"):
        url = f"/{path}?v={__version__}"
        assert url in page.text
        response = client.get(url)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-cache"


def wait_for_takes(client, project_id, expected=1):
    for _ in range(100):
        p = client.get(f"/api/projects/{project_id}").json()
        if len(p["takes"]) >= expected:
            return p
        time.sleep(0.03)
    pytest.fail(f"Mock generation did not finish: {p['runs']}")


def test_production_roundtrip_and_revision_conflict(client):
    p = demo(client)
    base = f"/api/projects/{p['project_id']}"
    shot_id = p["shots"][0]["shot_id"]
    p["shots"][0]["generation"]["candidate_count"] = 2
    save = client.put(base, json=p)
    assert save.status_code == 200, save.text
    p = save.json()
    assert client.put(base, json={**p, "revision": 1}).status_code == 409
    response = client.post(
        base + f"/shots/{shot_id}/generate", json={"adapter": "mock", "revision": p["revision"]}
    )
    assert response.status_code == 202, response.text
    p = wait_for_takes(client, p["project_id"], 2)
    assert all(r["status"] == "succeeded" for r in p["runs"])
    take_id = p["takes"][0]["take_id"]
    review = client.post(
        base + f"/shots/{shot_id}/review",
        json={"take_id": take_id, "decision": "approve", "revision": p["revision"]},
    )
    assert review.status_code == 200, review.text
    p = review.json()
    assert p["shots"][0]["approved_take_id"] == take_id
    assert p["shots"][0]["status"] == "final"
    timeline = client.get(base + "/export/otio")
    assert timeline.status_code == 200
    parsed = otio.adapters.read_from_string(timeline.text, "otio_json")
    assert len(parsed.tracks[0]) == 4
    assert parsed.tracks[0][0].media_reference.target_url.startswith("media/")
    archive = client.get(base + "/export/zip")
    assert archive.status_code == 200
    restored = client.post("/api/import", files={"file": ("backup.zip", archive.content, "application/zip")})
    assert restored.status_code == 201, restored.text
    restored = restored.json()
    assert restored["project_id"] != p["project_id"]
    assert restored["takes"][0]["media_id"] != p["takes"][0]["media_id"]
    assert client.get("/api/media/" + restored["takes"][0]["media_id"]).status_code == 200
    history = client.get(base + "/revisions").json()
    assert len(history) >= 5
    recovered = client.post(base + "/restore/1", json={"revision": p["revision"]})
    assert recovered.status_code == 200, recovered.text
    assert recovered.json()["takes"] == []
    assert recovered.json()["revision"] > p["revision"]


def test_manual_import_and_mismatched_review(client):
    p = demo(client)
    base = f"/api/projects/{p['project_id']}"
    shot_id = p["shots"][0]["shot_id"]
    output = io.BytesIO()
    Image.new("RGB", (64, 64), "red").save(output, format="PNG")
    upload = client.post("/api/media", files={"file": ("frame.png", output.getvalue(), "image/png")})
    assert upload.status_code == 201
    media_id = upload.json()["id"]
    result = client.post(
        base + f"/shots/{shot_id}/takes",
        json={"media_id": media_id, "label": "External frame", "revision": p["revision"]},
    )
    assert result.status_code == 201, result.text
    p = result.json()
    wrong = client.post(
        base + f"/shots/{p['shots'][1]['shot_id']}/review",
        json={"take_id": p["takes"][0]["take_id"], "decision": "approve", "revision": p["revision"]},
    )
    assert wrong.status_code == 422
    assert (
        client.post("/api/media", files={"file": ("active.svg", b"<svg/>", "image/svg+xml")}).status_code
        == 422
    )


def test_generation_approval_and_config_guards(client):
    p = demo(client)
    base = f"/api/projects/{p['project_id']}"
    sid = p["shots"][0]["shot_id"]
    blocked = client.post(
        base + f"/shots/{sid}/generate", json={"adapter": "comfyui", "revision": p["revision"]}
    )
    assert blocked.status_code == 409
    p = client.post(base + f"/shots/{sid}/approve", json={"revision": p["revision"]}).json()
    no_config = client.post(
        base + f"/shots/{sid}/generate", json={"adapter": "comfyui", "revision": p["revision"]}
    )
    assert no_config.status_code == 422
    assert client.put("/api/settings/comfyui", json={"base_url": "file:///etc/passwd"}).status_code == 422
    assert (
        client.put(
            "/api/settings/comfyui", json={"base_url": "http://user:password@localhost:8188"}
        ).status_code
        == 422
    )


def test_graph_integrity_and_style_inheritance():
    p = demo_project()
    shot = p.shots[0]
    p.style.palette = "project palette"
    p.sequences[0].style_override.palette = "sequence palette"
    p.scenes[0].style_override.palette = "scene palette"
    # Explicit style asset is above scene; per-shot override is highest.
    p.assets[-1].style = StyleSpec(palette="asset palette")
    shot.style_override = StyleSpec(palette="shot palette")
    result = compile_prompt(p, shot)
    assert result["style"]["palette"] == "shot palette"
    assert "asset palette" not in result["prompt"]
    data = p.model_dump()
    data["shots"][0]["scene_id"] = "missing"
    with pytest.raises(ValueError):
        ProjectSpec.model_validate(data)
    data = p.model_dump()
    data["shots"][0]["characters"] = ["ENV_LONDON_ALLEY"]
    with pytest.raises(ValueError):
        ProjectSpec.model_validate(data)


def test_planner_is_preview_until_apply(client):
    p = demo(client)
    base = f"/api/projects/{p['project_id']}"
    body = {
        "script": "EXT. ALLEY — NIGHT\nFog drifts. Edmund looks up.",
        "shot_seconds": 3,
        "revision": p["revision"],
    }
    preview = client.post(base + "/plan", json=body)
    assert preview.status_code == 200, preview.text
    assert preview.json()["planner"] == "deterministic_baseline"
    assert len(client.get(base).json()["shots"]) == 4
    applied = client.post(base + "/plan", json={**body, "apply": True})
    assert applied.status_code == 200, applied.text
    assert len(applied.json()["project"]["shots"]) > 4


def test_sqlite_persistence_and_compare_swap(tmp_path):
    store = Store(tmp_path)
    p = store.save(demo_project(), create=True)
    stale = p.model_copy(deep=True)
    p.title = "Changed"
    store.save(p)
    with pytest.raises(ConflictError):
        store.save(stale)
    assert Store(tmp_path).get(p.project_id).title == "Changed"


def test_comfy_contract_and_non_global_cancel():
    calls = []

    def handler(request):
        calls.append(request.url.path)
        if request.url.path == "/prompt":
            assert json.loads(request.content)["prompt"]["6"]["inputs"]["text"] == "compiled prompt"
            return httpx.Response(200, json={"prompt_id": "job-1", "node_errors": {}})
        if request.url.path == "/history/job-1":
            return httpx.Response(
                200,
                json={
                    "job-1": {
                        "status": {"completed": True},
                        "outputs": {"9": {"images": [{"filename": "image.png", "type": "output"}]}},
                    }
                },
            )
        if request.url.path == "/view":
            return httpx.Response(200, content=b"png-output")
        if request.url.path == "/queue":
            return httpx.Response(200, json={"queue_running": [[0, "job-1", {}, {}]], "queue_pending": []})
        pytest.fail("Unexpected route " + request.url.path)

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            adapter = ComfyUIAdapter("http://comfy.test", client)
            template = {"6": {"class_type": "CLIPTextEncode", "inputs": {"text": "original"}}}
            graph = inject_workflow(
                template,
                [{"node_id": "6", "input": "text", "source": "prompt"}],
                {"prompt": "compiled prompt"},
            )
            assert template["6"]["inputs"]["text"] == "original"
            job = await adapter.submit({"workflow": graph, "run_id": "run-1"})
            assert (await adapter.status(job))["status"] == "succeeded"
            assert (await adapter.collect(job))[0]["content"] == b"png-output"
            with pytest.raises(ValueError, match="running"):
                await adapter.cancel(job)

    asyncio.run(run())
    assert "/interrupt" not in calls


def test_archive_rejects_traversal(tmp_path):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as z:
        z.writestr("project.json", demo_project().model_dump_json())
        z.writestr(
            "manifest.json",
            json.dumps(
                {
                    "format": "p201-backup-1",
                    "media": [
                        {"stored_name": "../escape.png", "filename": "escape.png", "id": "bad", "size": 0}
                    ],
                }
            ),
        )
    with pytest.raises(ValueError, match="path"):
        import_archive(Store(tmp_path), output.getvalue())
    assert not (tmp_path.parent / "escape.png").exists()


def test_origin_and_documentation(client):
    assert client.post("/api/demo", headers={"Origin": "https://attacker.example"}).status_code == 403
    assert client.get("/api/health", headers={"Host": "attacker.example"}).status_code == 400
    assert client.get("/").status_code == 200
    assert "ShotSpec" in client.get("/api/schemas").json()
    assert client.get("/openapi.json").status_code == 200


def test_real_silent_preview(tmp_path):
    store = Store(tmp_path)
    p = demo_project()
    p.timeline.clips = [TimelineClip(shot_id=p.shots[0].shot_id, duration=0.5)]
    result = render_preview(store, p)
    assert result.exists() and result.stat().st_size > 1000
    import imageio_ffmpeg

    reader = imageio_ffmpeg.read_frames(str(result))
    metadata = next(reader)
    assert metadata["size"] == (1280, 720)
    assert metadata["duration"] >= 0.45
    reader.close()
    from p201.qc import inspect_media

    measured = inspect_media(result, "video/mp4", p.shots[0])
    assert measured["measurements"]["fps"] == 24
    assert measured["measurements"]["width"] == 1280
    assert any(check["name"] == "decode" and check["status"] == "pass" for check in measured["checks"])
    assert any(check["name"] == "duration" and check["status"] == "warning" for check in measured["checks"])


def test_restart_preserves_confirmed_jobs_and_marks_interrupted_work(tmp_path):
    store = Store(tmp_path)
    p = demo_project()
    p.runs.extend(
        [
            GenerationRun(shot_id=p.shots[0].shot_id, adapter="comfyui", status="running"),
            GenerationRun(
                shot_id=p.shots[1].shot_id,
                adapter="comfyui",
                status="running",
                provider_job_id="confirmed-job",
            ),
        ]
    )
    p = store.save(p, create=True)
    store.set_setting("EXPORT_interrupted", {"status": "running", "project_id": p.project_id, "revision": 1})
    with TestClient(create_app(tmp_path)) as client:
        restored = client.get(f"/api/projects/{p.project_id}").json()
        assert restored["runs"][0]["status"] == "failed"
        assert "restarted" in restored["runs"][0]["error"]
        assert restored["runs"][1]["status"] == "running"
        assert restored["runs"][1]["provider_job_id"] == "confirmed-job"
        jobs = client.get(f"/api/projects/{p.project_id}/exports").json()
        assert jobs[0]["status"] == "failed"
        assert "path" not in jobs[0]


def test_generation_keeps_input_snapshot(client):
    p = demo(client)
    base = f"/api/projects/{p['project_id']}"
    sid = p["shots"][0]["shot_id"]
    client.post(
        base + f"/shots/{sid}/generate", json={"adapter": "mock", "revision": p["revision"]}
    ).raise_for_status()
    result = wait_for_takes(client, p["project_id"])
    run = result["runs"][0]
    assert run["workflow_snapshot"]["shot"]["shot_id"] == sid
    assert run["workflow_snapshot"]["project_revision"] == p["revision"]
    assert run["workflow_snapshot"]["asset_versions"]["CHAR_EDMUND"] == 1
    assert result["takes"][0]["mime_type"] == "image/png"


def test_missing_storyboards_and_measured_qc(client):
    p = demo(client)
    base = f"/api/projects/{p['project_id']}"
    batch = client.post(base + "/storyboards", json={"revision": p["revision"]})
    assert batch.status_code == 202, batch.text
    assert len(batch.json()["run_ids"]) == 4
    p = wait_for_takes(client, p["project_id"], 4)
    result = client.post(base + f"/takes/{p['takes'][0]['take_id']}/qc")
    assert result.status_code == 200, result.text
    qc = result.json()["takes"][0]["technical_qc"]
    assert qc["measurements"]["width"] == 1280
    assert qc["verdict"] == "pass"
    assert any(check["name"] == "decode" and check["status"] == "pass" for check in qc["checks"])
    p = result.json()
    again = client.post(base + "/storyboards", json={"revision": p["revision"]})
    assert again.json()["run_ids"] == []


def test_qc_reports_real_mismatch_and_corrupt_media(tmp_path):
    from p201.qc import inspect_media

    shot = demo_project().shots[0]
    path = tmp_path / "square.png"
    Image.new("RGB", (64, 64), "red").save(path)
    qc = inspect_media(path, "image/png", shot)
    assert qc["verdict"] == "warning"
    assert any(check["name"] == "aspect_ratio" and check["status"] == "warning" for check in qc["checks"])
    path.write_bytes(b"not actually an image")
    assert inspect_media(path, "image/png", shot)["verdict"] == "fail"


def test_retry_keeps_original_prompt_and_snapshot(client):
    p = demo(client)
    base = f"/api/projects/{p['project_id']}"
    sid = p["shots"][0]["shot_id"]
    response = client.post(
        base + f"/shots/{sid}/generate", json={"adapter": "manual", "revision": p["revision"]}
    )
    run_id = response.json()["run_ids"][0]
    for _ in range(100):
        p = client.get(base).json()
        if p["runs"][0]["status"] == "awaiting_import":
            break
        time.sleep(0.02)
    p = client.post(base + f"/runs/{run_id}/cancel").json()
    assert p["runs"][0]["status"] == "cancelled"
    retried = client.post(base + f"/runs/{run_id}/retry", json={"revision": p["revision"]})
    assert retried.status_code == 202, retried.text
    p = client.get(base).json()
    assert p["runs"][1]["prompt"] == p["runs"][0]["prompt"]
    assert p["runs"][1]["workflow_snapshot"]["retry_of"] == run_id


def test_qc_protocol_rejects_invalid_verdict():
    with pytest.raises(ValueError):
        TechnicalQC(verdict="perfect", checks=[])
    with pytest.raises(ValueError):
        TechnicalQC(verdict="pass", checks=[{"name": "decode", "status": "invented", "detail": "bad"}])
