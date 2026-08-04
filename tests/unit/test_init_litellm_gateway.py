from unittest.mock import Mock, patch

import pytest

from scripts.init_litellm_gateway import WorkspaceKeyRequest, create_virtual_key, validate_workspace_id


def test_workspace_payload_is_tenant_scoped():
    payload = WorkspaceKeyRequest("workspace-123", 25, "30d").payload()
    assert payload["metadata"]["tenant_id"] == "workspace-123"
    assert payload["max_budget"] == 25
    assert payload["models"] == ["simpledoc-chat", "simpledoc-embedding", "simpledoc-rerank"]
    assert "mask_sensitive_data" in payload["metadata"]["pii_guardrails"]


@pytest.mark.parametrize("value", ["ab", "space id", "../../etc", "a" * 129])
def test_invalid_workspace_ids_are_rejected(value):
    with pytest.raises(ValueError):
        validate_workspace_id(value)


@patch("scripts.init_litellm_gateway.requests.post")
def test_create_virtual_key_calls_admin_api(post):
    response = Mock()
    response.json.return_value = {"key_alias": "simpledoc-workspace-acme"}
    post.return_value = response
    result = create_virtual_key("https://proxy.example/", "secret", WorkspaceKeyRequest("acme", 10, "30d"))
    assert result["key_alias"] == "simpledoc-workspace-acme"
    assert post.call_args.args[0] == "https://proxy.example/key/generate"
    assert post.call_args.kwargs["json"]["metadata"]["tenant_id"] == "acme"
