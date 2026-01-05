from __future__ import annotations

import logging
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from .config import XRayConfig
from .models import Artifact, Step, Trace
from .sender import XRaySender

logger = logging.getLogger("xray")


class StepContext:
    """Context manager for a single pipeline step."""

    def __init__(self, step: Step) -> None:
        self.step = step

    def __enter__(self) -> "StepContext":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        self.step.ended_at = datetime.now(timezone.utc)
        if exc_type is not None:
            # Record error information but do not suppress the exception
            self.step.metadata["error"] = str(exc_val)
        return False

    def set_input(self, data: Any, count: Optional[int] = None) -> None:
        """Set the input data and optionally the count."""
        self.step.input_data = data if isinstance(data, dict) else {"value": data}
        if count is not None:
            self.step.input_count = count

    def set_output(self, data: Any, count: Optional[int] = None) -> None:
        """Set the output data and optionally the count."""
        self.step.output_data = data if isinstance(data, dict) else {"value": data}
        if count is not None:
            self.step.output_count = count

    def set_input_count(self, count: int) -> None:
        """Set input count (for large datasets)."""
        self.step.input_count = count

    def set_output_count(self, count: int) -> None:
        """Set output count (for large datasets)."""
        self.step.output_count = count

    def log_artifact(self, artifact_type: str, data: Dict[str, Any]) -> None:
        """
        Log a decision artifact.

        Common types:
        - intermediate_items: Collection of items being considered
        - elimination_summary: Why items were removed
        - score_distribution: Scores assigned to items
        - selection_reasoning: Why final choice was made
        - reduction_summary: Quantitative reduction summary
        - custom: Developer-defined artifact
        """
        artifact = Artifact(type=artifact_type, data=data)
        self.step.artifacts.append(artifact)
        logger.debug("Logged artifact: %s", artifact_type)

    def add_metadata(self, key: str, value: Any) -> None:
        """Add metadata to the step."""
        self.step.metadata[key] = value


class TraceContext:
    """Context manager for a complete trace."""

    def __init__(self, trace: Trace, sender: XRaySender) -> None:
        self.trace = trace
        self.sender = sender
        self._current_step: Optional[Step] = None

    def __enter__(self) -> "TraceContext":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        self.trace.ended_at = datetime.utcnow()
        if exc_type is not None:
            self.trace.status = "failure"
            self.trace.metadata["error"] = str(exc_val)

        # Send trace to backend, never raise back to user code
        try:
            self.sender.send_trace(self.trace.to_dict())
        except Exception as exc:  # noqa: BLE001 - we intentionally swallow all here
            logger.error("Failed to send trace: %s", exc)

        return False

    @contextmanager
    def step(self, name: str, step_type: Optional[str] = None):
        """
        Create a step within this trace.

        Args:
            name: Human-readable name for the step
            step_type: Optional type hint (retrieval, filtering, ranking, etc.)
        """
        step = Step(name=name, step_type=step_type)
        self.trace.steps.append(step)

        step_ctx = StepContext(step)
        try:
            yield step_ctx
        finally:
            # StepContext.__exit__ handles setting end time and error metadata.
            pass

    def set_output(self, data: Any) -> None:
        """Set the final output of the trace."""
        self.trace.output_data = data if isinstance(data, dict) else {"value": data}

    def set_status(self, status: str) -> None:
        """
        Set the trace status.

        Options: success | failure | bad_output
        """
        self.trace.status = status

    def add_tags(self, tags: List[str]) -> None:
        """Add multiple tags to the trace."""
        self.trace.tags.extend(tags)

    def add_tag(self, tag: str) -> None:
        """Add a single tag to the trace."""
        self.trace.tags.append(tag)

    def add_metadata(self, key: str, value: Any) -> None:
        """Add metadata to the trace."""
        self.trace.metadata[key] = value


class XRay:
    """Main X-Ray SDK entrypoint."""

    def __init__(
        self,
        api_url: Optional[str] = None,
        api_key: Optional[str] = None,
        project_name: Optional[str] = None,
        config: Optional[XRayConfig] = None,
    ) -> None:
        """
        Initialize XRay SDK.

        Args:
            api_url: URL of X-Ray backend
            api_key: Optional API key for authentication
            project_name: Optional project name for grouping traces
            config: Optional XRayConfig object (overrides other params)
        """
        if config is None:
            config = XRayConfig.from_env()
            if api_url:
                config.api_url = api_url
            if api_key:
                config.api_key = api_key

        self.config = config
        self.project_name = project_name
        self.sender = XRaySender(config)

        # Basic logging configuration (no-op if already configured by app)
        logging.basicConfig(level=logging.INFO)

    def trace(
        self,
        pipeline_name: str,
        input_data: Optional[Any] = None,
        trace_id: Optional[str] = None,
    ) -> TraceContext:
        """
        Start a new trace.

        Args:
            pipeline_name: Name of the pipeline being traced
            input_data: Optional input data for the pipeline
            trace_id: Optional custom trace ID (for deduplication)

        Returns:
            TraceContext that can be used as a context manager.
        """
        normalized_input: Optional[Dict[str, Any]] = None
        if input_data is not None:
            normalized_input = (
                input_data if isinstance(input_data, dict) else {"value": input_data}
            )

        trace = Trace(
            pipeline_name=pipeline_name,
            project_name=self.project_name,
            input_data=normalized_input,
        )

        if trace_id is not None:
            trace.trace_id = trace_id

        return TraceContext(trace, self.sender)

