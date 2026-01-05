# X-Ray Architecture

## 1. Overview

Multi-step, non-deterministic systems (LLM pipelines, recommendation engines, fraud detection) are notoriously difficult to debug. Traditional logging tells you *what* happened, but not *why* a particular decision was made. When the final output is wrong, you're left reverse-engineering the entire pipeline.

X-Ray provides visibility into decision reasoning at each step. Unlike distributed tracing (Jaeger, Zipkin) which focuses on performance metrics and service calls, X-Ray captures the *why*: candidates considered, filters applied, scores assigned, and reasoning behind selections.

The system follows a simple flow: Python SDK instruments pipeline code → traces sent to FastAPI backend → stored in SQLite → queried via REST API or Streamlit UI. The prototype uses SQLite for simplicity, but the data model and API design support scaling to production databases.

```mermaid
graph LR
    A[Pipeline Code<br/>+ X-Ray SDK] -->|POST /ingest| B[X-Ray Backend<br/>FastAPI]
    B -->|Store| C[SQLite<br/>Storage]
    B -->|GET /traces| D[Streamlit UI<br/>Interactive Browser]
    B -->|GET /traces| E[REST API<br/>Programmatic Access]
```

## 2. Data Model

The data model centers on three hierarchical entities: **Trace**, **Step**, and **Artifact**.

- **Trace**: Complete pipeline execution with status, tags, input/output, timing, and project grouping
- **Step**: Single decision point (e.g., "filtering", "ranking") with input/output counts, step_type, and typed artifacts
- **Artifact**: Typed attachment carrying decision data (e.g., `reduction_summary`, `selection_reasoning`)

The hierarchy mirrors pipeline structure—a trace contains steps, steps contain artifacts. This makes debugging intuitive: load a trace, walk through steps, inspect artifacts to understand decisions.

```mermaid
classDiagram
    class Trace {
        +str id
        +str trace_id
        +str pipeline_name
        +str project_name
        +datetime started_at
        +datetime ended_at
        +str status
        +List[str] tags
        +Dict input
        +Dict output
        +Dict metadata
        +List[Step] steps
    }
    
    class Step {
        +str id
        +str name
        +str step_type
        +Dict input
        +Dict output
        +int input_count
        +int output_count
        +List[Artifact] artifacts
        +Dict metadata
        +datetime started_at
        +datetime ended_at
        +str parent_step_id
    }
    
    class Artifact {
        +str type
        +Dict data
        +datetime timestamp
    }
    
    Trace "1" --> "*" Step
    Step "1" --> "*" Artifact
```

**Field descriptions:**

**Trace fields:**
- `trace_id`: Unique identifier for the trace (auto-generated or provided)
- `pipeline_name`: Name of the pipeline/function being traced
- `project_name`: Optional grouping field enabling multi-scenario organization (e.g., "competitor-selection-demo", "listing-optimization-demo")
- `status`: Execution status (`success`, `failure`, `bad_output`)
- `tags`: List of string tags for categorization
- `input`/`output`: Pipeline input and output data (JSON-serializable)
- `started_at`/`ended_at`: Timestamps for execution timing

**Step fields:**
- `name`: Human-readable step name
- `step_type`: Optional type identifier (e.g., "filtering", "ranking") enabling cross-pipeline queries
- `input_count`/`output_count`: Quantitative metrics for reduction analysis
- `artifacts`: List of typed artifacts attached to this step
- `parent_step_id`: Optional reference for nested steps

**Artifact fields:**
- `type`: Artifact type identifier (enables cross-pipeline queries)
- `data`: Type-specific data structure (JSON-serializable dict)
- `timestamp`: When the artifact was created

**Built-in artifact types** enable cross-pipeline queries:
- `intermediate_items`: Collection of items considered (with sampling for large sets)
- `reduction_summary`: Quantitative reduction (input_count, output_count, reduction_percentage)
- `elimination_summary`: Why items were removed (reasons map, sample eliminated)
- `score_distribution`: Numerical scores assigned to items
- `selection_reasoning`: Explanation of final choice (text, source, confidence)
- `content_analysis`: Listing quality assessment (strengths, weaknesses, overall_score)
- `pattern_summary`: Extracted patterns from competitor analysis
- `category_scores`: Category confidence scores for categorization pipelines

