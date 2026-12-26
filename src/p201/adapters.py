"""Provider interfaces. No provider credentials or workflow assumptions are embedded."""

from __future__ import annotations

import copy
from abc import ABC, abstractmethod
from io import BytesIO

import httpx
from PIL import Image, ImageDraw, ImageFont

from .models import GenerationRun, ProjectSpec, ShotSpec
from .store import Store


class GenerationAdapter(ABC):
    @abstractmethod
    def capabilities(self) -> dict: ...

    @abstractmethod
    async def submit(self, request: dict) -> str: ...

    @abstractmethod
    async def status(self, job_id: str) -> dict: ...

    @abstractmethod
    async def collect(self, job_id: str) -> list[dict]: ...

    @abstractmethod
    async def cancel(self, job_id: str) -> dict: ...


class MockAdapter(GenerationAdapter):
    def capabilities(self):
        return {
            "id": "mock",
            "label": "Mock storyboard",
            "requires_gpu": False,
            "workflows": [
                "text_to_video",
                "image_to_video",
                "3d_guided",
                "video_to_video",
                "conventional_cg",
            ],
            "output": "Labelled PNG placeholder (silent animatic export available)",
            "cost": 0,
        }

    async def submit(self, request):
        return request["run_id"]

    async def status(self, job_id):
        return {"status": "succeeded"}

    async def collect(self, job_id):
        return []

    async def cancel(self, job_id):
        return {"status": "cancelled"}

    @staticmethod
    def storyboard(project: ProjectSpec, shot: ShotSpec, seed: int) -> bytes:
        width, height = 1280, 720
        img = Image.new("RGB", (width, height), "#111518")
        d = ImageDraw.Draw(img)
        # Geometric camera diagram: deliberately labelled, no simulated generated artwork.
        shade = 35 + seed % 18
        d.rectangle((0, 75, width, 630), fill=(shade, shade + 7, shade + 10))
        d.polygon([(0, 75), (360, 180), (420, 480), (0, 630)], fill="#293037")
        d.polygon([(1280, 75), (920, 180), (860, 480), (1280, 630)], fill="#242c33")
        d.line([(420, 480), (640, 320), (860, 480)], fill="#78828a", width=2)
        if shot.characters:
            close = "close" in shot.camera.shot_size
            x, y, r = 640, (265 if close else 340), (80 if close else 32)
            d.ellipse((x - r, y - r, x + r, y + r), fill="#978975")
            d.polygon(
                [(x - r * 1.5, y + r), (x + r * 1.5, y + r), (x + r * 2, 630), (x - r * 2, 630)],
                fill="#161d23",
            )
        for x in [275, 1005]:
            d.ellipse((x - 9, 230, x + 9, 250), fill="#c6a36a")
        font = ImageFont.load_default(size=26)
        small = ImageFont.load_default(size=19)
        # Pillow's bundled font has limited Unicode: encode labels for a stable placeholder.
        clean = lambda s: s.encode("ascii", "replace").decode()
        d.text((35, 22), clean(f"P201  /  {project.title}  /  {shot.shot_id}"), fill="#f3efe6", font=font)
        d.text(
            (35, 650),
            clean(f"MOCK STORYBOARD  |  {shot.camera.shot_size}  |  {shot.duration:g}s  |  seed {seed}"),
            fill="#c5b493",
            font=small,
        )
        out = BytesIO()
        img.save(out, format="PNG")
        return out.getvalue()


class ManualAdapter(MockAdapter):
    def capabilities(self):
        return {
            "id": "manual",
            "label": "Manual import",
            "requires_gpu": False,
            "workflows": [
                "text_to_video",
                "image_to_video",
                "3d_guided",
                "video_to_video",
                "conventional_cg",
            ],
            "output": "User-provided media",
            "cost": None,
        }

    async def status(self, job_id):
        return {"status": "awaiting_import"}


def inject_workflow(template: dict, bindings: list[dict], values: dict):
    workflow = copy.deepcopy(template)
    if not workflow or not all(isinstance(node, dict) and "class_type" in node for node in workflow.values()):
        raise ValueError("Supply a ComfyUI API-format workflow, not the editor graph export")
    allowed = {
        "prompt",
        "negative_prompt",
        "seed",
        "duration",
        "fps",
        "start_frame",
        "end_frame",
        "depth",
        "pose",
        "source_video",
    }
    for binding in bindings:
        node_id = str(binding["node_id"])
        field = binding["input"]
        source = binding["source"]
        if (
            source not in allowed
            or node_id not in workflow
            or field not in workflow[node_id].get("inputs", {})
        ):
            raise ValueError(f"Invalid workflow binding: {binding}")
        if values.get(source) is None:
            raise ValueError(f"Workflow requires missing condition: {source}")
        workflow[node_id]["inputs"][field] = values[source]
    return workflow


