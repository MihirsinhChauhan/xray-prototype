# X-Ray: Multi-Step Decision Tracing System

X-Ray provides visibility into decision reasoning at each step of multi-step, non-deterministic systems (LLM pipelines, recommendation engines, fraud detection). Unlike traditional logging which tells you *what* happened, X-Ray captures the *why*: candidates considered, filters applied, scores assigned, and reasoning behind selections.

## Setup Instructions

### Prerequisites

- Python 3.11 or higher
- `uv` package manager (recommended) or `pip`

### Installation

1. **Install dependencies:**

```bash
# Using uv (recommended)
uv sync

# Or using pip
pip install -r requirements.txt
```

2. **Start the backend:**

```bash
python -m backend.main
```

The backend will start on `http://localhost:8000` by default. The database (`xray.db`) will be created automatically on first run.

3. **Run examples to populate data:**

```bash
# Competitor selection example
python examples/competitor_selection.py

# Listing optimization example
python examples/listing_optimization.py

# Product categorization example
python examples/product_categorization.py
```

4. **Query traces:**

```bash
# CLI demo
python examples/query_demo.py

# Or use the Streamlit UI
streamlit run ui/streamlit_app.py
```

The UI will open at `http://localhost:8501`.

## Brief Explanation of Approach

X-Ray uses a hierarchical data model (Trace → Step → Artifact) that mirrors how pipelines actually work. Each pipeline execution is a **Trace**, containing **Steps** (decision points), which contain **Artifacts** (typed attachments capturing decision context).

### Key Design Decisions

**Typed Artifacts for Queryability:** Artifacts are typed (e.g., `reduction_summary`, `selection_reasoning`, `score_distribution`) rather than pure key-value metadata. This enables cross-pipeline queries like "show all runs where filtering eliminated >90% of candidates" regardless of which pipeline it was.

**General-Purpose Patterns:** Artifact types capture universal decision patterns (considering items, eliminating items, scoring, choosing) rather than domain-specific concepts. This makes the system work across different use cases—e-commerce, fraud detection, medical diagnosis—without modification.

**Developer-Friendly Integration:** Minimal instrumentation (5 lines) gets basic tracing, with optional full instrumentation for detailed debugging. The SDK fails silently if the backend is unavailable, so it doesn't break production pipelines.

### Architecture Overview

```
Pipeline Code + SDK → POST /ingest → FastAPI Backend → SQLite DB
                                                          ↓
Query Tools / UI ← GET /traces ← FastAPI Backend ←───────┘
```

The SDK instruments pipeline code using context managers. Traces are sent to the FastAPI backend, stored in SQLite (easily upgradeable to PostgreSQL), and queried via REST API or Streamlit UI.

### Example Usage

```python
from sdk import XRay

xray = XRay(api_url="http://localhost:8000", project_name="my-project")

with xray.trace("my_pipeline", input_data={"product_id": "123"}) as trace:
    with trace.step("filtering", step_type="filtering") as step:
        filtered = apply_filters(candidates)
        step.set_input_count(len(candidates))
        step.set_output_count(len(filtered))
        step.log_artifact("reduction_summary", {
            "input_count": len(candidates),
            "output_count": len(filtered),
            "reduction_percentage": (len(candidates) - len(filtered)) / len(candidates) * 100
        })
    trace.set_output({"selected_id": filtered[0]["id"]})
```

For detailed architecture, design decisions, and API specification, see [ARCHITECTURE.md](ARCHITECTURE.md).

## Known Limitations / Future Improvements

### Current Limitations

- **Storage Scale:** SQLite is suitable for development/testing but not production-scale. The data model and API design support scaling to PostgreSQL or TimescaleDB.

- **Synchronous Sender:** SDK sends traces synchronously, which can block pipeline execution. For production, this should be async/queued.

- **No Authentication:** Backend has no authentication. Production use requires API keys or auth middleware.

- **Basic UI:** Streamlit UI is functional but not production-grade. A more polished UI with timeline visualization would improve debugging experience.

- **No Distributed Tracing:** Single-service focus. For microservices, trace ID propagation across services would be needed.

- **Duration Filtering:** Done post-query (not optimized in SQL) which limits performance on large datasets.

- **Sampling Strategy:** Large candidate sets are sampled (first N items) to avoid storage bloat. More sophisticated adaptive sampling would be beneficial.

### Future Improvements

1. **Async/Queued Sender:** Don't block pipeline execution on network calls. Queue traces locally and send asynchronously.

2. **Distributed Tracing:** Trace ID propagation across services (microservices, async jobs) for end-to-end visibility.

3. **Enhanced UI:** Timeline visualization, advanced search interface, artifact comparison, and better visualizations.

4. **Query DSL:** JSON-based filter language for complex queries beyond simple query parameters.

5. **Storage Optimization:** Time-series DB (TimescaleDB), compression, storage tiers (hot/cold), and better indexing strategies.

6. **Multi-Language SDKs:** JavaScript, Go, Java for broader adoption across different tech stacks.

7. **Real-Time Trace Streaming:** Live debugging for long-running pipelines without waiting for completion.

8. **Auto-Sampling Strategies:** Adaptive sampling based on error rates, volume, or other heuristics.

9. **Production Features:** Authentication, rate limiting, data retention policies, and backup/recovery.

For detailed design rationale and trade-offs, see [ARCHITECTURE.md](ARCHITECTURE.md).