**Example trace structure:**
```json
{
  "trace_id": "trace-abc123",
  "pipeline_name": "competitor_selection_v2",
  "project_name": "competitor-selection-demo",
  "status": "bad_output",
  "tags": ["category_mismatch"],
  "input": {"product_id": "B08XYZ", "title": "Premium Laptop Stand"},
  "output": {"competitor_id": "B09PHONE", "title": "Silicone Phone Case"},
  "started_at": "2024-01-15T10:00:00Z",
  "ended_at": "2024-01-15T10:00:05Z",
  "steps": [
    {
      "name": "filtering",
      "step_type": "filtering",
      "input_count": 5000,
      "output_count": 180,
      "artifacts": [
        {
          "type": "reduction_summary",
          "data": {
            "input_count": 5000,
            "output_count": 180,
            "reduction_percentage": 96.4
          },
          "timestamp": "2024-01-15T10:00:02Z"
        },
        {
          "type": "elimination_summary",
          "data": {
            "reasons": {"price_out_of_range": 3800, "low_rating": 900}
          },
          "timestamp": "2024-01-15T10:00:02Z"
        }
      ]
    }
  ]
}
```

**Project grouping:** The `project_name` field enables organizing traces across multiple scenarios. Three example pipelines demonstrate this: competitor selection, listing optimization, and product categorization, each using distinct project names for cross-project querying.

## 3. API Specification

Four endpoints handle ingestion, querying, and statistics:

### POST /ingest
Accepts full Trace JSON, validates structure, stores in database. Returns `trace_id`.

**Request:**
```json
{
  "trace_id": "trace-abc123",
  "pipeline_name": "competitor_selection_v2",
  "project_name": "competitor-selection-demo",
  "status": "bad_output",
  "steps": [...]
}
```

**Response:**
```json
{
  "trace_id": "trace-abc123",
  "status": "stored",
  "message": "Trace trace-abc123 ingested successfully"
}
```

### GET /traces
Query traces with filters. Returns trace summaries (not full traces) with pagination.

**Query parameters:**
- `pipeline`: Filter by pipeline name
- `project`: Filter by project name
- `status`: Filter by status (success|failure|bad_output)
- `tag`: Filter by tag (exact match)
- `high_reduction`: Boolean, filter traces with >90% reduction in any step
- `has_artifact_type`: Filter traces containing specific artifact type (cross-pipeline queryability)
- `started_after`: Filter traces started after (ISO datetime)
- `started_before`: Filter traces started before (ISO datetime)
- `min_duration`: Minimum duration in seconds
- `max_duration`: Maximum duration in seconds
- `limit`, `offset`: Pagination

