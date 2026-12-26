import asyncio
import json
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import httpx
import pytest
from fastapi.testclient import TestClient

from p201.app import create_app
from p201.compiler import demo_project
from p201.planner import PlannerConfig, PlannerDraft, convert_draft, plan_with_llm, request_json


def draft():
    return {
        "title": "LLM breakdown",
        "scenes": [
            {
                "title": "골목",
                "location": "London",
                "time_of_day": "night",
                "shots": [
                    {
                        "title": "흔적",
                        "duration": 3.5,
                        "narrative_intent": "흔적을 발견한다",
                        "characters": ["CHR_01"],
                        "camera": {"shot_size": "close_up"},
                    }
                ],
            }
        ],
        "notes": ["감독 확인 필요"],
    }


@contextmanager
def planner_server():
    state = {"calls": [], "draft": draft(), "status": 200}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            state["calls"].append((self.command, self.path, None))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'{"data":[{"id":"contract-model"}]}')

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["content-length"])))
            state["calls"].append((self.command, self.path, payload))
            state["auth"] = self.headers.get("Authorization")
            self.send_response(state["status"])
            self.end_headers()
            response = {
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps(state["draft"], ensure_ascii=False)},
                    }
                ],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
            }
            self.wfile.write(json.dumps(response).encode())

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/v1", state
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)


def test_planner_contract_preview_apply_and_no_duplicate_call(tmp_path, monkeypatch):
    monkeypatch.setenv("P201_LLM_API_KEY", "dummy-contract-secret")
    with planner_server() as (url, server), TestClient(create_app(tmp_path)) as client:
        project = client.post("/api/demo").json()
        # The example's supplied character ID is authoritative.
        server["draft"]["scenes"][0]["shots"][0]["characters"] = [project["assets"][0]["asset_id"]]
        base = f"/api/projects/{project['project_id']}"
        config = {"base_url": url, "model": "contract-model"}
        assert client.put("/api/settings/planner", json=config).status_code == 200
        test = client.post("/api/settings/planner/test", json=config)
        assert test.json()["models"] == ["contract-model"]
        settings = client.get("/api/settings/planner").json()
        assert settings["key_ready"] is True
        assert "dummy-contract-secret" not in json.dumps(settings)
        body = {
            "revision": project["revision"],
            "script": "인물이 흔적을 발견한다.",
            "planner": "llm",
            "allow_external": True,
            "planner_config_token": settings["config_token"],
        }
        assert client.post(base + "/plan", json={**body, "allow_external": False}).status_code == 422
        assert client.post(base + "/plan", json={**body, "planner_config_token": "old"}).status_code == 409
        assert len(server["calls"]) == 1  # model list only, no premature inference
        preview = client.post(base + "/plan", json=body)
        assert preview.status_code == 200, preview.text
        result = preview.json()
        assert client.get(base).json() == project
        assert result["usage"]["total_tokens"] == 150
        assert result["scenes"][0]["location"] == "London · night"
        assert server["auth"] == "Bearer dummy-contract-secret"
        _, path, payload = server["calls"][-1]
        assert path == "/v1/chat/completions"
        assert payload["model"] == "contract-model"
        assert payload["response_format"] == {"type": "json_object"}
        context = json.loads(payload["messages"][1]["content"])
        assert context["script"] == body["script"]
        assert "references" not in json.dumps(context)
        apply_path = base + f"/plan/previews/{result['preview_id']}/apply"
        applied = client.post(apply_path, json={"revision": project["revision"]})
        assert applied.status_code == 200, applied.text
        saved = applied.json()["project"]
        assert saved["shots"][-1] == result["shots"][0]
        assert len(saved["shots"]) == len(project["shots"]) + 1
        assert len(server["calls"]) == 2  # apply never calls the model
        record_id = saved["assets"][-1]["references"][0]
        record = client.get(f"/api/media/{record_id}").json()
        assert record["result"]["shots"][0] == result["shots"][0]
        assert record["source_revision"] == project["revision"]
        assert "dummy-contract-secret" not in json.dumps(record)
        assert client.post(apply_path, json={"revision": saved["revision"]}).status_code == 409
        assert "dummy-contract-secret" not in client.get(base + "/export/json").text


def test_invalid_model_draft_preserves_project_and_preview(tmp_path):
    with planner_server() as (url, _server), TestClient(create_app(tmp_path)) as client:
        project = client.post("/api/demo").json()
        base = f"/api/projects/{project['project_id']}"
        client.put("/api/settings/planner", json={"base_url": url, "model": "contract-model"})
        baseline = client.post(
            base + "/plan", json={"revision": project["revision"], "script": "A clue."}
        ).json()
        settings = client.get("/api/settings/planner").json()
        response = client.post(
            base + "/plan",
            json={
                "revision": project["revision"],
                "script": "A clue.",
                "planner": "llm",
                "allow_external": True,
                "planner_config_token": settings["config_token"],
            },
        )
        assert response.status_code == 422
        assert "invalid draft" in response.text
        assert client.get(base).json() == project
        # A failed new inference does not erase the preceding valid preview.
        applied = client.post(
            base + f"/plan/previews/{baseline['preview_id']}/apply", json={"revision": project["revision"]}
        )
        assert applied.status_code == 200


