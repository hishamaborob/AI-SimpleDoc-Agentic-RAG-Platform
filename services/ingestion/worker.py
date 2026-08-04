from __future__ import annotations

import json
import logging
import time
from typing import Any, Protocol

from .clients import LiteLLMEmbeddingsClient, QdrantClient
from .config import Settings
from .models import DocumentEvent
from .service import IngestionService

LOG = logging.getLogger(__name__)


class Queue(Protocol):
    def receive_message(self, **kwargs: Any) -> dict[str, Any]: ...
    def delete_message(self, **kwargs: Any) -> Any: ...


def build_service(settings: Settings) -> IngestionService:
    return IngestionService(settings, LiteLLMEmbeddingsClient(settings.litellm_base_url, settings.litellm_api_key, settings.embedding_model), QdrantClient(settings.qdrant_url, settings.qdrant_collection))


def process_message(queue: Queue, queue_url: str, message: dict[str, Any], service: IngestionService) -> int:
    event = DocumentEvent.from_payload(json.loads(message["Body"]))
    count = service.ingest(event)
    queue.delete_message(QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"])
    LOG.info("ingested document", extra={"workspace_id": event.workspace_id, "document_id": event.document_id, "chunks": count})
    return count


def run(queue: Queue, settings: Settings) -> None:
    service = build_service(settings)
    while True:
        result = queue.receive_message(QueueUrl=settings.sqs_queue_url, MaxNumberOfMessages=10, WaitTimeSeconds=20, VisibilityTimeout=120)
        for message in result.get("Messages", []):
            try:
                process_message(queue, settings.sqs_queue_url, message, service)
            except Exception:
                LOG.exception("document ingestion failed")  # SQS will retry / move to DLQ.
        time.sleep(0.1)


def main() -> None:
    import boto3
    logging.basicConfig(level=logging.INFO)
    settings = Settings.from_env()
    run(boto3.client("sqs", region_name=settings.aws_region), settings)


if __name__ == "__main__":
    main()
