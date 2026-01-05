-- SQLite schema for X-Ray backend

CREATE TABLE IF NOT EXISTS traces (
    id TEXT PRIMARY KEY,
    trace_id TEXT UNIQUE NOT NULL,
    pipeline_name TEXT NOT NULL,
    project_name TEXT,
    started_at TIMESTAMP NOT NULL,
    ended_at TIMESTAMP,
    status TEXT DEFAULT 'success',
    tags TEXT,  -- JSON array as string
    input_data TEXT,  -- JSON as string
    output_data TEXT,  -- JSON as string
    metadata TEXT,  -- JSON as string
    trace_json TEXT NOT NULL,  -- Full trace as JSON string
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Indexed fields for fast queries
    has_high_reduction BOOLEAN DEFAULT 0,  -- Pre-computed flag
    max_reduction_percentage REAL DEFAULT 0,
    artifact_types TEXT  -- JSON array of artifact types found in trace
);

-- Indexes for common queries
CREATE INDEX IF NOT EXISTS idx_pipeline_name ON traces(pipeline_name);
CREATE INDEX IF NOT EXISTS idx_status ON traces(status);
CREATE INDEX IF NOT EXISTS idx_started_at ON traces(started_at DESC);
CREATE INDEX IF NOT EXISTS idx_project_name ON traces(project_name);
CREATE INDEX IF NOT EXISTS idx_high_reduction ON traces(has_high_reduction);

-- For tag searches (requires full-text search or JSON parsing)
CREATE INDEX IF NOT EXISTS idx_tags ON traces(tags);

-- For artifact type searches
CREATE INDEX IF NOT EXISTS idx_artifact_types ON traces(artifact_types);

