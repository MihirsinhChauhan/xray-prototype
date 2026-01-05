from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional


@dataclass
class XRayConfig:
    """Configuration for the X-Ray SDK."""

    api_url: str = "http://localhost:8000"
    api_key: Optional[str] = None
    enabled: bool = True
    timeout: int = 5  # seconds
    retry_attempts: int = 1
    async_send: bool = True
    fail_silently: bool = True  # Don't crash pipeline if xray fails

    @classmethod
    def from_env(cls) -> "XRayConfig":
        """Load configuration from environment variables."""
        return cls(
            api_url=os.getenv("XRAY_API_URL", "http://localhost:8000"),
            api_key=os.getenv("XRAY_API_KEY"),
            enabled=os.getenv("XRAY_ENABLED", "true").lower() == "true",
            timeout=int(os.getenv("XRAY_TIMEOUT", "5")),
            fail_silently=os.getenv("XRAY_FAIL_SILENTLY", "true").lower() == "true",
        )


