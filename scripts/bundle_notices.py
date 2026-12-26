"""Collect installed distribution notices for the frozen application."""

import argparse
import shutil
import subprocess
import sys
from importlib import metadata
from pathlib import Path

import imageio_ffmpeg

parser = argparse.ArgumentParser()
parser.add_argument("destination", type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
destination = args.destination.resolve()
destination.mkdir(parents=True, exist_ok=True)
for name in ["README.md", "LICENSE", "THIRD_PARTY_NOTICES.md"]:
    shutil.copy2(root / name, destination / name)
for folder in ("docs", "examples", "schemas"):
    shutil.copytree(root / folder, destination / folder, dirs_exist_ok=True)
licenses = destination / "licenses"
licenses.mkdir(exist_ok=True)
inventory = []
for dist in metadata.distributions():
    name = dist.metadata.get("Name", "unknown")
    inventory.append(f"{name}=={dist.version}")
    for entry in dist.files or []:
        if any(word in entry.name.lower() for word in ["license", "copying", "notice"]):
            source = Path(dist.locate_file(entry))
            if source.is_file():
                target = licenses / name / str(entry).replace("..", "_")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
python_license = Path(sys.base_prefix) / "LICENSE.txt"
if python_license.exists():
    shutil.copy2(python_license, licenses / "PYTHON_LICENSE.txt")
(licenses / "DEPENDENCIES.txt").write_text("\n".join(sorted(inventory)) + "\n", encoding="utf-8")
for flag, label in [("-version", "FFMPEG_BUILD.txt"), ("-L", "FFMPEG_LICENSE.txt")]:
    result = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), flag], capture_output=True, text=True, check=True
    )
    (licenses / label).write_text(result.stdout + result.stderr, encoding="utf-8")
print(destination)
