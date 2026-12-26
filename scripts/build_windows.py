"""Run using the build environment: python scripts/build_windows.py --output PATH."""

import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, default=Path("dist"))
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
args.output.mkdir(parents=True, exist_ok=True)


def source_digest():
    digest = hashlib.sha256()
    files = sorted(
        path
        for path in (root / "src" / "p201").rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    )
    files += [root / "pyproject.toml", root / "requirements.lock"]
    for path in files:
        digest.update(str(path.relative_to(root)).replace("\\", "/").encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


before = source_digest()
subprocess.run(
    [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--name",
        "P201-Studio",
        "--distpath",
        str(args.output.resolve()),
        "--workpath",
        str((root / "build").resolve()),
        "--specpath",
        str((root / "build").resolve()),
        "--collect-data",
        "p201",
        "--add-data",
        str(root / "src" / "p201" / "resources" / "blender_previs.py") + os.pathsep + "p201/resources",
        "--collect-all",
        "imageio_ffmpeg",
        "--collect-all",
        "opentimelineio",
        "--hidden-import",
        "uvicorn.logging",
        "--hidden-import",
        "uvicorn.loops.auto",
        "--hidden-import",
        "uvicorn.protocols.http.auto",
        "--hidden-import",
        "uvicorn.lifespan.on",
        str(root / "scripts" / "desktop_entry.py"),
    ],
    cwd=root,
    check=True,
)
if before != source_digest():
    raise RuntimeError("Source changed during the build. Build again before distributing.")
(args.output / "P201-Studio" / "build-info.json").write_text(
    json.dumps(
        {
            "source_sha256": before,
            "built_at": datetime.now(UTC).isoformat(),
            "python": sys.version.split()[0],
            "platform": sys.platform,
        },
        indent=2,
    )
    + "\n",
    encoding="utf-8",
)
