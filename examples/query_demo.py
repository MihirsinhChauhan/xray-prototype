"""
Query demo - shows how to debug bad runs using X-Ray API.
"""

import json
from typing import Dict, List

import requests

XRAY_URL = "http://localhost:8000"


def print_section(title: str) -> None:
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}\n")


def query_all_traces() -> None:
    """Query all traces."""
    print_section("All Traces")

    try:
        response = requests.get(f"{XRAY_URL}/traces", timeout=5)
        response.raise_for_status()
        data = response.json()

        total = data.get('total', 0)
        print(f"Total traces: {total}\n")

        traces = data.get("traces", [])
        if not traces:
            print("No traces found.")
            return

        for trace in traces:
            status_icon = "✓" if trace.get("status") == "success" else "✗"
            print(
                f"{status_icon} {trace['trace_id'][:20]}... | "
                f"{trace['pipeline_name']} | {trace['status']} | "
                f"Steps: {trace.get('step_count', '?')}",
            )
    except requests.exceptions.RequestException as e:
        print(f"Error querying traces: {e}")
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json()
                print(f"Error details: {error_detail}")
            except Exception:
                print(f"Response: {e.response.text}")


def query_bad_traces() -> str | None:
    """Query traces with bad output."""
    print_section("Bad Output Traces (Debugging Targets)")

    try:
        response = requests.get(f"{XRAY_URL}/traces", params={"status": "bad_output"}, timeout=5)
        response.raise_for_status()
        data = response.json()

        total = data.get("total", 0)
        if total == 0:
            print("No bad traces found.")
            return None

        print(f"Found {total} bad trace(s)\n")

        traces = data.get("traces", [])
        for trace in traces:
            print(f"✗ {trace['trace_id']}")
            print(f"  Pipeline: {trace['pipeline_name']}")
            print(f"  Tags: {', '.join(trace.get('tags', []))}")
            print(f"  High reduction: {'Yes' if trace.get('has_high_reduction') else 'No'}")
            print()

        return traces[0]["trace_id"] if traces else None
    except requests.exceptions.RequestException as e:
        print(f"Error querying bad traces: {e}")
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json()
                print(f"Error details: {error_detail}")
            except Exception:
                print(f"Response: {e.response.text}")
        return None


