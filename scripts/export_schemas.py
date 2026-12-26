"""Generate reproducible protocol examples and schemas from the implementation."""

import json
from pathlib import Path

from p201.compiler import demo_project
from p201.models import SCHEMAS

root = Path(__file__).resolve().parents[1]
(root / "schemas").mkdir(exist_ok=True)
(root / "examples").mkdir(exist_ok=True)
for name, model in SCHEMAS.items():
    (root / "schemas" / f"{name}.schema.json").write_text(
        json.dumps(model.model_json_schema(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
project = demo_project()
project.project_id = "OBLIVIATE_EXAMPLE"
project.updated_at = "2026-12-26T00:00:00+00:00"
(root / "examples" / "obliviate.json").write_text(project.model_dump_json(indent=2) + "\n", encoding="utf-8")
print(f"{len(SCHEMAS)} schemas and an example exported")