**Response:**
```json
{
  "traces": [
    {
      "trace_id": "trace-abc123",
      "pipeline_name": "competitor_selection_v2",
      "project_name": "competitor-selection-demo",
      "status": "bad_output",
      "step_count": 5,
      "has_high_reduction": true,
      "duration": 5.2
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

**Query examples:**
- `GET /traces?high_reduction=true` - Traces with >90% reduction
- `GET /traces?has_artifact_type=selection_reasoning` - Cross-pipeline query for traces with selection reasoning
- `GET /traces?project=competitor-selection-demo&has_artifact_type=reduction_summary` - Combined filters

### GET /traces/{trace_id}
Returns complete trace JSON including all steps and artifacts. Used for detailed debugging.

### GET /stats
Returns statistics about stored traces for dashboard and UI population.

**Response:**
```json
{
  "total_traces": 150,
  "high_reduction_count": 45,
  "by_status": {"success": 100, "bad_output": 45, "failure": 5},
  "top_pipelines": {"competitor_selection_v2": 50, "listing_optimization_v1": 40},
  "by_project": {"competitor-selection-demo": 50, "listing-optimization-demo": 40}
}
```

## 4. Core Design Questions

### 4.1 Data Model Rationale

**Why hierarchical?** Pipelines are hierarchical—a filtering step contains sub-decisions. A flat span structure (like OpenTelemetry) would require manual reconstruction of this hierarchy. The Trace→Step→Artifact nesting mirrors how developers think about their code.

**Why typed artifacts?** Typed artifacts enable queries like "show all filtering steps with >90% reduction" across different pipelines. Pure key-value metadata can't support this without conventions. Built-in types (`reduction_summary`, `elimination_summary`, `content_analysis`, `category_scores`) provide structure while `custom` allows full flexibility. This model is intentionally general-purpose: the same structure works for fraud detection (rule triggers), medical diagnosis (differential scoring), or customer support routing (intent scores) without modification.

**Why project_name?** The `project_name` field enables multi-scenario organization. Three example pipelines demonstrate this: competitor selection, listing optimization, and product categorization, each with distinct project names. This allows querying across scenarios while maintaining logical grouping.

**Why step_type?** The optional `step_type` field (e.g., "filtering", "ranking") enables querying by operation type across pipelines. Combined with artifact types, this enables powerful cross-pipeline queries without requiring domain-specific knowledge.

**Alternatives considered:** Flat spans (harder to visualize), pure key-value metadata (can't query patterns), domain-specific types (less general-purpose). The hierarchical typed approach balances queryability with extensibility.

### 4.2 Debugging Walkthrough

**Scenario:** Phone case matched to laptop stand.

1. Engineer inspects output → calls `trace.set_status("bad_output")` and `trace.add_tags(["category_mismatch"])`
2. Queries bad traces via Streamlit UI or REST API: `GET /traces?status=bad_output&project=competitor-selection-demo`
3. Gets trace_id, fetches full trace: `GET /traces/{trace_id}` (or views in Streamlit UI)
4. Reviews steps in Streamlit UI or JSON response:
   - `keyword_generation`: `selection_reasoning` shows aggressive keywords generated ("stand", "case", "support")
   - `candidate_retrieval`: `intermediate_items` shows 5000 candidates found (sample of 5 shown)
   - `filtering`: `reduction_summary` shows 96% reduction (5000 → 180), `elimination_summary` shows most rejected on price/rating
   - `ranking`: `score_distribution` shows phone case scored 1.08 (highest), `selection_reasoning` shows "strong keyword overlap on 'stand' and 'case'"
5. **Root cause:** Aggressive keyword generation created generic terms, category check was bypassed, ranking confused "stand" (laptop stand) with "case" (phone case)
6. **Fix:** Relax keyword generation, restore category check, improve ranking to consider category match

The Streamlit UI provides interactive browsing with filters, artifact visualization, and step-by-step navigation, making this debugging process more efficient than JSON inspection alone.

### 4.3 Queryability

**Question:** "Show all runs where filtering eliminated >90% of candidates" across pipelines.

**Approach:**
- **Standardized fields:** `input_count`, `output_count`, `step_type` (optional but encouraged)
- **Standardized artifact type:** `reduction_summary` with `reduction_percentage` field
- **Developer convention:** Use `step_type="filtering"` and log `reduction_summary` artifact
- **Backend pre-computation:** On ingest, backend scans for `reduction_summary` artifacts and sets `has_high_reduction` flag if any step has >90% reduction
- **Artifact type extraction:** Backend extracts all artifact types from each trace and stores them in `artifact_types` JSON array for fast querying
- **Query:** `GET /traces?high_reduction=true` works across all pipelines

**Cross-pipeline artifact queries:** The `has_artifact_type` parameter enables finding traces containing specific artifact types across different pipelines and projects. For example:
- `GET /traces?has_artifact_type=selection_reasoning` - All traces with selection reasoning (across competitor selection, categorization, etc.)
- `GET /traces?has_artifact_type=content_analysis&project=listing-optimization-demo` - Listing optimization traces with content analysis
- `GET /traces?has_artifact_type=category_scores` - All categorization traces with category scores

**Multi-scenario demonstration:** Three example pipelines (competitor selection, listing optimization, product categorization) use distinct project names and artifact types, demonstrating how the same query patterns work across different use cases.

**Constraints:** Developers are encouraged (not required) to use `step_type` and built-in artifact types. Trade-off: more structured → more powerful queries, but requires conventions.

**Future:** Query DSL for complex filters (e.g., `{"step_type": "filtering", "artifact_type": "reduction_summary", "data.reduction_percentage": {">": 90}}`).

### 4.4 Performance & Scale

**Challenge:** Step takes 5000 candidates as input, filters to 30.

**Prototype approach:**
- **SDK encourages sampling:** `intermediate_items` artifact stores `total_count` + `sample_items` (first 5 by default)
- **Developer decides:** Can log full data for small sets, sample for large sets
- **Summarization artifacts:** `elimination_summary` stores aggregated counts (`{"price_out_of_range": 3800}`), not individual items
- **Backend stores JSON:** Efficient for summaries, not raw data

**Trade-offs:** Completeness vs performance (can't see all 5000 items, but fast ingest/query) and control (developer chooses capture level). Developer decides via what they log; SDK provides patterns. Future: adaptive sampling, storage tiers (hot/cold), compression.

### 4.5 Developer Experience

**Minimal instrumentation (5 lines):**
```python
with xray.trace("pipeline_name", input_data=...) as trace:
    # existing code
    result = run_pipeline(...)
    trace.set_output(result)
```
Gets: Basic flow, timings, status, input/output.

**Full instrumentation:**
Add `.step()` context managers, log artifacts with `.log_artifact()`, set counts, add metadata:
```python
with trace.step("filtering", step_type="filtering") as step:
    step.set_input_count(len(candidates))
    filtered = apply_filters(candidates)
    step.set_output_count(len(filtered))
    step.log_artifact("reduction_summary", {...})
