import ast
import asyncio
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from p201.app import create_app
from p201.blender import BlenderAdapter, export_job_bundle, validate_executable
from p201.compiler import demo_project
from p201.exporter import archive_project, import_archive
from p201.models import AssetSpec, ProjectSpec
from p201.store import Store


def test_portable_blender_job_without_installation(tmp_path):
    store = Store(tmp_path)
    p = demo_project()
    bundle = export_job_bundle(store, p, p.shots[2], {"width": 320, "samples": 2, "frames": 2})
    with zipfile.ZipFile(bundle) as archive:
        assert set(archive.namelist()) == {"blender_job.py", "request.json", "README.txt"}
        request = json.loads(archive.read("request.json"))
        assert request["shot"]["camera"]["movement"] == "slow_dolly_in"
        assert request["options"]["width"] == 320
        assert "executable" not in request["options"]
        ast.parse(archive.read("blender_job.py"))
        assert b"--factory-startup" in archive.read("README.txt")


def test_control_file_roles_survive_backup(tmp_path):
    store = Store(tmp_path)
    picture = io.BytesIO()
    Image.new("RGB", (32, 32)).save(picture, format="PNG")
    media = store.add_media("frame.png", picture.getvalue())
    p = demo_project()
    p.assets.append(
        AssetSpec(
            kind="3d",
            name="Control pack",
            references=[media["id"]],
            reference_roles={media["id"]: "rgb / frame 1"},
        )
    )
    p = store.save(p, create=True)
    imported = import_archive(store, archive_project(store, p).read_bytes())
    asset = imported.assets[-1]
    assert list(asset.reference_roles) == asset.references
    assert asset.references[0] != media["id"]
    assert asset.reference_roles[asset.references[0]] == "rgb / frame 1"


def test_blender_config_and_missing_dependency(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        assert any(adapter["id"] == "blender" for adapter in client.get("/api/adapters").json())
        assert (
            client.put("/api/settings/blender", json={"executable": "not-a-real-blender.exe"}).status_code
            == 422
        )
        assert client.put("/api/settings/blender", json={"width": 10000}).status_code == 422
        p = client.post("/api/demo").json()
        path = f"/api/projects/{p['project_id']}/shots/{p['shots'][0]['shot_id']}/blender-bundle"
        response = client.get(path)
        assert response.status_code == 200
        assert "blender_job.py" in zipfile.ZipFile(io.BytesIO(response.content)).namelist()
    with pytest.raises(ValueError, match="Install Blender"):
        validate_executable(None)


def test_cancel_targets_only_its_blender_process(tmp_path):
    class Process:
        terminated = False

        def poll(self):
            return None

        def terminate(self):
            self.terminated = True

    adapter = BlenderAdapter(Store(tmp_path))
    first, second = Process(), Process()
    adapter.processes = {"RUN_one": first, "RUN_two": second}
    asyncio.run(adapter.cancel("RUN_one"))
    assert first.terminated
    assert not second.terminated


def test_baseline_protocol_upgrades_without_mutating_original():
    baseline = demo_project().model_dump()
    baseline["schema_version"] = "1.0"
    upgraded = ProjectSpec.model_validate(baseline)
    assert upgraded.schema_version == "1.1"
    assert baseline["schema_version"] == "1.0"
    with pytest.raises(ValueError):
        ProjectSpec.model_validate({**baseline, "schema_version": "9.9"})
