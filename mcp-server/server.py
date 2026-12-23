"""MCP server that lets an AI agent ask the-llm-dispatcher which model should handle a task.

It talks to a running dispatcher over HTTP and only reads: no tool here calls a model or
changes anything. Prompts go to the dispatcher (which sends them to Jev) and are never logged.
"""

import json
import os
import urllib.error
import urllib.request
from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import BaseModel, Field

BASE_URL = os.environ.get("DISPATCHER_URL", "http://127.0.0.1:8787").rstrip("/")
API_KEY = os.environ.get("DISPATCHER_API_KEY")
READ_ONLY = ToolAnnotations(read_only_hint=True, destructive_hint=False)

server = MCPServer(
    "llm-dispatcher",
    instructions="Recommends the cheapest model and reasoning effort expected to handle a task well.",
)

Tier = Literal[1, 2, 3]


class Recommendation(BaseModel):
    model: str
    effort: str | None = Field(description="Reasoning effort, or null if the model has no such setting")
    tier: int = Field(description="Capability needed: 1 economy, 2 standard, 3 frontier")
    task: str
    difficulty: float = Field(description="0 trivial to 4 frontier")
    stakes: float = Field(description="Probability from 0 to 1 that a wrong answer is costly")
    difficulty_confidence: float
    estimated_cost_usd: float
    baseline_model: str
    baseline_cost_usd: float
    is_fallback: bool = Field(description="True if Jev was unreachable, so this is a safe default and not a judgment")
    why: list[str]


def call(path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    headers = {"content-type": "application/json"}
    if API_KEY:
        headers["authorization"] = f"Bearer {API_KEY}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(BASE_URL + path, data=data, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        try:
            message = json.load(e)["error"]["message"]
        except (ValueError, KeyError, TypeError):
            message = e.reason
        raise ToolError(f"The dispatcher returned HTTP {e.code}: {message}") from None
    except (urllib.error.URLError, TimeoutError):
        raise ToolError(f"No dispatcher at {BASE_URL}. Start one with: npm run serve -- --dry-run") from None


@server.tool(annotations=READ_ONLY)
def recommend_model(
    prompt: Annotated[str, Field(min_length=1, max_length=100_000, description="The task, as you would send it to the model")],
    min_tier: Annotated[Tier, Field(description="Never recommend below this tier")] = 1,
    max_tier: Annotated[Tier, Field(description="Never recommend above this tier")] = 3,
) -> Recommendation:
    """Recommend which model and reasoning effort should handle a task, with estimated cost and reasons. Does not run the task."""
    if min_tier > max_tier:
        raise ToolError("min_tier cannot be greater than max_tier")
    d = call("/v1/route", {
        "model": "auto",
        "messages": [{"role": "user", "content": prompt}],
        "dispatcher_options": {"min_tier": min_tier, "max_tier": max_tier},
    })
    return Recommendation(
        model=d["model"], effort=d.get("effort"), tier=d["tier"], task=d["task"],
        difficulty=d["difficulty"], stakes=d["stakes"], difficulty_confidence=d["confidence"]["difficulty"],
        estimated_cost_usd=d["estimated_cost_usd"], baseline_model=d["baseline_model"],
        baseline_cost_usd=d["baseline_cost_usd"], is_fallback=d["source"] == "fallback", why=d["rationale"],
    )


@server.tool(annotations=READ_ONLY)
def list_models() -> list[str]:
    """List the models the dispatcher can currently choose from."""
    return [m["id"] for m in call("/v1/models")["data"] if m["owned_by"] != "dispatcher"]


if __name__ == "__main__":
    server.run("stdio")
