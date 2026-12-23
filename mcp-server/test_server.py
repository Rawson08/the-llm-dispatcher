import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from mcp import Client

import server

DECISION = {
    "model": "x/cheap", "provider": "x", "effort": "low", "tier": 1, "task": "coding", "difficulty": 0.5, "reasoning": 0.2,
    "stakes": 0.1, "confidence": {"task": 0.9, "difficulty": 0.8}, "source": "jev", "estimated_cost_usd": 0.001,
    "baseline_model": "x/big", "baseline_cost_usd": 0.05, "estimated_savings_usd": 0.049, "rationale": ["cheapest eligible"],
}


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def dispatcher(monkeypatch):
    """A stand-in dispatcher that records what it was sent."""
    seen = {"status": 200, "reply": DECISION}

    class Handler(BaseHTTPRequestHandler):
        def respond(self):
            length = int(self.headers.get("content-length") or 0)
            seen.update(path=self.path, auth=self.headers.get("authorization"), body=json.loads(self.rfile.read(length) or "null"))
            self.send_response(seen["status"])
            self.end_headers()
            self.wfile.write(json.dumps(seen["reply"]).encode())

        do_GET = do_POST = respond

        def log_message(self, *args):
            pass

    httpd = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setattr(server, "BASE_URL", f"http://127.0.0.1:{httpd.server_port}")
    monkeypatch.setattr(server, "API_KEY", "test-only")
    yield seen
    httpd.shutdown()
    httpd.server_close()


@pytest.mark.anyio
async def test_only_read_only_tools_are_offered():
    async with Client(server.server) as client:
        tools = (await client.list_tools()).tools
    assert {t.name for t in tools} == {"recommend_model", "list_models"}
    assert all(t.annotations.read_only_hint for t in tools)


@pytest.mark.anyio
async def test_recommend_model_asks_for_a_decision_only(dispatcher):
    async with Client(server.server) as client:
        result = await client.call_tool("recommend_model", {"prompt": "Reverse a string", "max_tier": 2})
    assert not result.is_error
    assert result.structured_content["model"] == "x/cheap"
    assert result.structured_content["is_fallback"] is False
    assert dispatcher["path"] == "/v1/route"
    assert dispatcher["auth"] == "Bearer test-only"
    assert dispatcher["body"]["dispatcher_options"] == {"min_tier": 1, "max_tier": 2}


@pytest.mark.anyio
async def test_list_models_hides_the_auto_alias(dispatcher):
    dispatcher["reply"] = {"data": [{"id": "the-llm-dispatcher/auto", "owned_by": "dispatcher"}, {"id": "x/cheap", "owned_by": "x"}]}
    async with Client(server.server) as client:
        result = await client.call_tool("list_models", {})
    assert result.structured_content == {"result": ["x/cheap"]}


@pytest.mark.anyio
@pytest.mark.parametrize("arguments", [{"prompt": ""}, {"prompt": "hi", "min_tier": 4}, {"prompt": "hi", "min_tier": 3, "max_tier": 1}])
async def test_bad_input_never_reaches_the_dispatcher(dispatcher, arguments):
    async with Client(server.server) as client:
        result = await client.call_tool("recommend_model", arguments)
    assert result.is_error
    assert "path" not in dispatcher


@pytest.mark.anyio
async def test_errors_are_explained(dispatcher, monkeypatch):
    dispatcher.update(status=401, reply={"error": {"message": "unauthorized"}})
    async with Client(server.server) as client:
        denied = await client.call_tool("recommend_model", {"prompt": "hi"})
        monkeypatch.setattr(server, "BASE_URL", "http://127.0.0.1:1")
        offline = await client.call_tool("recommend_model", {"prompt": "hi"})
    assert denied.is_error and "401: unauthorized" in denied.content[0].text
    assert offline.is_error and "npm run serve" in offline.content[0].text