def test_preview_replacement_and_stale_revision(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        project = client.post("/api/demo").json()
        base = f"/api/projects/{project['project_id']}"
        body = {"revision": project["revision"], "script": "One clue."}
        first = client.post(base + "/plan", json=body).json()
        second = client.post(base + "/plan", json=body).json()
        assert (
            client.post(
                base + f"/plan/previews/{first['preview_id']}/apply", json={"revision": project["revision"]}
            ).status_code
            == 409
        )
        project["logline"] = "Changed while reviewing"
        changed = client.put(base, json=project).json()
        assert (
            client.post(
                base + f"/plan/previews/{second['preview_id']}/apply", json={"revision": changed["revision"]}
            ).status_code
            == 409
        )
        assert client.get(base).json() == changed


@pytest.mark.parametrize(
    "response",
    [
        {"choices": []},
        {"choices": [None]},
        {"choices": [{"message": []}]},
        {"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]},
        {"choices": [{"message": {"refusal": "no", "content": "{}"}}]},
        {"choices": [{"message": {"content": "broken JSON"}}]},
        {"choices": [{"message": {"content": "{}", "tool_calls": [{}]}}]},
    ],
)
def test_malformed_or_incomplete_model_reply_is_rejected(response):
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json=response))
    config = PlannerConfig(base_url="http://localhost/v1", model="test")
    with pytest.raises(ValueError):
        asyncio.run(plan_with_llm(demo_project(), "One clue.", 4, config, transport))


def test_upstream_errors_and_size_limit_do_not_echo_body_or_secret(monkeypatch):
    monkeypatch.setenv("P201_LLM_API_KEY", "dummy-hidden-secret")
    config = PlannerConfig(base_url="http://localhost/v1", model="test")
    for status, content, match in [
        (401, b"dummy-hidden-secret", "HTTP 401"),
        (200, b"x" * (1024 * 1024 + 1), "exceeds 1 MiB"),
        (302, b"redirect", "HTTP 302"),
    ]:
        transport = httpx.MockTransport(
            lambda request, status=status, content=content: httpx.Response(status, content=content)
        )
        with pytest.raises(ValueError, match=match) as error:
            asyncio.run(request_json(config, "POST", "/chat/completions", {}, transport))
        assert "dummy-hidden-secret" not in str(error.value)


@pytest.mark.parametrize(
    "url",
    [
        "file:///tmp/model",
        "http://user:secret@localhost/v1",
        "http://localhost/v1?key=x",
        "http://localhost/#key",
        "http://local host/v1",
        "http://localhost:bad/v1",
    ],
)
def test_planner_settings_reject_invalid_destinations(url):
    with pytest.raises(ValueError):
        PlannerConfig(base_url=url)


def test_network_timeout_is_actionable_without_automatic_retry():
    calls = []

    def timeout(request):
        calls.append(request)
        raise httpx.ReadTimeout("private server message")

    with pytest.raises(ValueError, match="No automatic retry"):
        asyncio.run(
            request_json(
                PlannerConfig(base_url="http://localhost/v1"),
                "GET",
                "/models",
                transport=httpx.MockTransport(timeout),
            )
        )
    assert len(calls) == 1


def test_project_change_during_inference_does_not_store_stale_preview(tmp_path, monkeypatch):
    app = create_app(tmp_path)
    with TestClient(app) as client:
        project = client.post("/api/demo").json()
        base = f"/api/projects/{project['project_id']}"
        client.put("/api/settings/planner", json={"base_url": "http://localhost/v1", "model": "test"})
        settings = client.get("/api/settings/planner").json()

        async def inference(snapshot, *args):
            changed = app.state.store.get(snapshot.project_id)
            changed.logline = "Edited in another window"
            app.state.store.save(changed)
            return convert_draft(
                snapshot,
                PlannerDraft(title="draft", scenes=[{"title": "scene", "shots": [{"title": "shot"}]}]),
            )

        monkeypatch.setattr("p201.app.plan_with_llm", inference)
        response = client.post(
            base + "/plan",
            json={
                "revision": project["revision"],
                "script": "A clue.",
                "planner": "llm",
                "allow_external": True,
                "planner_config_token": settings["config_token"],
            },
        )
        assert response.status_code == 409
        assert app.state.store.setting("plan_preview:" + project["project_id"]) is None
        assert len(client.get(base).json()["shots"]) == len(project["shots"])


def test_optional_json_mode_token_parameter_and_default_duration():
    payloads = []

    def reply(request):
        payloads.append(json.loads(request.content))
        content = json.dumps({"title": "draft", "scenes": [{"title": "scene", "shots": [{"title": "shot"}]}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    result = asyncio.run(
        plan_with_llm(
            demo_project(),
            "A clue.",
            7,
            PlannerConfig(
                base_url="http://localhost/v1",
                model="test",
                json_mode=False,
                token_parameter="max_completion_tokens",
                max_tokens=1024,
            ),
            httpx.MockTransport(reply),
        )
    )
    assert result["shots"][0]["duration"] == 7
    assert payloads[0]["max_completion_tokens"] == 1024
    assert "max_tokens" not in payloads[0]
    assert "response_format" not in payloads[0]
