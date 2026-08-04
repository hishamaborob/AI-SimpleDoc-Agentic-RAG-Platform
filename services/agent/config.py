from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class AgentSettings:
    litellm_base_url: str
    litellm_api_key: str
    qdrant_url: str
    qdrant_collection: str = "simpledoc_document_chunks"
    chat_model: str = "simpledoc-chat"
    rerank_model: str = "simpledoc-rerank"

    @classmethod
    def from_env(cls) -> "AgentSettings":
        required = ("LITELLM_BASE_URL", "LITELLM_API_KEY", "QDRANT_URL")
        missing = [key for key in required if not os.getenv(key)]
        if missing:
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
        return cls(os.environ["LITELLM_BASE_URL"], os.environ["LITELLM_API_KEY"], os.environ["QDRANT_URL"], os.getenv("QDRANT_COLLECTION", "simpledoc_document_chunks"), os.getenv("CHAT_MODEL", "simpledoc-chat"), os.getenv("RERANK_MODEL", "simpledoc-rerank"))
