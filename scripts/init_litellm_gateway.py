#!/usr/bin/env python3
"""Provision an isolated LiteLLM virtual key for one SimpleDoc workspace."""
from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from typing import Any

import requests

WORKSPACE_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,127}$")


@dataclass(frozen=True)
class WorkspaceKeyRequest:
    workspace_id: str
    max_budget: float
    budget_duration: str

    def payload(self) -> dict[str, Any]:
        # Metadata travels with spend logs and lets downstream services enforce tenancy.
        return {
            "key_alias": f"simpledoc-workspace-{self.workspace_id}",
            "models": ["simpledoc-chat", "simpledoc-embedding", "simpledoc-rerank"],
            "max_budget": self.max_budget,
            "budget_duration": self.budget_duration,
            "metadata": {
                # LiteLLM rejects a "workspace_id" field here: it reserves that name for provider credentials.
                "tenant_id": self.workspace_id,
            },
        }


def validate_workspace_id(value: str) -> str:
    if not WORKSPACE_ID_PATTERN.fullmatch(value):
        raise ValueError("workspace_id must be 3-128 characters: letters, digits, _ or -")
    return value


def create_virtual_key(base_url: str, master_key: str, request: WorkspaceKeyRequest, *, timeout: int = 15) -> dict[str, Any]:
    response = requests.post(
        f"{base_url.rstrip('/')}/key/generate",
        headers={"Authorization": f"Bearer {master_key}", "Content-Type": "application/json"},
        json=request.payload(),
        timeout=timeout,
    )
    response.raise_for_status()
    return response.json()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace_id", help="SimpleDoc workspace identifier")
    parser.add_argument("--max-budget", type=float, default=float(os.getenv("DEFAULT_WORKSPACE_BUDGET_USD", "100")))
    parser.add_argument("--budget-duration", default=os.getenv("DEFAULT_BUDGET_DURATION", "30d"))
    parser.add_argument("--show-key", action="store_true", help="print the new key; for local testing only")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        workspace_id = validate_workspace_id(args.workspace_id)
    except ValueError as exc:
        print(f"Invalid workspace ID: {exc}", file=sys.stderr)
        return 2
    if args.max_budget <= 0:
        print("--max-budget must be greater than zero", file=sys.stderr)
        return 2
    base_url, master_key = os.getenv("LITELLM_BASE_URL"), os.getenv("LITELLM_MASTER_KEY")
    if not base_url or not master_key:
        print("LITELLM_BASE_URL and LITELLM_MASTER_KEY must be set", file=sys.stderr)
        return 2
    try:
        result = create_virtual_key(base_url, master_key, WorkspaceKeyRequest(workspace_id, args.max_budget, args.budget_duration))
    except requests.RequestException as exc:
        print(f"LiteLLM key provisioning failed: {exc}", file=sys.stderr)
        return 1
    print(f"Provisioned workspace {workspace_id}; key alias: {result.get('key_alias', 'unknown')}")
    # The raw key is a credential, so it is shown only on explicit request and never persisted.
    if args.show_key:
        print(f"Key: {result['key']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
