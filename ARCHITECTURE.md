# X-Ray Architecture

## 1. Overview

Multi-step, non-deterministic systems (LLM pipelines, recommendation engines, fraud detection) are notoriously difficult to debug. Traditional logging tells you *what* happened, but not *why* a particular decision was made. When the final output is wrong, you're left reverse-engineering the entire pipeline.

X-Ray provides visibility into decision reasoning at each step. Unlike distributed tracing (Jaeger, Zipkin) which focuses on performance metrics and service calls, X-Ray captures the *why*: candidates considered, filters applied, scores assigned, and reasoning behind selections.

The system follows a simple flow: Python SDK instruments pipeline code → traces sent to FastAPI backend → stored in SQLite → queried via REST API. The prototype uses SQLite for simplicity, but the data model and API design support scaling to production databases.

```mermaid
graph LR
    A[Pipeline Code<br/>+ X-Ray SDK] -->|POST /ingest| B[X-Ray Backend<br/>FastAPI]
    B -->|Store| C[SQLite<br/>Storage]
    B -->|GET /traces| D[Query/Debug<br/>Tools]
```

## 2. Data Model

The data model centers on three hierarchical entities: **Trace**, **Step**, and **Artifact**.

- **Trace**: Complete pipeline execution with status, tags, input/output, and timing
- **Step**: Single decision point (e.g., "filtering", "ranking") with input/output counts and typed artifacts
- **Artifact**: Typed attachment carrying decision data (e.g., `reduction_summary`, `selection_reasoning`)

The hierarchy mirrors pipeline structure—a trace contains steps, steps contain artifacts. This makes debugging intuitive: load a trace, walk through steps, inspect artifacts to understand decisions.

**Built-in artifact types** enable cross-pipeline queries:
- `intermediate_items`: Collection of items considered (with sampling for large sets)
- `reduction_summary`: Quantitative reduction (input_count, output_count, reduction_percentage)
- `elimination_summary`: Why items were removed (reasons map, sample eliminated)
- `score_distribution`: Numerical scores assigned to items
- `selection_reasoning`: Explanation of final choice (text, source, confidence)

**Example trace structure:**
```json
{
  "trace_id": "trace-abc123",
  "pipeline_name": "competitor_selection_v2",
  "status": "bad_output",
  "input": {"product_id": "B08XYZ", "title": "Premium Laptop Stand"},
  "output": {"competitor_id": "B09PHONE", "title": "Silicone Phone Case"},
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
          }
        },
        {
          "type": "elimination_summary",
          "data": {
            "reasons": {"price_out_of_range": 3800, "low_rating": 900}
          }
        }
      ]
    }
  ]
}
```

## 3. API Specification

Three endpoints handle ingestion and querying:

### POST /ingest
Accepts full Trace JSON, validates structure, stores in database. Returns `trace_id`.

