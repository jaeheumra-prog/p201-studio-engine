"""Optional Blender process adapter and portable job bundles."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
import zipfile
from pathlib import Path

from starlette.concurrency import run_in_threadpool

from .adapters import GenerationAdapter
from .models import ProjectSpec, ShotSpec, uid
from .store import Store

WORKER = Path(__file__).parent / "resources" / "blender_previs.py"


def discover_blender():
    configured = os.environ.get("P201_BLENDER_BIN") or shutil.which("blender")
    if configured:
        return str(Path(configured).resolve())
    if os.name == "nt":
        candidates = sorted(
            Path(os.environ.get("PROGRAMFILES", "C:/Program Files")).glob(
                "Blender Foundation/Blender*/blender.exe"
            )
        )
        if candidates:
            return str(candidates[-1])
    return None


def validate_executable(value):
    if not value:
        raise ValueError("Install Blender or configure its executable path")
    path = Path(value).expanduser().resolve()
    if path.name.lower() not in {"blender.exe", "blender"} or not path.is_file():
        raise ValueError("Choose an existing Blender executable")
    return path


def check_blender(value):
    path = validate_executable(value)
    result = subprocess.run([str(path), "--version"], capture_output=True, check=True, timeout=20)
    return {
        "available": True,
        "executable": str(path),
        "version": result.stdout.decode(errors="replace").splitlines()[0],
    }


def job_request(project: ProjectSpec, shot: ShotSpec, options: dict):
    return {
        "format": "p201-blender-previs-1",
        "project_id": project.project_id,
        "project_title": project.title,
        "shot": shot.model_dump(),
        "options": {
            key: options.get(key, default) for key, default in [("width", 640), ("samples", 8), ("frames", 1)]
        },
    }


def export_job_bundle(store: Store, project: ProjectSpec, shot: ShotSpec, options: dict):
    path = store.exports_dir / (uid("BLENDER_JOB") + ".zip")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("request.json", json.dumps(job_request(project, shot, options), indent=2))
        archive.write(WORKER, "blender_job.py")
        archive.writestr(
            "README.txt",
            "P201 optional Blender previs job\n\nRun in this folder:\nblender --background --factory-startup --disable-autoexec --python-exit-code 1 --python blender_job.py -- --request request.json --output render\n\nBlender 5.1 was tested. The output directory must be empty.\nOutputs: RGB PNG, multilayer EXR (Depth/Normal/Object Index), camera.json, previs.blend.\nGeometry is a generic blockout. No likeness, pose rig or final AI video is generated.\nEXR inputs require workflow-specific extraction and normalization.\n",
        )
    return path


class BlenderAdapter(GenerationAdapter):
    def __init__(self, store: Store):
        self.store = store
        self.processes = {}
        self.cancelled = set()
        self.lock = threading.Lock()

    def capabilities(self):
        return {
            "id": "blender",
            "label": "Blender previs / control pack",
            "requires_gpu": False,
            "requires_install": "Blender (5.1 tested)",
            "workflows": ["3d_guided", "conventional_cg"],
            "output": "Generic RGB blockout, multilayer EXR, camera transforms and .blend",
            "cost": 0,
            "limitations": ["No pose rig or character likeness", "Model-specific EXR conversion required"],
        }

    def _render(self, request):
        run_id = request["run_id"]
        config = request["config"]
        executable = validate_executable(config.get("executable"))
        job = self.store.exports_dir / run_id
        job.mkdir(exist_ok=False)
        source = job / "request.json"
        source.write_text(json.dumps(request["job"], indent=2), encoding="utf-8")
        worker = job / "blender_job.py"
        shutil.copy2(WORKER, worker)
        command = [
            str(executable),
            "--background",
            "--factory-startup",
            "--disable-autoexec",
            "--threads",
            "2",
            "--python-exit-code",
            "1",
            "--python",
            str(worker),
            "--",
            "--request",
            str(source),
            "--output",
            str(job / "output"),
        ]
        with (job / "blender.log").open("w", encoding="utf-8") as log:
            with self.lock:
                if run_id in self.cancelled:
                    raise ValueError("Blender job cancelled")
                process = subprocess.Popen(
                    command,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                self.processes[run_id] = process
            try:
                code = process.wait(timeout=config.get("timeout", 240))
            except subprocess.TimeoutExpired as exc:
                process.kill()
                process.wait(timeout=10)
                raise ValueError("Blender render timed out. Reduce width, samples or frame count.") from exc
            finally:
                with self.lock:
                    self.processes.pop(run_id, None)
        if code or not (job / "output" / "manifest.json").is_file():
            raise ValueError(
                "Blender render failed: "
                + (job / "blender.log").read_text(encoding="utf-8", errors="replace")[-2000:]
            )
        return run_id

    async def submit(self, request):
        return await run_in_threadpool(self._render, request)

    async def status(self, job_id):
        with self.lock:
            if job_id in self.processes:
                return {"status": "running"}
            if job_id in self.cancelled:
                return {"status": "cancelled"}
        return {
            "status": "succeeded"
            if (self.store.exports_dir / job_id / "output" / "manifest.json").exists()
            else "queued"
        }

    async def collect(self, job_id):
        folder = self.store.exports_dir / job_id / "output"
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        entries = manifest["outputs"] + [{"filename": "manifest.json", "role": "manifest"}]
        files = []
        for entry in entries:
            name = entry["filename"]
            if Path(name).name != name:
                raise ValueError("Invalid render output name")
            files.append({**entry, "content": (folder / name).read_bytes()})
        return files

    async def cancel(self, job_id):
        with self.lock:
            self.cancelled.add(job_id)
            process = self.processes.get(job_id)
            if process and process.poll() is None:
                process.terminate()
        return {"status": "cancelled"}

    async def shutdown(self):
        with self.lock:
            running = list(self.processes)
        for job_id in running:
            await self.cancel(job_id)
