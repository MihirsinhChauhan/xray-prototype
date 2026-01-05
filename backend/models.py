from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime

class ArtifactModel(BaseModel):
    type: str
    data: Dict[str, Any]
    timestamp: datetime

class StepModel(BaseModel):
    id: str
    name: str
    step_type: Optional[str] = None
    input: Optional[Dict[str, Any]] = None
    output: Optional[Dict[str, Any]] = None
    input_count: Optional[int] = None
    output_count: Optional[int] = None
    artifacts: List[ArtifactModel] = []
    metadata: Dict[str, Any] = {}
    started_at: datetime
    ended_at: Optional[datetime] = None
    parent_step_id: Optional[str] = None

class TraceModel(BaseModel):
    id: str
    trace_id: str
    pipeline_name: str
    project_name: Optional[str] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    status: str = "success"
    tags: List[str] = []
    input: Optional[Dict[str, Any]] = None
    output: Optional[Dict[str, Any]] = None
    metadata: Dict[str, Any] = {}
    steps: List[StepModel] = []

class IngestResponse(BaseModel):
    trace_id: str
    status: str = "stored"
    message: str = "Trace ingested successfully"

class TraceListItem(BaseModel):
    """Lightweight trace summary for list queries."""
    id: str
    trace_id: str
    pipeline_name: str
    project_name: Optional[str] = None
    status: str
    started_at: datetime
    ended_at: Optional[datetime]
    tags: List[str]
    step_count: int
    has_high_reduction: bool
    duration: Optional[float] = None  # Duration in seconds

class TraceQueryResponse(BaseModel):
    traces: List[TraceListItem]
    total: int
    limit: int
    offset: int

