from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
from datetime import datetime
import logging

from .models import TraceModel, IngestResponse, TraceQueryResponse, TraceListItem
from .database import Database
from .config import BackendConfig

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("xray-backend")

# Initialize
config = BackendConfig.from_env()
db = Database(config.database_path)

# FastAPI app
app = FastAPI(
    title="X-Ray API",
    description="API for ingesting and querying decision traces",
    version="0.1.0"
)

# CORS for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    """Health check endpoint."""
    return {
        "service": "X-Ray Backend",
        "status": "running",
        "version": "0.1.0"
    }

@app.post("/ingest", response_model=IngestResponse)
async def ingest_trace(trace: TraceModel):
    """
    Ingest a new trace from the SDK.
    
    Validates the trace structure and stores it in the database.
    """
    try:
        logger.info(f"Ingesting trace: {trace.trace_id} from pipeline: {trace.pipeline_name}")
        
        trace_id = db.insert_trace(trace)
        
        return IngestResponse(
            trace_id=trace_id,
            status="stored",
            message=f"Trace {trace_id} ingested successfully"
        )
    
    except Exception as e:
        logger.error(f"Error ingesting trace: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/traces", response_model=TraceQueryResponse)
async def query_traces(
    pipeline: Optional[str] = Query(None, description="Filter by pipeline name"),
    project: Optional[str] = Query(None, description="Filter by project name"),
    status: Optional[str] = Query(None, description="Filter by status (success|failure|bad_output)"),
    tag: Optional[str] = Query(None, description="Filter by tag"),
    high_reduction: bool = Query(False, description="Filter traces with >90% candidate reduction"),
    has_artifact_type: Optional[str] = Query(None, description="Filter traces containing specific artifact type"),
    started_after: Optional[str] = Query(None, description="Filter traces started after (ISO datetime)"),
    started_before: Optional[str] = Query(None, description="Filter traces started before (ISO datetime)"),
    min_duration: Optional[float] = Query(None, description="Minimum duration in seconds"),
    max_duration: Optional[float] = Query(None, description="Maximum duration in seconds"),
    limit: int = Query(50, ge=1, le=200, description="Max results to return"),
    offset: int = Query(0, ge=0, description="Offset for pagination")
):
    """
    Query traces with various filters.
    
    Supports filtering by:
    - Pipeline name
    - Project name
    - Status
    - Tags
    - High reduction flag (any step with >90% reduction)
    - Artifact type (cross-pipeline queryability)
    - Time range (started_after, started_before)
    - Duration range (min_duration, max_duration)
    
    Returns a list of trace summaries (not full traces).
    """
    try:
        # Parse datetime strings and normalize to naive datetimes
        started_after_dt = None
        if started_after:
            started_after_dt = datetime.fromisoformat(started_after.replace('Z', '+00:00'))
            if started_after_dt.tzinfo is not None:
                started_after_dt = started_after_dt.replace(tzinfo=None)  # Convert to naive
        
        started_before_dt = None
        if started_before:
            started_before_dt = datetime.fromisoformat(started_before.replace('Z', '+00:00'))
            if started_before_dt.tzinfo is not None:
                started_before_dt = started_before_dt.replace(tzinfo=None)  # Convert to naive
        
        traces, total = db.query_traces(
            pipeline=pipeline,
            project=project,
            status=status,
            tag=tag,
            high_reduction=high_reduction,
            has_artifact_type=has_artifact_type,
            started_after=started_after_dt,
            started_before=started_before_dt,
            min_duration=min_duration,
            max_duration=max_duration,
            limit=limit,
            offset=offset
        )
        
        # Convert trace dicts to TraceListItem objects with error handling
        trace_items = []
        for t in traces:
            try:
                # Ensure all datetime fields are naive (create new dict to avoid modifying original)
                trace_data = dict(t)
                if trace_data.get("started_at"):
                    dt = trace_data["started_at"]
                    if isinstance(dt, datetime) and dt.tzinfo is not None:
                        trace_data["started_at"] = dt.replace(tzinfo=None)
                if trace_data.get("ended_at"):
                    dt = trace_data["ended_at"]
                    if isinstance(dt, datetime) and dt is not None and dt.tzinfo is not None:
                        trace_data["ended_at"] = dt.replace(tzinfo=None)
                trace_items.append(TraceListItem(**trace_data))
            except Exception as e:
                logger.error(f"Error creating TraceListItem: {e}, trace data keys: {list(t.keys())}")
                logger.error(f"started_at type: {type(t.get('started_at'))}, value: {t.get('started_at')}")
                logger.error(f"ended_at type: {type(t.get('ended_at'))}, value: {t.get('ended_at')}")
                raise
        
        return TraceQueryResponse(
            traces=trace_items,
            total=total,
            limit=limit,
            offset=offset
        )
    
    except Exception as e:
        logger.error(f"Error querying traces: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/traces/{trace_id}")
async def get_trace(trace_id: str):
    """
    Get a full trace by trace_id.
    
    Returns the complete trace JSON including all steps and artifacts.
    """
    try:
        trace = db.get_trace(trace_id)
        
        if not trace:
            raise HTTPException(status_code=404, detail=f"Trace {trace_id} not found")
        
        return trace
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error retrieving trace: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/stats")
async def get_stats():
    """
    Get basic statistics about stored traces.
    """
    try:
        with db.get_connection() as conn:
            stats = {}
            
            # Total traces
            stats["total_traces"] = conn.execute("SELECT COUNT(*) as count FROM traces").fetchone()["count"]
            
            # By status
            status_counts = conn.execute("""
                SELECT status, COUNT(*) as count 
                FROM traces 
                GROUP BY status
            """).fetchall()
            stats["by_status"] = {row["status"]: row["count"] for row in status_counts}
            
            # By pipeline
            pipeline_counts = conn.execute("""
                SELECT pipeline_name, COUNT(*) as count 
                FROM traces 
                GROUP BY pipeline_name
                ORDER BY count DESC
                LIMIT 10
            """).fetchall()
            stats["top_pipelines"] = {row["pipeline_name"]: row["count"] for row in pipeline_counts}
            
            # By project
            project_counts = conn.execute("""
                SELECT project_name, COUNT(*) as count 
                FROM traces 
                WHERE project_name IS NOT NULL
                GROUP BY project_name
                ORDER BY count DESC
                LIMIT 10
            """).fetchall()
            stats["by_project"] = {row["project_name"]: row["count"] for row in project_counts}
            
            # High reduction traces
            stats["high_reduction_count"] = conn.execute(
                "SELECT COUNT(*) as count FROM traces WHERE has_high_reduction = 1"
            ).fetchone()["count"]
            
            return stats
    
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Run server
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=config.host, port=config.port)

