"""Record installed runtime versions separately from development tools."""

from importlib import metadata
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

root = Path(__file__).resolve().parents[1]
pending = ["p201-studio-engine"]
runtime = {}
while pending:
    name = canonicalize_name(pending.pop())
    if name in runtime:
        continue
    distribution = metadata.distribution(name)
    runtime[name] = distribution.version
    for item in distribution.requires or []:
        requirement = Requirement(item)
        if not requirement.marker or requirement.marker.evaluate({"extra": ""}):
            pending.append(requirement.name)
runtime.pop("p201-studio-engine")
(root / "requirements.lock").write_text(
    "# Validated Python 3.12 runtime versions. pip selects platform-specific wheels.\n"
    + "".join(f"{name}=={version}\n" for name, version in sorted(runtime.items())),
    encoding="utf-8",
)
development = {canonicalize_name(d.metadata["Name"]): d.version for d in metadata.distributions()}
for name in ["p201-studio-engine", "pip"]:
    development.pop(name, None)
(root / "requirements-dev.lock").write_text(
    "# Validated development environment (Windows build tooling).\n"
    + "".join(f"{name}=={version}\n" for name, version in sorted(development.items())),
    encoding="utf-8",
)
print(f"{len(runtime)} runtime dependencies pinned")
