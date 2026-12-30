from __future__ import annotations

import json
import logging
from collections.abc import Iterator

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .agent_client import AgentClient
from .auth import WorkspaceAuthenticator
from .config import ApiSettings

LOG = logging.getLogger(__name__)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8_000)


def sse(event: str, data: dict[str, object]) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def token_stream(answer: str, sources: list[dict[str, object]]) -> Iterator[str]:
    for token in answer.split(" "):
        yield sse("token", {"text": token + " "})
    yield sse("sources", {"sources": sources})
    yield sse("done", {})


def create_app(settings: ApiSettings | None = None, agent_client: AgentClient | None = None) -> FastAPI:
    settings = settings or ApiSettings.from_env()
    auth = WorkspaceAuthenticator(settings.workspace_auth_signing_secret, settings.auth_max_age_seconds)
    client = agent_client or AgentClient(settings.agent_base_url)
    app = FastAPI(title="SimpleDoc ARG API", version="0.1.0")

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/chat/stream")
    def chat_stream(request: ChatRequest, x_workspace_id: str | None = Header(default=None), x_workspace_timestamp: str | None = Header(default=None), x_workspace_signature: str | None = Header(default=None)) -> StreamingResponse:
        workspace_id = auth.authenticate(x_workspace_id, x_workspace_timestamp, x_workspace_signature)
        try:
            result = client.query(workspace_id, request.message)
        except Exception as exc:
            LOG.exception("agent request failed for workspace %s", workspace_id)
            raise HTTPException(status_code=502, detail="Agent request failed") from exc
        return StreamingResponse(token_stream(str(result.get("answer", "")), list(result.get("sources", []))), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    return app
