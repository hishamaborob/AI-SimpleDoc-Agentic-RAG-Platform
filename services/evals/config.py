from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class EvalSettings:
    litellm_base_url: str
    litellm_api_key: str
    eval_model: str = "simpledoc-chat"
    faithfulness_threshold: float = 0.7

    @classmethod
    def from_env(cls) -> "EvalSettings":
        base_url, api_key = os.getenv("LITELLM_BASE_URL"), os.getenv("LITELLM_API_KEY")
        if not base_url or not api_key:
            raise ValueError("LITELLM_BASE_URL and LITELLM_API_KEY are required")
        return cls(base_url, api_key, os.getenv("EVAL_MODEL", "simpledoc-chat"), float(os.getenv("FAITHFULNESS_THRESHOLD", "0.7")))
