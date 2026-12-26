"""Exercise a packaged executable over HTTP, including its bundled FFmpeg/OTIO."""

import argparse
import json
import socket
import subprocess
import tempfile
import time
from pathlib import Path

import httpx

parser = argparse.ArgumentParser()
parser.add_argument("executable", type=Path)
parser.add_argument("--work-dir", type=Path, default=Path("../../work/frozen-smoke"))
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
                assert "ShotSpec" in client.get("/api/schemas").json()
                p = client.post("/api/demo").json()
                base = f"/api/projects/{p['project_id']}"
                shot_id = p["shots"][0]["shot_id"]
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
                report = {
                    "packaged_app": "passed",
                    "health": True,
                    "static_ui": True,
                    "schemas": True,
                    "mock_generation": True,
                    "take_approval": True,
                    "technical_qc": True,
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