def query_high_reduction() -> None:
    """Query traces with high reduction (>90%)."""
    print_section("High Reduction Traces (Aggressive Filtering)")

    try:
        response = requests.get(
            f"{XRAY_URL}/traces",
            params={"high_reduction": "true"},
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()

        total = data.get('total', 0)
        print(f"Found {total} trace(s) with >90% reduction\n")

        traces = data.get("traces", [])
        if not traces:
            print("No high reduction traces found.")
            return

        for trace in traces:
            print(f"• {trace['trace_id'][:20]}... | {trace['pipeline_name']}")
    except requests.exceptions.RequestException as e:
        print(f"Error querying high reduction traces: {e}")
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json()
                print(f"Error details: {error_detail}")
            except Exception:
                print(f"Response: {e.response.text}")


def debug_trace(trace_id: str) -> None:
    """Deep dive into a specific trace for debugging."""
    print_section(f"Debugging Trace: {trace_id}")

    try:
        response = requests.get(f"{XRAY_URL}/traces/{trace_id}", timeout=5)
        response.raise_for_status()
        trace: Dict = response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching trace: {e}")
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json()
                print(f"Error details: {error_detail}")
            except Exception:
                print(f"Response: {e.response.text}")
        return

    print(f"Pipeline: {trace['pipeline_name']}")
    print(f"Status: {trace['status']}")
    print(f"Tags: {', '.join(trace.get('tags', []))}")
    print(f"\nInput: {json.dumps(trace.get('input', {}), indent=2)}")
    print(f"\nOutput: {json.dumps(trace.get('output', {}), indent=2)}")

    print(f"\n{'─' * 60}")
    print("STEP-BY-STEP ANALYSIS")
    print(f"{'─' * 60}\n")

    for i, step in enumerate(trace.get("steps", []), 1):
        print(f"Step {i}: {step['name']} ({step.get('step_type', 'unknown')})")

        if step.get("input_count") is not None:
            print(f"  Input count: {step['input_count']}")
        if step.get("output_count") is not None:
            print(f"  Output count: {step['output_count']}")

        # Show key artifacts
        for artifact in step.get("artifacts", []):
            print(f"\n  Artifact: {artifact['type']}")

            if artifact["type"] == "reduction_summary":
                data = artifact["data"]
                print(
                    "    Reduced: "
                    f"{data['input_count']} → {data['output_count']} "
                    f"({data['reduction_percentage']:.1f}% eliminated)",
                )

            elif artifact["type"] == "elimination_summary":
                reasons = artifact["data"]["reasons"]
                print("    Rejection reasons:")
                for reason, count in reasons.items():
                    print(f"      - {reason}: {count}")

            elif artifact["type"] == "selection_reasoning":
                text = artifact["data"]["text"]
                print(f"    Reasoning: {text[:100]}...")

            elif artifact["type"] == "score_distribution":
                scores_data = artifact["data"]
                print(
                    "    Scores: "
                    f"mean={scores_data['mean']:.2f}, "
                    f"max={scores_data['max']:.2f}",
                )

        print()

    print(f"{'─' * 60}")
    print("DIAGNOSIS")
    print(f"{'─' * 60}\n")

    # Simple diagnosis logic
    has_high_reduction = any(
        artifact["data"].get("reduction_percentage", 0) > 90
        for step in trace.get("steps", [])
        for artifact in step.get("artifacts", [])
        if artifact["type"] == "reduction_summary"
    )

    if has_high_reduction:
        print("Aggressive filtering eliminated >90% of candidates")
        print("   → Consider relaxing filter thresholds")

    if trace["status"] == "bad_output":
        print("Output marked as bad")
        print("   → Review ranking logic and selection reasoning")
        print(
            "   → Check for keyword confusion "
            "(e.g., 'stand' matching both laptop stand and phone stand)",
        )


def show_stats() -> None:
    """Show backend statistics."""
    print_section("Backend Statistics")

    try:
        response = requests.get(f"{XRAY_URL}/stats", timeout=5)
        response.raise_for_status()
        stats = response.json()

        print(f"Total traces: {stats.get('total_traces', 0)}\n")

        print("By status:")
        for status, count in stats.get("by_status", {}).items():
            print(f"  {status}: {count}")

        print("\nTop pipelines:")
        for pipeline, count in stats.get("top_pipelines", {}).items():
            print(f"  {pipeline}: {count}")

        print("\nBy project:")
        for project, count in stats.get("by_project", {}).items():
            print(f"  {project}: {count}")

        print(f"\nHigh reduction count: {stats.get('high_reduction_count', 0)}")
    except requests.exceptions.RequestException as e:
        print(f"Error fetching stats: {e}")
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json()
                print(f"Error details: {error_detail}")
            except Exception:
                print(f"Response: {e.response.text}")


def query_by_artifact_type(artifact_type: str) -> None:
    """Query traces containing specific artifact type (cross-pipeline)."""
    print_section(f"Cross-Pipeline Query: Traces with '{artifact_type}' Artifact")

    try:
        response = requests.get(
            f"{XRAY_URL}/traces",
            params={"has_artifact_type": artifact_type},
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()

        total = data.get('total', 0)
        print(f"Found {total} trace(s) with '{artifact_type}' artifact\n")

        traces = data.get("traces", [])
        if not traces:
            print("No traces found with this artifact type.")
            return

        # Group by project
        by_project: Dict[str, List] = {}
        for trace in traces:
            project = trace.get("project_name", "unknown")
            if project not in by_project:
                by_project[project] = []
            by_project[project].append(trace)

        for project, project_traces in by_project.items():
            print(f"  Project: {project} ({len(project_traces)} traces)")
            for trace in project_traces[:3]:  # Show first 3 per project
                print(
                    f"    • {trace['trace_id'][:20]}... | "
                    f"{trace['pipeline_name']} | {trace['status']}"
                )
            if len(project_traces) > 3:
                print(f"    ... and {len(project_traces) - 3} more")
            print()
    except requests.exceptions.RequestException as e:
        print(f"Error querying by artifact type: {e}")
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json()
                print(f"Error details: {error_detail}")
            except Exception:
                print(f"Response: {e.response.text}")


def query_cross_pipeline_bad_output() -> None:
    """Query bad_output traces across all projects."""
    print_section("Cross-Pipeline: All Bad Output Traces")

    try:
        response = requests.get(
            f"{XRAY_URL}/traces",
            params={"status": "bad_output"},
            timeout=5,
        )
        response.raise_for_status()
        data = response.json()

        total = data.get('total', 0)
        print(f"Found {total} bad output trace(s) across all projects\n")

        traces = data.get("traces", [])
        if not traces:
            print("No bad output traces found.")
            return

        # Group by project
        by_project: Dict[str, List] = {}
        for trace in traces:
            project = trace.get("project_name", "unknown")
            if project not in by_project:
                by_project[project] = []
            by_project[project].append(trace)

        for project, project_traces in by_project.items():
            print(f"  {project}: {len(project_traces)} bad trace(s)")
            for trace in project_traces:
                print(
                    f"    ✗ {trace['trace_id'][:20]}... | "
                    f"{trace['pipeline_name']} | Tags: {', '.join(trace.get('tags', []))}"
                )
            print()
    except requests.exceptions.RequestException as e:
        print(f"Error querying bad output traces: {e}")
        if hasattr(e, 'response') and e.response is not None:
            try:
                error_detail = e.response.json()
                print(f"Error details: {error_detail}")
            except Exception:
                print(f"Response: {e.response.text}")


def main() -> None:
    print("\n" + "=" * 60)
    print("X-RAY DEBUGGING DEMO")
    print("=" * 60)

    try:
        # 1. Show all traces
        query_all_traces()

        # 2. Find bad traces
        bad_trace_id = query_bad_traces()

        # 3. Show high reduction traces
        query_high_reduction()

        # 4. Cross-pipeline queries
        query_by_artifact_type("reduction_summary")
        query_by_artifact_type("selection_reasoning")
        query_cross_pipeline_bad_output()

        # 5. Deep dive into bad trace
        if bad_trace_id:
            debug_trace(bad_trace_id)

        # 6. Show stats
        show_stats()

        print("\n" + "=" * 60)
        print("Query demo complete!")
        print("=" * 60 + "\n")

    except requests.exceptions.ConnectionError:
        print("\nERROR: Cannot connect to X-Ray backend at", XRAY_URL)
        print("Make sure the backend is running: python -m backend.main")


if __name__ == "__main__":
    main()


