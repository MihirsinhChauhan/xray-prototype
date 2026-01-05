"""
Streamlit UI for X-Ray Trace Browser
Interactive interface for querying and viewing traces.
"""

import os
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

import requests
import streamlit as st

# Configuration
XRAY_API_URL = os.getenv("XRAY_API_URL", "http://localhost:8000")

# Page config
st.set_page_config(
    page_title="X-Ray Trace Browser",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize session state
if "selected_trace_id" not in st.session_state:
    st.session_state.selected_trace_id = None
if "trace_cache" not in st.session_state:
    st.session_state.trace_cache = {}


def fetch_stats() -> Optional[Dict[str, Any]]:
    """Fetch statistics from backend."""
    try:
        response = requests.get(f"{XRAY_API_URL}/stats", timeout=5)
        response.raise_for_status()
        return response.json()
    except Exception:
        return None


def fetch_traces(
    pipeline: Optional[str] = None,
    project: Optional[str] = None,
    status: Optional[str] = None,
    tag: Optional[str] = None,
    high_reduction: bool = False,
    has_artifact_type: Optional[str] = None,
    started_after: Optional[str] = None,
    started_before: Optional[str] = None,
    min_duration: Optional[float] = None,
    max_duration: Optional[float] = None,
    limit: int = 50,
    offset: int = 0,
) -> Optional[Dict[str, Any]]:
    """Fetch traces from backend with filters."""
    try:
        params = {
            "limit": limit,
            "offset": offset,
        }
        if pipeline:
            params["pipeline"] = pipeline
        if project:
            params["project"] = project
        if status:
            params["status"] = status
        if tag:
            params["tag"] = tag
        if high_reduction:
            params["high_reduction"] = "true"
        if has_artifact_type:
            params["has_artifact_type"] = has_artifact_type
        if started_after:
            params["started_after"] = started_after
        if started_before:
            params["started_before"] = started_before
        if min_duration is not None:
            params["min_duration"] = min_duration
        if max_duration is not None:
            params["max_duration"] = max_duration

        response = requests.get(f"{XRAY_API_URL}/traces", params=params, timeout=10)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        st.error(f"Error fetching traces: {e}")
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json()
                st.error(f"Error details: {error_detail}")
            except Exception:
                st.error(f"Response: {e.response.text}")
        return None
    except Exception as e:
        st.error(f"Unexpected error: {e}")
        return None


def fetch_trace_detail(trace_id: str) -> Optional[Dict[str, Any]]:
    """Fetch full trace detail."""
    if trace_id in st.session_state.trace_cache:
        return st.session_state.trace_cache[trace_id]

    try:
        response = requests.get(f"{XRAY_API_URL}/traces/{trace_id}", timeout=5)
        response.raise_for_status()
        trace = response.json()
        st.session_state.trace_cache[trace_id] = trace
        return trace
    except requests.exceptions.RequestException as e:
        st.error(f"Error fetching trace: {e}")
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json()
                st.error(f"Error details: {error_detail}")
            except Exception:
                st.error(f"Response: {e.response.text}")
        return None
    except Exception as e:
        st.error(f"Unexpected error: {e}")
        return None


def get_status_color(status: str) -> str:
    """Get color for status badge."""
    colors = {
        "success": "🟢",
        "failure": "🔴",
        "bad_output": "🟡",
    }
    return colors.get(status, "⚪")


def format_duration(seconds: Optional[float]) -> str:
    """Format duration in seconds to human-readable string."""
    if seconds is None:
        return "N/A"
    if seconds < 1:
        return f"{seconds*1000:.0f}ms"
    if seconds < 60:
        return f"{seconds:.2f}s"
    minutes = int(seconds // 60)
    secs = seconds % 60
    return f"{minutes}m {secs:.1f}s"


def render_artifact(artifact: Dict[str, Any]) -> None:
    """Render an artifact based on its type."""
    artifact_type = artifact.get("type", "unknown")
    data = artifact.get("data", {})

    st.markdown(f"**Type:** `{artifact_type}`")

    if artifact_type == "reduction_summary":
        input_count = data.get("input_count", 0)
        output_count = data.get("output_count", 0)
        reduction_pct = data.get("reduction_percentage", 0)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Input", f"{input_count:,}")
        with col2:
            st.metric("Output", f"{output_count:,}")
        with col3:
            st.metric("Reduction", f"{reduction_pct:.1f}%")

        # Visual bar
        if input_count > 0:
            reduction_ratio = 1 - (output_count / input_count)
            st.progress(reduction_ratio)

    elif artifact_type == "elimination_summary":
        reasons = data.get("reasons", {})
        if reasons:
            st.markdown("**Rejection Reasons:**")
            for reason, count in reasons.items():
                st.write(f"- {reason}: {count:,}")

    elif artifact_type == "selection_reasoning":
        text = data.get("text", "")
        source = data.get("source", "unknown")
        confidence = data.get("confidence")
        st.markdown(f"**Source:** {source}")
        if confidence is not None:
            st.metric("Confidence", f"{confidence:.2f}")
        st.markdown(f"**Reasoning:** {text}")

    elif artifact_type == "score_distribution":
        scores = data.get("scores", [])
        mean = data.get("mean", 0)
        max_score = data.get("max", 0)
        min_score = data.get("min", 0)

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Mean", f"{mean:.2f}")
        with col2:
            st.metric("Max", f"{max_score:.2f}")
        with col3:
            st.metric("Min", f"{min_score:.2f}")

        if scores:
            st.bar_chart({"Score": scores[:20]})  # Show top 20

    elif artifact_type == "content_analysis":
        strengths = data.get("strengths", [])
        weaknesses = data.get("weaknesses", [])
        score = data.get("overall_score", 0)

        st.metric("Overall Score", f"{score:.2f}")

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Strengths:**")
            for s in strengths:
                st.write(f"✓ {s}")
        with col2:
            st.markdown("**Weaknesses:**")
            for w in weaknesses:
                st.write(f"✗ {w}")

    elif artifact_type == "pattern_summary":
        patterns = data.get("patterns", {})
        st.json(patterns)

    elif artifact_type == "category_scores":
        scores = data.get("scores", [])
        if scores:
            st.markdown("**Category Scores:**")
            for score_item in scores[:10]:
                cat_name = score_item.get("category_name", "Unknown")
                confidence = score_item.get("confidence", 0)
                st.write(f"- {cat_name}: {confidence:.2f}")

    elif artifact_type == "intermediate_items":
        total = data.get("total_count", 0)
        sample = data.get("sample_items", [])
        st.metric("Total Items", f"{total:,}")
        if sample:
            st.markdown(f"**Sample ({len(sample)} items):**")
            st.json(sample)

    else:
        # Generic artifact display
        st.json(data)


def render_trace_detail(trace: Dict[str, Any]) -> None:
    """Render detailed trace view."""
    st.header("Trace Details")

    # Metadata
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Status", get_status_color(trace.get("status", "unknown")))
    with col2:
        st.metric("Pipeline", trace.get("pipeline_name", "N/A"))
    with col3:
        st.metric("Steps", len(trace.get("steps", [])))
    with col4:
        tags = trace.get("tags", [])
        st.write("**Tags:**", ", ".join(tags) if tags else "None")

    # Input/Output
    with st.expander("Input/Output", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Input:**")
            st.json(trace.get("input", {}))
        with col2:
            st.markdown("**Output:**")
            st.json(trace.get("output", {}))

    # Steps
    st.header("Steps")
    steps = trace.get("steps", [])
    for i, step in enumerate(steps, 1):
        with st.expander(
            f"Step {i}: {step.get('name', 'Unknown')} ({step.get('step_type', 'N/A')})",
            expanded=(i == 1),
        ):
            # Step metadata
            col1, col2, col3 = st.columns(3)
            with col1:
                if step.get("input_count") is not None:
                    st.metric("Input Count", f"{step['input_count']:,}")
            with col2:
                if step.get("output_count") is not None:
                    st.metric("Output Count", f"{step['output_count']:,}")
            with col3:
                if step.get("input_count") and step.get("output_count"):
                    reduction = (
                        (step["input_count"] - step["output_count"])
                        / step["input_count"]
                        * 100
                    )
                    st.metric("Reduction", f"{reduction:.1f}%")

            # Duration
            started = step.get("started_at")
            ended = step.get("ended_at")
            if started and ended:
                try:
                    start_dt = datetime.fromisoformat(started.replace("Z", "+00:00"))
                    end_dt = datetime.fromisoformat(ended.replace("Z", "+00:00"))
                    duration = (end_dt - start_dt).total_seconds()
                    st.write(f"**Duration:** {format_duration(duration)}")
                except Exception:
                    pass

            # Artifacts
            artifacts = step.get("artifacts", [])
            if artifacts:
                st.markdown("**Artifacts:**")
                for artifact in artifacts:
                    with st.container():
                        render_artifact(artifact)
                        st.divider()


# Main UI
st.title("🔍 X-Ray Trace Browser")

# Check backend connection
stats = fetch_stats()
if stats is None:
    st.error(
        f"⚠️ Cannot connect to X-Ray backend at {XRAY_API_URL}. "
        "Make sure the backend is running."
    )
    st.stop()

# Sidebar filters
with st.sidebar:
    st.header("Filters")

    # Project filter
    projects = stats.get("by_project", {})
    project_options = list(projects.keys()) if projects else []
    selected_projects = st.multiselect(
        "Projects",
        options=project_options,
        default=[],
        help="Filter by project name",
    )

    # Pipeline filter
    pipelines = stats.get("top_pipelines", {})
    pipeline_options = list(pipelines.keys()) if pipelines else []
    selected_pipelines = st.multiselect(
        "Pipelines",
        options=pipeline_options,
        default=[],
        help="Filter by pipeline name",
    )

    # Status filter
    statuses = stats.get("by_status", {})
    status_options = list(statuses.keys()) if statuses else []
    selected_statuses = st.multiselect(
        "Status",
        options=status_options,
        default=[],
        help="Filter by trace status",
    )

    # Tag filter
    tag_input = st.text_input("Tag", help="Filter by tag (exact match)")

    # Artifact type filter
    artifact_types = [
        "reduction_summary",
        "elimination_summary",
        "selection_reasoning",
        "score_distribution",
        "content_analysis",
        "pattern_summary",
        "category_scores",
        "intermediate_items",
    ]
    selected_artifact_types = st.multiselect(
        "Artifact Types",
        options=artifact_types,
        default=[],
        help="Filter traces containing these artifact types (cross-pipeline)",
    )

    # High reduction toggle
    high_reduction = st.checkbox(
        "High Reduction (>90%)", help="Filter traces with >90% reduction"
    )

    # Time range
    st.subheader("Time Range")
    use_time_filter = st.checkbox("Filter by time")
    if use_time_filter:
        col1, col2 = st.columns(2)
        with col1:
            start_date = st.date_input("Start Date", value=datetime.now() - timedelta(days=7))
        with col2:
            end_date = st.date_input("End Date", value=datetime.now())
    else:
        start_date = None
        end_date = None

    # Duration range
    st.subheader("Duration")
    use_duration_filter = st.checkbox("Filter by duration")
    if use_duration_filter:
        col1, col2 = st.columns(2)
        with col1:
            min_duration = st.number_input("Min (seconds)", min_value=0.0, value=0.0, step=0.1)
        with col2:
            max_duration = st.number_input(
                "Max (seconds)", min_value=0.0, value=3600.0, step=0.1
            )
    else:
        min_duration = None
        max_duration = None

    # Limit
    limit = st.slider("Results per page", 10, 100, 50)

# Build query parameters
query_project = selected_projects[0] if len(selected_projects) == 1 else None
query_pipeline = selected_pipelines[0] if len(selected_pipelines) == 1 else None
query_status = selected_statuses[0] if len(selected_statuses) == 1 else None
query_artifact_type = (
    selected_artifact_types[0] if len(selected_artifact_types) == 1 else None
)

started_after = None
started_before = None
if use_time_filter and start_date and end_date:
    started_after = datetime.combine(start_date, datetime.min.time()).isoformat()
    started_before = datetime.combine(end_date, datetime.max.time()).isoformat()

# Main content
# Stats dashboard
st.header("Statistics")
col1, col2, col3, col4 = st.columns(4)
with col1:
    st.metric("Total Traces", stats.get("total_traces", 0))
with col2:
    st.metric("High Reduction", stats.get("high_reduction_count", 0))
with col3:
    success_count = stats.get("by_status", {}).get("success", 0)
    st.metric("Success", success_count)
with col4:
    bad_output_count = stats.get("by_status", {}).get("bad_output", 0)
    st.metric("Bad Output", bad_output_count)

# Fetch traces
with st.spinner("Loading traces..."):
    traces_data = fetch_traces(
        pipeline=query_pipeline,
        project=query_project,
        status=query_status,
        tag=tag_input if tag_input else None,
        high_reduction=high_reduction,
        has_artifact_type=query_artifact_type,
        started_after=started_after,
        started_before=started_before,
        min_duration=min_duration if use_duration_filter else None,
        max_duration=max_duration if use_duration_filter else None,
        limit=limit,
    )

if traces_data is None:
    st.error("Failed to fetch traces.")
    st.stop()

traces = traces_data.get("traces", [])
total = traces_data.get("total", 0)

st.header(f"Traces ({total} total)")

# Trace list table
if traces:
    # Create table data
    table_data = []
    for trace in traces:
        started_at = trace.get("started_at")
        if isinstance(started_at, str):
            try:
                started_at = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
            except Exception:
                pass

        table_data.append({
            "Status": get_status_color(trace.get("status", "unknown")),
            "Trace ID": trace.get("trace_id", "N/A")[:20] + "...",
            "Project": trace.get("project_name", "N/A"),
            "Pipeline": trace.get("pipeline_name", "N/A"),
            "Steps": trace.get("step_count", 0),
            "Tags": ", ".join(trace.get("tags", []))[:30],
            "Started": started_at.strftime("%Y-%m-%d %H:%M") if isinstance(started_at, datetime) else "N/A",
            "Duration": format_duration(trace.get("duration")),
        })

    # Display table
    selected_indices = st.dataframe(
        table_data,
        use_container_width=True,
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
    )

    # Show selected trace detail
    if selected_indices.selection.rows:
        selected_idx = selected_indices.selection.rows[0]
        selected_trace = traces[selected_idx]
        trace_id = selected_trace.get("trace_id")

        st.divider()
        trace_detail = fetch_trace_detail(trace_id)
        if trace_detail:
            render_trace_detail(trace_detail)
        else:
            st.error(f"Failed to load trace {trace_id}")

else:
    st.info("No traces found matching the current filters.")

