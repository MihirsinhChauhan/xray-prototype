from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4


def _now_utc() -> datetime:
    """Return current UTC time (separated for easier testing/mocking)."""
    return datetime.now(timezone.utc)


@dataclass
class Artifact:
    """Represents a decision artifact within a step."""

    type: str
    data: Dict[str, Any]
    timestamp: datetime = field(default_factory=_now_utc)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize artifact to a JSON-serializable dict."""
        return {
            "type": self.type,
            "data": self.data,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class Step:
    """Represents a single step in the pipeline."""

    name: str
    step_type: Optional[str] = None
    input_data: Optional[Dict[str, Any]] = None
    output_data: Optional[Dict[str, Any]] = None
    input_count: Optional[int] = None
    output_count: Optional[int] = None
    artifacts: List[Artifact] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    started_at: datetime = field(default_factory=_now_utc)
    ended_at: Optional[datetime] = None
    parent_step_id: Optional[str] = None
    id: str = field(default_factory=lambda: str(uuid4()))

    def to_dict(self) -> Dict[str, Any]:
        """Serialize step to a JSON-serializable dict."""
        return {
            "id": self.id,
            "name": self.name,
            "step_type": self.step_type,
            "input": self.input_data,
            "output": self.output_data,
            "input_count": self.input_count,
            "output_count": self.output_count,
            "artifacts": [artifact.to_dict() for artifact in self.artifacts],
            "metadata": self.metadata,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "parent_step_id": self.parent_step_id,
        }


@dataclass
class Trace:
    """Represents a complete pipeline execution trace."""

    pipeline_name: str
    trace_id: str = field(default_factory=lambda: f"trace-{uuid4()}")
    project_name: Optional[str] = None
    started_at: datetime = field(default_factory=_now_utc)
    ended_at: Optional[datetime] = None
    status: str = "success"  # success | failure | bad_output
    tags: List[str] = field(default_factory=list)
    input_data: Optional[Dict[str, Any]] = None
    output_data: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    steps: List[Step] = field(default_factory=list)
    id: str = field(default_factory=lambda: str(uuid4()))

    def to_dict(self) -> Dict[str, Any]:
        """Serialize trace to a JSON-serializable dict."""
        return {
            "id": self.id,
            "trace_id": self.trace_id,
            "pipeline_name": self.pipeline_name,
            "project_name": self.project_name,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "status": self.status,
            "tags": self.tags,
            "input": self.input_data,
            "output": self.output_data,
            "metadata": self.metadata,
            "steps": [step.to_dict() for step in self.steps],
        }


