from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    litellm_base_url: str
    litellm_api_key: str
    qdrant_url: str
    qdrant_collection: str = "simpledoc_document_chunks"
    embedding_model: str = "simpledoc-embedding"
    sqs_queue_url: str = ""
    aws_region: str = "us-east-1"
    chunk_size_words: int = 350
    chunk_overlap_words: int = 50

    @classmethod
    def from_env(cls) -> "Settings":
        required = ("LITELLM_BASE_URL", "LITELLM_API_KEY", "QDRANT_URL", "SQS_QUEUE_URL")
        missing = [name for name in required if not os.getenv(name)]
        if missing:
            raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
        return cls(
            litellm_base_url=os.environ["LITELLM_BASE_URL"],
            litellm_api_key=os.environ["LITELLM_API_KEY"],
            qdrant_url=os.environ["QDRANT_URL"],
            qdrant_collection=os.getenv("QDRANT_COLLECTION", "simpledoc_document_chunks"),
            embedding_model=os.getenv("EMBEDDING_MODEL", "simpledoc-embedding"),
            sqs_queue_url=os.environ["SQS_QUEUE_URL"],
            aws_region=os.getenv("AWS_REGION", "us-east-1"),
            chunk_size_words=int(os.getenv("CHUNK_SIZE_WORDS", "350")),
            chunk_overlap_words=int(os.getenv("CHUNK_OVERLAP_WORDS", "50")),
        )
