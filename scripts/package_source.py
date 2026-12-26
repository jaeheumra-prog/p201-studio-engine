"""Create a clean source ZIP. Uses an explicit allowlist; excludes media, DBs and secrets."""

import argparse
import tomllib
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
version = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
parser = argparse.ArgumentParser()
parser.add_argument("--output", type=Path, default=root.parent / f"p201-studio-engine-source-v{version}.zip")
args = parser.parse_args()
roots = ["src", "tests", "scripts", "docs", ".github", "schemas", "examples"]
files = [
    "pyproject.toml",
    "requirements.lock",
    "requirements-dev.lock",
    "README.md",
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    ".gitignore",
    ".gitattributes",
    ".dockerignore",
    "MANIFEST.in",
    "Dockerfile",
    "compose.yaml",
    "Run-P201.bat",
    "run.sh",
    "WORKLOG.md",
    "NEXT_STEPS.md",
]
args.output.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(args.output, "w", zipfile.ZIP_DEFLATED) as archive:
    paths = [root / name for name in files if (root / name).is_file()]
    for name in roots:
        paths += [
            p
            for p in (root / name).rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith((".pyc", ".log"))
        ]
    for path in sorted(paths):
        archive.write(path, Path("p201-studio-engine") / path.relative_to(root))
print(args.output.resolve())
