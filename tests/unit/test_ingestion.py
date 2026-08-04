import json
from unittest.mock import Mock

import pytest

from services.ingestion.chunking import chunk_text
from services.ingestion.clients import QdrantClient
from services.ingestion.config import Settings
from services.ingestion.models import DocumentEvent
from services.ingestion.service import IngestionService
from services.ingestion.worker import process_message


def settings() -> Settings:
    return Settings("http://litellm", "tenant-key", "http://qdrant", chunk_size_words=3, chunk_overlap_words=1)


def event() -> DocumentEvent:
    return DocumentEvent.from_payload({"event_type": "document.completed", "workspace_id": "workspace-a", "document": {"id": "doc-1", "content": "one two three four five", "status": "completed"}})


def test_chunking_is_overlapped_and_deterministic():
    assert [chunk.text for chunk in chunk_text("one two three four five", size_words=3, overlap_words=1)] == ["one two three", "three four five"]


def test_ingestion_sets_required_tenant_metadata():
    embeddings, vectors = Mock(), Mock()
    embeddings.embed.return_value = [[0.1, 0.2], [0.3, 0.4]]
    count = IngestionService(settings(), embeddings, vectors).ingest(event())
    assert count == 2
    points = vectors.replace_document.call_args.kwargs["points"]
    assert all(point["payload"]["tenant_id"] == "workspace-a" for point in points)
    assert {"tenant_id", "document_id", "created_at", "status"} <= points[0]["payload"].keys()


def test_sqs_message_is_deleted_only_after_successful_ingest():
    queue, service = Mock(), Mock()
    service.ingest.return_value = 1
    message = {"ReceiptHandle": "receipt", "Body": json.dumps({"event_type": "document.updated", "workspace_id": "workspace-a", "document": {"id": "doc-1", "content": "new text"}})}
    process_message(queue, "queue-url", message, service)
    queue.delete_message.assert_called_once_with(QueueUrl="queue-url", ReceiptHandle="receipt")


def test_incomplete_event_is_rejected():
    with pytest.raises(ValueError):
        DocumentEvent.from_payload({"event_type": "document.completed", "workspace_id": "", "document": {"id": "doc-1", "content": "text"}})


def test_qdrant_replace_filter_contains_tenant_and_document():
    session = Mock()
    session.post.return_value.raise_for_status.return_value = None
    session.put.return_value.raise_for_status.return_value = None
    QdrantClient("http://qdrant", "chunks", session).replace_document(workspace_id="workspace-a", document_id="doc-1", points=[])
    must = session.post.call_args.kwargs["json"]["filter"]["must"]
    assert must == [{"key": "tenant_id", "match": {"value": "workspace-a"}}, {"key": "document_id", "match": {"value": "doc-1"}}]