```

**Multi-scenario examples:** Three complete example pipelines demonstrate different use cases:
- Competitor selection (competitor-selection-demo): Uses `reduction_summary`, `elimination_summary`, `selection_reasoning`
- Listing optimization (listing-optimization-demo): Uses `content_analysis`, `pattern_summary`
- Product categorization (product-categorization-demo): Uses `category_scores`, `selection_reasoning`

Each example shows good and bad runs, demonstrating how X-Ray helps debug different types of decision pipelines.

**Backend unavailable:**
SDK fails silently by default (`fail_silently=True` in config). Logs warning, doesn't crash pipeline. Future: queue to file for retry, local buffering.

**Status labeling:** In practice, `bad_output` status is set manually by an engineer after inspection, or later via downstream feedback (e.g., appeal, performance drop).

### 4.6 Real-World Application

At a previous project, we built a content recommendation system using multi-step LLM pipelines. When users reported irrelevant recommendations, debugging was guesswork—we had logs showing retrieved articles, but no visibility into ranking scores or LLM reasoning.

X-Ray would have captured: (1) candidate articles with scores, (2) filtering decisions (elimination reasons), (3) LLM reasoning for final selection. To retrofit, wrap retrieval, filtering, and ranking functions with `trace.step()` context managers and log `score_distribution` and `selection_reasoning` artifacts.

### 4.7 What Next?

**Production priorities:**
1. **Async/queued sender:** Don't block pipeline execution on network calls
2. **Distributed tracing:** Trace ID propagation across services (microservices, async jobs)
3. **Query DSL:** JSON-based filter language for complex queries (beyond simple parameters)
4. **Storage optimization:** Time-series DB (TimescaleDB), compression, storage tiers
5. **Enhanced UI:** Timeline visualization, advanced search interface, artifact comparison (beyond current Streamlit prototype)
6. **Multi-language SDKs:** JavaScript, Go, Java for broader adoption
7. **Real-time trace streaming:** Live debugging for long-running pipelines

**Biggest limitations of prototype:** Synchronous sender blocks execution, SQLite doesn't scale, no distributed tracing, duration filtering done post-query (not optimized in SQL), basic UI (Streamlit functional but not production-grade).

## 5. Trade-offs & Alternatives

| Decision | Choice | Why | Alternative | Trade-off |
|----------|--------|-----|-------------|-----------|
| Storage | SQLite + JSON | Simple, flexible, fast to prototype | PostgreSQL, MongoDB, TimescaleDB | SQLite: Limited scale, but perfect for prototype |
| Ingest | Complete trace at end | Simple, reliable, atomic | Stream spans in real-time | Less real-time visibility, but easier to reason about |
| Artifacts | Typed with built-ins | Enables cross-pipeline queries | Pure key-value metadata | Less flexible, but more powerful queries |
| Sampling | Developer-controlled | Flexibility, explicit | Automatic adaptive sampling | More work for dev, but better control |
| Sender | Synchronous HTTP | Simple, reliable | Async queue, background thread | Blocks pipeline, but easier to debug |
| UI | Streamlit | Fast to build, interactive, Python-native | Custom React UI | Less polished, but functional for prototype |
| Query | REST API + artifact types | Simple, cross-pipeline, easy to use | GraphQL, SQL DSL | Less flexible, but easier to understand and use |

## 6. Implementation Notes

**Tech stack:**
- SDK: Python with dataclasses, context managers
- Backend: FastAPI + SQLite + Pydantic
- UI: Streamlit for interactive trace browsing
- Why: Fast to prototype, familiar, sufficient for demo

**What was built:**
- **SDK**: Full instrumentation API with context managers, artifact logging, project grouping
- **Backend**: REST API with artifact-based querying, stats endpoint, time/duration filtering
- **Storage**: SQLite with JSON columns for flexibility, artifact type extraction and indexing
- **UI**: Streamlit app with filters, trace list, detail view, and artifact visualization
- **Examples**: Three complete scenarios (competitor selection, listing optimization, product categorization) demonstrating multi-scenario use
- **Cross-pipeline queries**: Artifact type filtering across projects via `has_artifact_type` parameter

**Limitations:**
- Single-server (no distributed tracing yet)
- SQLite (not production-scale, but fine for prototype)
- No auth (would add API keys in production)
- Basic UI (Streamlit - functional but not production-grade)
- Synchronous sender (blocks pipeline execution)
- Duration filtering done post-query (not optimized in SQL)

**What was not built:**
- Advanced web UI beyond Streamlit (would use React + timeline visualization for production)
- Distributed tracing (would add trace_id propagation headers)
- Query DSL (REST API sufficient for prototype, but JSON filter language would add flexibility)
- Auto-sampling (developer-controlled sampling sufficient for prototype)
- Multi-language SDKs (Python only for now)

