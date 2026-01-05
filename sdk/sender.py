from __future__ import annotations

import logging
from typing import Any, Dict

import requests

from .config import XRayConfig

logger = logging.getLogger("xray")


class XRaySender:
    """Handles sending traces to the X-Ray backend."""

    def __init__(self, config: XRayConfig) -> None:
        self.config = config
        self.session = requests.Session()
        if config.api_key:
            self.session.headers["Authorization"] = f"Bearer {config.api_key}"

    def send_trace(self, trace_dict: Dict[str, Any]) -> bool:
        """
        Send a trace to the backend.

        Returns True if successful, False otherwise.
        """
        if not self.config.enabled:
            logger.debug("XRay disabled, skipping send")
            return False

        try:
            response = self.session.post(
                f"{self.config.api_url}/ingest",
                json=trace_dict,
                timeout=self.config.timeout,
            )
            response.raise_for_status()
            logger.info("Trace sent successfully: %s", trace_dict.get("trace_id"))
            return True

        except requests.RequestException as exc:
            logger.warning("Failed to send trace: %s", exc)
            if not self.config.fail_silently:
                raise
            return False


