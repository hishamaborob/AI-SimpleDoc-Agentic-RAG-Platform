"""Local testing helper: ingest a text file without SQS, or ask the API a signed question."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import os
import time
from pathlib import Path

import requests

from services.ingestion.config import Settings
from services.ingestion.models import DocumentEvent
from services.ingestion.worker import build_service


def ingest(workspace: str, path: Path) -> None:
    event = DocumentEvent.from_payload({"event_type": "document.updated", "workspace_id": workspace, "document": {"id": path.stem, "content": path.read_text()}})
    print(f"Stored {build_service(Settings.from_env()).ingest(event)} chunk(s) of {path.name} in {workspace}")


def ask(workspace: str, question: str, api_url: str) -> None:
    timestamp = str(int(time.time()))
    signature = hmac.new(os.environ["WORKSPACE_AUTH_SIGNING_SECRET"].encode(), f"{workspace}.{timestamp}".encode(), hashlib.sha256).hexdigest()
    headers = {"X-Workspace-Id": workspace, "X-Workspace-Timestamp": timestamp, "X-Workspace-Signature": signature}
    with requests.post(f"{api_url}/v1/chat/stream", headers=headers, json={"message": question}, stream=True, timeout=120) as response:
        response.raise_for_status()
        event = ""
        for line in response.iter_lines(decode_unicode=True):
            if line.startswith("event: "):
                event = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
                if event == "token":
                    print(data["text"], end="", flush=True)
                elif event == "sources":
                    print("\nSources:", ", ".join(sorted({source["document_id"] for source in data["sources"]})) or "none")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    ingest_parser = commands.add_parser("ingest")
    ingest_parser.add_argument("workspace")
    ingest_parser.add_argument("file", type=Path)
    ask_parser = commands.add_parser("ask")
    ask_parser.add_argument("workspace")
    ask_parser.add_argument("question")
    ask_parser.add_argument("--api-url", default="http://localhost:8000")
    args = parser.parse_args()
    try:
        if args.command == "ingest":
            ingest(args.workspace, args.file)
        else:
            ask(args.workspace, args.question, args.api_url)
    except requests.ConnectionError:
        hint = "Is the stack running? Start it with `make local-up`." if args.command == "ingest" else f"The API is not running at {args.api_url}. Start it with `make run-api` in another terminal."
        raise SystemExit(hint) from None
    except requests.HTTPError as exc:
        hint = " Check that `make run-agent` and `make local-up` are running, and see the agent's terminal for the cause." if exc.response.status_code == 502 else ""
        raise SystemExit(f"Request failed: {exc}.{hint}") from None


if __name__ == "__main__":
    main()
