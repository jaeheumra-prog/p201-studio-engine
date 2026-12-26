"""Local HTTP contract for a running app; no real LLM, account or model is used."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def smoke_planner(client, base):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            payload = json.loads(self.rfile.read(int(self.headers["content-length"])))
            requests.append(payload)
            assert self.path == "/v1/chat/completions"
            draft = {
                "title": "Contract draft",
                "scenes": [
                    {
                        "title": "A clue",
                        "shots": [
                            {
                                "title": "Notice the clue",
                                "duration": 2,
                                "narrative_intent": "A clue is noticed.",
                            }
                        ],
                    }
                ],
            }
            reply = {
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(draft)}}],
                "usage": {"total_tokens": 42},
            }
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(reply).encode())

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        config = {"base_url": f"http://127.0.0.1:{server.server_port}/v1", "model": "contract-only"}
        client.put("/api/settings/planner", json=config).raise_for_status()
        settings = client.get("/api/settings/planner").json()
        current = client.get(base).json()
        preview = client.post(
            base + "/plan",
            json={
                "script": "A clue is noticed.",
                "revision": current["revision"],
                "planner": "llm",
                "allow_external": True,
                "planner_config_token": settings["config_token"],
            },
        )
        preview.raise_for_status()
        draft = preview.json()
        assert client.get(base).json()["revision"] == current["revision"]
        applied = client.post(
            base + f"/plan/previews/{draft['preview_id']}/apply", json={"revision": current["revision"]}
        )
        applied.raise_for_status()
        project = applied.json()["project"]
        assert project["shots"][-1] == draft["shots"][0]
        assert len(requests) == 1
        record = project["assets"][-1]
        assert record["reference_roles"][record["references"][0]] == "planning_record"
        assert (
            client.get("/api/media/" + record["references"][0]).json()["result"]["usage"]["total_tokens"]
            == 42
        )
        assert "PlannerDraft" in str(client.get("/api/planner/schema").json())
        return True
    finally:
        client.put("/api/settings/planner", json={}).raise_for_status()
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