class ComfyUIAdapter(GenerationAdapter):
    def __init__(self, base_url: str, client: httpx.AsyncClient | None = None):
        if not base_url.startswith(("http://", "https://")):
            raise ValueError("ComfyUI URL must use http or https")
        self.base_url = base_url.rstrip("/")
        self.client = client

    def capabilities(self):
        return {
            "id": "comfyui",
            "label": "ComfyUI",
            "requires_gpu": True,
            "workflows": ["text_to_video", "image_to_video", "3d_guided", "video_to_video"],
            "output": "Configured workflow outputs",
            "cost": None,
            "note": "User must provide API workflow, models and explicit input bindings",
        }

    async def _request(self, method, path, **kwargs):
        if self.client:
            response = await self.client.request(method, self.base_url + path, **kwargs)
        else:
            async with httpx.AsyncClient(timeout=45, follow_redirects=False, trust_env=False) as client:
                response = await client.request(method, self.base_url + path, **kwargs)
        response.raise_for_status()
        return response

    async def submit(self, request):
        result = (
            await self._request(
                "POST", "/prompt", json={"prompt": request["workflow"], "client_id": request["run_id"]}
            )
        ).json()
        if result.get("error") or result.get("node_errors") or not result.get("prompt_id"):
            raise ValueError(f"ComfyUI rejected workflow: {result}")
        return result["prompt_id"]

    async def status(self, job_id):
        result = (await self._request("GET", f"/history/{job_id}")).json()
        entry = result.get(job_id)
        if entry:
            state = entry.get("status", {})
            if state.get("status_str") == "error":
                return {"status": "failed", "error": str(state.get("messages", "Workflow failed"))[:2000]}
            if state.get("completed", False) or entry.get("outputs"):
                return {"status": "succeeded"}
        return {"status": "running"}

    async def collect(self, job_id):
        result = (await self._request("GET", f"/history/{job_id}")).json().get(job_id, {})
        files = []
        seen = set()
        for output in result.get("outputs", {}).values():
            for kind in ["images", "gifs", "videos", "audio"]:
                for item in output.get(kind, []):
                    key = (item.get("filename"), item.get("subfolder", ""), item.get("type", "output"))
                    if not key[0] or key in seen:
                        continue
                    seen.add(key)
                    response = await self._request(
                        "GET", "/view", params={"filename": key[0], "subfolder": key[1], "type": key[2]}
                    )
                    if len(response.content) > 512 * 1024 * 1024:
                        raise ValueError("ComfyUI output exceeds 512 MiB")
                    files.append({"filename": key[0], "content": response.content})
        if not files:
            raise ValueError("Workflow finished without supported output files")
        return files

    async def cancel(self, job_id):
        queue = (await self._request("GET", "/queue")).json()
        if any(len(item) > 1 and item[1] == job_id for item in queue.get("queue_running", [])):
            # /interrupt is server-wide; never interrupt somebody else's running job.
            raise ValueError(
                "Job is running. Cancel it in ComfyUI; server-wide interrupt is intentionally not sent."
            )
        if any(len(item) > 1 and item[1] == job_id for item in queue.get("queue_pending", [])):
            await self._request("POST", "/queue", json={"delete": [job_id]})
            return {"status": "cancelled"}
        raise ValueError("Job is no longer queued; refresh its status before cancelling")

    async def upload_condition(self, filename: str, content: bytes):
        result = (
            await self._request(
                "POST", "/upload/image", files={"image": (filename, content)}, data={"overwrite": "false"}
            )
        ).json()
        return "/".join(filter(None, [result.get("subfolder"), result["name"]]))


async def prepare_comfy(store: Store, run: GenerationRun, shot: ShotSpec, config: dict, compiled: dict):
    adapter = ComfyUIAdapter(config["base_url"])
    values = {
        "prompt": run.prompt,
        "negative_prompt": run.negative_prompt,
        "seed": run.seed,
        "duration": shot.duration,
        "fps": shot.fps,
    }
    sources = {binding.get("source") for binding in config.get("bindings", [])}
    refs = shot.references.model_dump()
    for name in ["start_frame", "end_frame", "depth", "pose", "source_video"]:
        media_id = refs.get(name)
        if name in sources and media_id:
            meta = store.media(media_id)
            if not meta["mime"].startswith("image/"):
                raise ValueError(
                    f"{name}: automatic upload supports images only. Configure video input in your workflow manually."
                )
            values[name] = await adapter.upload_condition(
                meta["filename"], store.media_path(media_id).read_bytes()
            )
    workflow = inject_workflow(config.get("workflow", {}), config.get("bindings", []), values)
    return adapter, workflow
