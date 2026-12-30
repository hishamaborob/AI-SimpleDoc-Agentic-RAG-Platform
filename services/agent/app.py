from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException

from .clients import LiteLLMClient, QdrantAgentClient
from .config import AgentSettings
from .graph import SimpleDocAgent
from .models import AgentQuery, AgentResponse, Source

LOG = logging.getLogger(__name__)


def create_app(settings: AgentSettings | None = None) -> FastAPI:
    settings = settings or AgentSettings.from_env()
    llm = LiteLLMClient(settings.litellm_base_url, settings.litellm_api_key, settings.chat_model, settings.rerank_model)
    agent = SimpleDocAgent(llm, QdrantAgentClient(settings.qdrant_url, settings.qdrant_collection))
    app = FastAPI(title="SimpleDoc ARG Agent", version="0.1.0")

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/agent/query", response_model=AgentResponse)
    def query(request: AgentQuery) -> AgentResponse:
        # This is an internal-only endpoint. Phase 5 binds workspace_id to authenticated identity.
        try:
            state = agent.invoke(workspace_id=request.workspace_id, question=request.question)
        except Exception as exc:
            LOG.exception("agent query failed for workspace %s", request.workspace_id)
            raise HTTPException(status_code=502, detail="Agent request failed") from exc
        sources = [Source(document_id=item.get("payload", {}).get("document_id", "unknown"), chunk_index=int(item.get("payload", {}).get("chunk_index", 0)), text=item.get("payload", {}).get("text", ""), score=item.get("rerank_score")) for item in state.get("contexts", [])]
        return AgentResponse(answer=state.get("answer", "I could not produce an answer."), sources=sources, corrected_query=state.get("correction_attempt", 0) > 0)

    return app
