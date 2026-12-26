"""Exercise a packaged executable over HTTP, including its bundled FFmpeg/OTIO."""

import argparse
import array
import io
import json
import socket
import subprocess
import tempfile
import time
import wave
from pathlib import Path

import httpx
from planner_smoke import smoke_planner

parser = argparse.ArgumentParser()
parser.add_argument("executable", type=Path)
parser.add_argument("--work-dir", type=Path, default=Path("../../work/frozen-smoke"))
parser.add_argument("--blender", type=Path, default=None)
args = parser.parse_args()
args.work_dir.mkdir(parents=True, exist_ok=True)
with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
with tempfile.TemporaryDirectory(dir=args.work_dir) as directory:
    logfile = args.work_dir / "process.log"
    with logfile.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(
            [str(args.executable.resolve()), "--no-browser", "--port", str(port), "--data-dir", directory],
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=30, trust_env=False) as client:
                for _ in range(150):
                    if process.poll() is not None:
                        raise RuntimeError("Executable exited: " + logfile.read_text(encoding="utf-8"))
                    try:
                        response = client.get("/api/health")
                        if response.status_code == 200:
                            break
                    except httpx.ConnectError:
                        time.sleep(0.1)
                else:
                    raise RuntimeError("Executable did not start")
                assert client.get("/").status_code == 200
                assert client.get("/").headers["cache-control"] == "no-cache"
                compare = client.get("/compare.js")
                assert compare.status_code == 200 and "P201Compare" in compare.text
                assert compare.headers["cache-control"] == "no-cache"
                assert "ShotSpec" in client.get("/api/schemas").json()
                p = client.post("/api/demo").json()
                base = f"/api/projects/{p['project_id']}"
                shot_id = p["shots"][0]["shot_id"]
                bundle = client.get(base + f"/shots/{shot_id}/blender-bundle")
                bundle.raise_for_status()
                import zipfile

                with zipfile.ZipFile(io.BytesIO(bundle.content)) as archive:
                    assert "blender_job.py" in archive.namelist()
                    assert b"MULTI_LAYER_IMAGE" in archive.read("blender_job.py")
                p["timeline"]["clips"] = [
                    {"shot_id": shot_id, "take_id": None, "trim_in": 0, "duration": 0.5}
                ]
                response = client.put(base, json=p)
                response.raise_for_status()
                p = response.json()
                response = client.post(
                    base + f"/shots/{shot_id}/generate", json={"adapter": "mock", "revision": p["revision"]}
                )
                response.raise_for_status()
                for _ in range(150):
                    p = client.get(base).json()
                    if p["takes"]:
                        break
                    time.sleep(0.05)
                assert p["takes"], p["runs"]
                response = client.post(
                    base + f"/shots/{shot_id}/review",
                    json={
                        "take_id": p["takes"][0]["take_id"],
                        "decision": "approve",
                        "revision": p["revision"],
                    },
                )
                response.raise_for_status()
                p = response.json()
                assert p["shots"][0]["status"] == "final"
                measured = client.post(base + f"/takes/{p['takes'][0]['take_id']}/qc")
                measured.raise_for_status()
                assert measured.json()["takes"][0]["technical_qc"]["measurements"]["width"] == 1280
                p = measured.json()
                sound = io.BytesIO()
                clicks = array.array("h", [0] * 4000)
                clicks[800] = 12000
                with wave.open(sound, "wb") as wav:
                    wav.setnchannels(1)
                    wav.setsampwidth(2)
                    wav.setframerate(8000)
                    wav.writeframes(clicks.tobytes())
                audio_media = client.post(
                    "/api/media", files={"file": ("test_transient.wav", sound.getvalue(), "audio/wav")}
                )
                audio_media.raise_for_status()
                audio = client.post(
                    base + "/audio",
                    json={
                        "revision": p["revision"],
                        "audio": {
                            "media_id": audio_media.json()["id"],
                            "label": "Smoke transient",
                            "kind": "sfx",
                            "start_seconds": 0.05,
                            "duration": 0.3,
                            "gain_db": -6,
                            "fade_in": 0.01,
                            "fade_out": 0.01,
                        },
                    },
                )
                audio.raise_for_status()
                response = client.get(base + "/export/otio")
                response.raise_for_status()
                assert json.loads(response.text)["OTIO_SCHEMA"].startswith("Timeline.")
                response = client.get(base + "/export/zip")
                response.raise_for_status()
                restored = client.post(
                    "/api/import", files={"file": ("backup.zip", response.content, "application/zip")}
                )
                restored.raise_for_status()
                assert restored.json()["takes"]
                job = client.post(base + "/preview").json()["export_id"]
                for _ in range(300):
                    status = client.get(f"/api/exports/{job}").json()
                    if status["status"] != "running":
                        break
                    time.sleep(0.1)
                assert status["status"] == "succeeded", status
                output = client.get(f"/api/exports/{job}/file")
                assert output.status_code == 200 and len(output.content) > 1000
                mixed_file = client.post(
                    "/api/media", files={"file": ("mixed_preview.mp4", output.content, "video/mp4")}
                )
                mixed_file.raise_for_status()
                mixed_info = client.get(f"/api/media/{mixed_file.json()['id']}/audio-info")
                mixed_info.raise_for_status()
                assert mixed_info.json()["codec"] == "aac"
                planner_contract = smoke_planner(client, base)
                blender_rendered = False
                if args.blender:
                    config = {
                        "executable": str(args.blender.resolve()),
                        "width": 256,
                        "samples": 1,
                        "frames": 1,
                        "timeout": 120,
                    }
                    client.put("/api/settings/blender", json=config).raise_for_status()
                    current = client.get(base).json()
                    response = client.post(
                        base + f"/shots/{current['shots'][1]['shot_id']}/generate",
                        json={"adapter": "blender", "revision": current["revision"]},
                    )
                    response.raise_for_status()
                    blender_run = response.json()["run_ids"][0]
                    for _ in range(500):
                        current = client.get(base).json()
                        run = next(run for run in current["runs"] if run["run_id"] == blender_run)
                        if run["status"] not in {"queued", "running"}:
                            break
                        time.sleep(0.1)
                    assert run["status"] == "succeeded", run
                    assert current["assets"][-1]["kind"] == "3d"
                    assert len(current["assets"][-1]["reference_roles"]) == 5
                    blender_rendered = True
                report = {
                    "packaged_app": "passed",
                    "health": True,
                    "static_ui": True,
                    "schemas": True,
                    "mock_generation": True,
                    "take_approval": True,
                    "technical_qc": True,
                    "audio_mix_aac": True,
                    "llm_planner_http_contract": planner_contract,
                    "portable_blender_job": True,
                    "actual_blender_render": blender_rendered if args.blender else None,
                    "otio": True,
                    "zip_restore": True,
                    "bundled_ffmpeg_mp4": True,
                    "mp4_bytes": len(output.content),
                }
                (args.work_dir / "result.json").write_text(
                    json.dumps(report, indent=2) + "\n", encoding="utf-8"
                )
                print(json.dumps(report, indent=2))
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=10)