**Request:**
```json
{
  "trace_id": "trace-abc123",
  "pipeline_name": "competitor_selection_v2",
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
- `status`: Filter by status (success|failure|bad_output)
- `tag`: Filter by tag
- `high_reduction`: Boolean, filter traces with >90% reduction in any step
- `limit`, `offset`: Pagination

**Response:**
```json
{
  "traces": [
    {
      "trace_id": "trace-abc123",
      "pipeline_name": "competitor_selection_v2",
      "status": "bad_output",
      "step_count": 5,
      "has_high_reduction": true
    }
  ],
  "total": 1,
  "limit": 50,
  "offset": 0
}
```

### GET /traces/{trace_id}
Returns complete trace JSON including all steps and artifacts. Used for detailed debugging.

## 4. Core Design Questions

### 4.1 Data Model Rationale

**Why hierarchical?** Pipelines are hierarchical—a filtering step contains sub-decisions. A flat span structure (like OpenTelemetry) would require manual reconstruction of this hierarchy. The Trace→Step→Artifact nesting mirrors how developers think about their code.

**Why typed artifacts?** Typed artifacts enable queries like "show all filtering steps with >90% reduction" across different pipelines. Pure key-value metadata can't support this without conventions. Built-in types (`reduction_summary`, `elimination_summary`) provide structure while `custom` allows full flexibility. This model is intentionally general-purpose: the same structure works for fraud detection (rule triggers), medical diagnosis (differential scoring), or customer support routing (intent scores) without modification.

**Alternatives considered:** Flat spans (harder to visualize), pure key-value metadata (can't query patterns), domain-specific types (less general-purpose). The hierarchical typed approach balances queryability with extensibility.

### 4.2 Debugging Walkthrough

**Scenario:** Phone case matched to laptop stand.

1. Engineer inspects output → calls `trace.set_status("bad_output")` and `trace.add_tags(["category_mismatch"])`
2. Queries bad traces: `GET /traces?status=bad_output`
3. Gets trace_id, fetches full trace: `GET /traces/{trace_id}`
4. Reviews steps:
   - `keyword_generation`: `selection_reasoning` shows aggressive keywords generated ("stand", "case", "support")
   - `candidate_retrieval`: `intermediate_items` shows 5000 candidates found (sample of 5 shown)
   - `filtering`: `reduction_summary` shows 96% reduction (5000 → 180), `elimination_summary` shows most rejected on price/rating
   - `ranking`: `score_distribution` shows phone case scored 1.08 (highest), `selection_reasoning` shows "strong keyword overlap on 'stand' and 'case'"
5. **Root cause:** Aggressive keyword generation created generic terms, category check was bypassed, ranking confused "stand" (laptop stand) with "case" (phone case)
6. **Fix:** Relax keyword generation, restore category check, improve ranking to consider category match

### 4.3 Queryability

**Question:** "Show all runs where filtering eliminated >90% of candidates" across pipelines.

**Approach:**
- **Standardized fields:** `input_count`, `output_count`, `step_type` (optional but encouraged)
- **Standardized artifact type:** `reduction_summary` with `reduction_percentage` field
- **Developer convention:** Use `step_type="filtering"` and log `reduction_summary` artifact
- **Backend pre-computation:** On ingest, backend scans for `reduction_summary` artifacts and sets `has_high_reduction` flag if any step has >90% reduction
- **Query:** `GET /traces?high_reduction=true` works across all pipelines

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
5. **Web UI:** Timeline visualization, search interface, artifact inspection
6. **Multi-language SDKs:** JavaScript, Go, Java for broader adoption

**Biggest limitations of prototype:** Synchronous sender blocks execution, SQLite doesn't scale, no distributed tracing, limited query capabilities.

## 5. Trade-offs & Alternatives

| Decision | Choice | Why | Alternative | Trade-off |
|----------|--------|-----|-------------|-----------|
| Storage | SQLite + JSON | Simple, flexible, fast to prototype | PostgreSQL, MongoDB, TimescaleDB | SQLite: Limited scale, but perfect for prototype |
| Ingest | Complete trace at end | Simple, reliable, atomic | Stream spans in real-time | Less real-time visibility, but easier to reason about |
| Artifacts | Typed with built-ins | Enables cross-pipeline queries | Pure key-value metadata | Less flexible, but more powerful queries |
| Sampling | Developer-controlled | Flexibility, explicit | Automatic adaptive sampling | More work for dev, but better control |
| Sender | Synchronous HTTP | Simple, reliable | Async queue, background thread | Blocks pipeline, but easier to debug |

## 6. Implementation Notes

**Tech stack:**
- SDK: Python with dataclasses, context managers
- Backend: FastAPI + SQLite + Pydantic
- Why: Fast to prototype, familiar, sufficient for demo

**Limitations:**
- Single-server (no distributed tracing yet)
- SQLite (not production-scale, but fine for prototype)
- No auth (would add API keys in production)
- No UI (CLI/API only—`query_demo.py` shows usage)
- Synchronous sender (blocks pipeline execution)

**What was not built:**
- Web UI (would use React + timeline visualization)
- Distributed tracing (would add trace_id propagation headers)
- Query DSL (would add JSON filter language)
- Auto-sampling (would add adaptive strategies based on volume)

