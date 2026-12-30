from __future__ import annotations

import hashlib
import hmac
import time

from fastapi import HTTPException


class WorkspaceAuthenticator:
    """Verifies a trusted upstream identity; client request bodies never choose tenancy."""
    def __init__(self, secret: str, max_age_seconds: int = 300):
        self.secret, self.max_age_seconds = secret.encode(), max_age_seconds

    def authenticate(self, workspace_id: str | None, timestamp: str | None, signature: str | None) -> str:
        if not workspace_id or not timestamp or not signature:
            raise HTTPException(status_code=401, detail="Missing workspace identity headers")
        try:
            age = abs(time.time() - int(timestamp))
        except ValueError as exc:
            raise HTTPException(status_code=401, detail="Invalid identity timestamp") from exc
        if age > self.max_age_seconds:
            raise HTTPException(status_code=401, detail="Expired workspace identity")
        payload = f"{workspace_id}.{timestamp}".encode()
        expected = hmac.new(self.secret, payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected.encode(), signature.encode()):
            raise HTTPException(status_code=403, detail="Invalid workspace identity signature")
        return workspace_id
