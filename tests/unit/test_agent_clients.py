from unittest.mock import Mock

import pytest

from services.agent.clients import LiteLLMClient, QdrantAgentClient

TENANT_A = {"key": "tenant_id", "match": {"value": "tenant-a"}}


def sent_filter(session):
    return session.post.call_args.kwargs["json"]["filter"]


def test_vector_search_always_filters_by_tenant():
    session = Mock()
    QdrantAgentClient("http://qdrant", "chunks", session).search(workspace_id="tenant-a", query_vector=[0.1])
    assert sent_filter(session) == {"must": [TENANT_A]}


def test_document_filter_adds_conditions_without_dropping_the_tenant():
    session = Mock()
    QdrantAgentClient("http://qdrant", "chunks", session).filter_documents(workspace_id="tenant-a", status="completed", created_after="2026-05-01T00:00:00Z")
    must = sent_filter(session)["must"]
    assert must[0] == TENANT_A
    assert len(must) == 3
    assert sent_filter(session).keys() == {"must"}


def grader(content):
    session = Mock()
    session.post.return_value.json.return_value = {"choices": [{"message": {"content": content}}]}
    return LiteLLMClient("http://litellm", "key", "chat", "rerank", session)


@pytest.mark.parametrize("content", ['{"relevant": true}', '```json\n{"relevant": true}\n```', 'Here is my answer: {"relevant": true}'])
def test_grader_json_is_read_with_or_without_wrapping(content):
    assert grader(content).json_decision(system="", user="") == {"relevant": True}


@pytest.mark.parametrize("content", ["yes", "", "{not json}"])
def test_grader_rejects_content_without_json(content):
    with pytest.raises(ValueError, match="non-JSON"):
        grader(content).json_decision(system="", user="")
