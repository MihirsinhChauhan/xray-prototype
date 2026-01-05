import sqlite3
import json
from typing import List, Optional, Dict, Any
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime
from .models import TraceModel

class Database:
    """SQLite database handler for X-Ray traces."""
    
    def __init__(self, db_path: str = "xray.db"):
        self.db_path = db_path
        self._init_db()
    
    def _init_db(self):
        """Initialize database schema."""
        with self.get_connection() as conn:
            # Read and execute schema
            schema_path = Path(__file__).parent / "schema.sql"
            with open(schema_path, "r") as f:
                conn.executescript(f.read())
            conn.commit()
    
    @contextmanager
    def get_connection(self):
        """Get a database connection with context manager."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable dict-like access
        try:
            yield conn
        finally:
            conn.close()
    
    def insert_trace(self, trace: TraceModel) -> str:
        """
        Insert a trace into the database.
        Returns the trace_id.
        """
        # Pre-compute derived fields
        has_high_reduction, max_reduction = self._compute_reduction_flags(trace)
        artifact_types = self._extract_artifact_types(trace)
        
        with self.get_connection() as conn:
            # Normalize datetimes to naive (UTC) before storing
            started_at_naive = trace.started_at
            if started_at_naive.tzinfo is not None:
                started_at_naive = started_at_naive.replace(tzinfo=None)
            
            ended_at_naive = None
            if trace.ended_at:
                ended_at_naive = trace.ended_at
                if ended_at_naive.tzinfo is not None:
                    ended_at_naive = ended_at_naive.replace(tzinfo=None)
            
            conn.execute("""
                INSERT INTO traces (
                    id, trace_id, pipeline_name, project_name,
                    started_at, ended_at, status, tags,
                    input_data, output_data, metadata, trace_json,
                    has_high_reduction, max_reduction_percentage, artifact_types
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                trace.id,
                trace.trace_id,
                trace.pipeline_name,
                trace.project_name,
                started_at_naive.isoformat(),
                ended_at_naive.isoformat() if ended_at_naive else None,
                trace.status,
                json.dumps(trace.tags),
                json.dumps(trace.input) if trace.input else None,
                json.dumps(trace.output) if trace.output else None,
                json.dumps(trace.metadata),
                json.dumps(trace.model_dump(mode="json")),  # Full trace as JSON
                has_high_reduction,
                max_reduction,
                json.dumps(artifact_types)
            ))
            conn.commit()
        
        return trace.trace_id
    
    def _compute_reduction_flags(self, trace: TraceModel) -> tuple[bool, float]:
        """
        Compute derived fields for queryability.
        Returns (has_high_reduction, max_reduction_percentage)
        """
        max_reduction = 0.0
        
        for step in trace.steps:
            for artifact in step.artifacts:
                if artifact.type == "reduction_summary":
                    reduction_pct = artifact.data.get("reduction_percentage", 0)
                    max_reduction = max(max_reduction, reduction_pct)
        
        has_high_reduction = max_reduction > 90.0
        return has_high_reduction, max_reduction
    
    def _extract_artifact_types(self, trace: TraceModel) -> List[str]:
        """
        Extract all unique artifact types from a trace.
        Returns sorted list of artifact type strings.
        """
        artifact_types = set()
        for step in trace.steps:
            for artifact in step.artifacts:
                artifact_types.add(artifact.type)
        return sorted(list(artifact_types))
    
    def get_trace(self, trace_id: str) -> Optional[Dict[str, Any]]:
        """Get a full trace by trace_id."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT trace_json FROM traces WHERE trace_id = ?",
                (trace_id,)
            ).fetchone()
            
            if row:
                return json.loads(row["trace_json"])
            return None
    
    def query_traces(
        self,
        pipeline: Optional[str] = None,
        project: Optional[str] = None,
        status: Optional[str] = None,
        tag: Optional[str] = None,
        high_reduction: bool = False,
        has_artifact_type: Optional[str] = None,
        started_after: Optional[datetime] = None,
        started_before: Optional[datetime] = None,
        min_duration: Optional[float] = None,
        max_duration: Optional[float] = None,
        limit: int = 50,
        offset: int = 0
    ) -> tuple[List[Dict], int]:
        """
        Query traces with filters.
        Returns (list of trace summaries, total count).
        """
        # Build WHERE clause
        where_clauses = []
        params = []
        
        if pipeline:
            where_clauses.append("pipeline_name = ?")
            params.append(pipeline)
        
        if project:
            where_clauses.append("project_name = ?")
            params.append(project)
        
        if status:
            where_clauses.append("status = ?")
            params.append(status)
        
        if tag:
            where_clauses.append("tags LIKE ?")
            params.append(f'%"{tag}"%')
        
        if high_reduction:
            where_clauses.append("has_high_reduction = 1")
        
        if has_artifact_type:
            where_clauses.append("artifact_types LIKE ?")
            params.append(f'%"{has_artifact_type}"%')
        
        if started_after:
            # Ensure naive datetime before converting to string
            if started_after.tzinfo is not None:
                started_after = started_after.replace(tzinfo=None)
            where_clauses.append("started_at >= ?")
            params.append(started_after.isoformat())
        
        if started_before:
            # Ensure naive datetime before converting to string
            if started_before.tzinfo is not None:
                started_before = started_before.replace(tzinfo=None)
            where_clauses.append("started_at <= ?")
            params.append(started_before.isoformat())
        
        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"
        
        with self.get_connection() as conn:
            # Get total count
            count_sql = f"SELECT COUNT(*) as count FROM traces WHERE {where_sql}"
            total = conn.execute(count_sql, params).fetchone()["count"]
            
            # Get traces
            query_sql = f"""
                SELECT 
                    id, trace_id, pipeline_name, project_name, status, 
                    started_at, ended_at, tags, trace_json,
                    has_high_reduction
                FROM traces 
                WHERE {where_sql}
                ORDER BY started_at DESC
                LIMIT ? OFFSET ?
            """
            rows = conn.execute(query_sql, params + [limit, offset]).fetchall()
            
            # Build response
            traces = []
            for row in rows:
                trace_json = json.loads(row["trace_json"])
                # Parse datetime strings back to datetime objects
                # Normalize all to naive datetimes for consistent handling
                started_at_str = str(row["started_at"])
                ended_at_str = str(row["ended_at"]) if row["ended_at"] else None
                
                # Helper function to parse and normalize to naive datetime
                def parse_naive_dt(dt_str: str) -> datetime:
                    """Parse datetime string and return naive datetime."""
                    # Remove timezone indicators: Z, +HH:MM, -HH:MM
                    dt_str_clean = dt_str.replace('Z', '')
                    # Remove timezone offset if present (e.g., +00:00 or -05:00)
                    if '+' in dt_str_clean:
                        dt_str_clean = dt_str_clean.split('+')[0]
                    elif dt_str_clean.count('-') > 2:  # Has timezone offset (YYYY-MM-DDTHH:MM:SS-HH:MM)
                        # Find the last occurrence of '-' that starts timezone
                        parts = dt_str_clean.rsplit('-', 1)
                        if len(parts) == 2 and ':' in parts[1]:  # Timezone format -HH:MM
                            dt_str_clean = parts[0]
                    # Parse and ensure naive
                    dt = datetime.fromisoformat(dt_str_clean)
                    # Ensure naive (strip timezone if somehow still present)
                    if dt.tzinfo is not None:
                        dt = dt.replace(tzinfo=None)
                    return dt
                
                try:
                    started_at = parse_naive_dt(started_at_str)
                    ended_at = parse_naive_dt(ended_at_str) if ended_at_str else None
                    
                    # Compute duration (both are guaranteed to be naive)
                    duration = None
                    if ended_at and started_at:
                        # Double-check both are naive before subtraction
                        if started_at.tzinfo is not None:
                            started_at = started_at.replace(tzinfo=None)
                        if ended_at.tzinfo is not None:
                            ended_at = ended_at.replace(tzinfo=None)
                        duration = (ended_at - started_at).total_seconds()
                except Exception as e:
                    import logging
                    logger = logging.getLogger("xray-backend")
                    logger.error(f"Error parsing datetimes: {e}, started_at_str: {started_at_str}, ended_at_str: {ended_at_str}")
                    raise
                
                # Apply duration filters if specified
                if min_duration is not None and (duration is None or duration < min_duration):
                    continue
                if max_duration is not None and (duration is not None and duration > max_duration):
                    continue
                
                traces.append({
                    "id": row["id"],
                    "trace_id": row["trace_id"],
                    "pipeline_name": row["pipeline_name"],
                    "project_name": row["project_name"] if row["project_name"] else None,
                    "status": row["status"],
                    "started_at": started_at,
                    "ended_at": ended_at,
                    "tags": json.loads(row["tags"]),
                    "step_count": len(trace_json.get("steps", [])),
                    "has_high_reduction": bool(row["has_high_reduction"]),
                    "duration": duration
                })
            
            # Re-count after duration filtering
            if min_duration is not None or max_duration is not None:
                # Need to re-count with duration filter applied
                # For simplicity, we'll do a post-filter count
                # In production, this should be done in SQL
                total = len(traces) + offset if len(traces) == limit else len(traces)
            else:
                total = conn.execute(count_sql, params).fetchone()["count"]
            
            return traces, total

