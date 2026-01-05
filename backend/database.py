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
        
        with self.get_connection() as conn:
            conn.execute("""
                INSERT INTO traces (
                    id, trace_id, pipeline_name, project_name,
                    started_at, ended_at, status, tags,
                    input_data, output_data, metadata, trace_json,
                    has_high_reduction, max_reduction_percentage
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                trace.id,
                trace.trace_id,
                trace.pipeline_name,
                trace.project_name,
                trace.started_at.isoformat(),
                trace.ended_at.isoformat() if trace.ended_at else None,
                trace.status,
                json.dumps(trace.tags),
                json.dumps(trace.input) if trace.input else None,
                json.dumps(trace.output) if trace.output else None,
                json.dumps(trace.metadata),
                json.dumps(trace.model_dump(mode="json")),  # Full trace as JSON
                has_high_reduction,
                max_reduction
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
        
        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"
        
        with self.get_connection() as conn:
            # Get total count
            count_sql = f"SELECT COUNT(*) as count FROM traces WHERE {where_sql}"
            total = conn.execute(count_sql, params).fetchone()["count"]
            
            # Get traces
            query_sql = f"""
                SELECT 
                    id, trace_id, pipeline_name, status, 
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
                started_at = datetime.fromisoformat(row["started_at"])
                ended_at = datetime.fromisoformat(row["ended_at"]) if row["ended_at"] else None
                
                traces.append({
                    "id": row["id"],
                    "trace_id": row["trace_id"],
                    "pipeline_name": row["pipeline_name"],
                    "status": row["status"],
                    "started_at": started_at,
                    "ended_at": ended_at,
                    "tags": json.loads(row["tags"]),
                    "step_count": len(trace_json.get("steps", [])),
                    "has_high_reduction": bool(row["has_high_reduction"])
                })
            
            return traces, total

