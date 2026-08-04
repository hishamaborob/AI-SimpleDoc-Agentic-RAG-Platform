from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ApiSettings:
    agent_base_url: str
    workspace_auth_signing_secret: str
    auth_max_age_seconds: int = 300

    @classmethod
    def from_env(cls) -> "ApiSettings":
        agent_url, secret = os.getenv("AGENT_BASE_URL"), os.getenv("WORKSPACE_AUTH_SIGNING_SECRET")
        if not agent_url or not secret:
            raise ValueError("AGENT_BASE_URL and WORKSPACE_AUTH_SIGNING_SECRET are required")
        return cls(agent_url, secret, int(os.getenv("AUTH_MAX_AGE_SECONDS", "300")))
