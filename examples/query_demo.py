"""
Query demo - shows how to debug bad runs using X-Ray API.
"""

import json
from typing import Dict

import requests

XRAY_URL = "http://localhost:8000"


def print_section(title: str) -> None:
    print(f"\n{'=' * 60}")
    print(f"  {title}")
    print(f"{'=' * 60}\n")


def query_all_traces() -> None:
    """Query all traces."""
    print_section("All Traces")

    response = requests.get(f"{XRAY_URL}/traces", timeout=5)
    data = response.json()

    print(f"Total traces: {data.get('total')}\n")

    for trace in data.get("traces", []):
        status_icon = "✓" if trace.get("status") == "success" else "✗"
        print(
            f"{status_icon} {trace['trace_id'][:20]}... | "
            f"{trace['pipeline_name']} | {trace['status']} | "
            f"Steps: {trace.get('step_count', '?')}",
        )


def query_bad_traces() -> str | None:
    """Query traces with bad output."""
    print_section("Bad Output Traces (Debugging Targets)")

    response = requests.get(f"{XRAY_URL}/traces", params={"status": "bad_output"}, timeout=5)
    data = response.json()

    if data.get("total", 0) == 0:
        print("No bad traces found.")
        return None

    print(f"Found {data['total']} bad trace(s)\n")

    for trace in data.get("traces", []):
        print(f"✗ {trace['trace_id']}")
        print(f"  Pipeline: {trace['pipeline_name']}")
        print(f"  Tags: {', '.join(trace.get('tags', []))}")
        print(f"  High reduction: {'Yes' if trace.get('has_high_reduction') else 'No'}")
        print()

    return data["traces"][0]["trace_id"] if data.get("traces") else None


def query_high_reduction() -> None:
    """Query traces with high reduction (>90%)."""
    print_section("High Reduction Traces (Aggressive Filtering)")

    response = requests.get(
        f"{XRAY_URL}/traces",
        params={"high_reduction": "true"},
        timeout=5,
    )
    data = response.json()

    print(f"Found {data.get('total')} trace(s) with >90% reduction\n")

    for trace in data.get("traces", []):
        print(f"• {trace['trace_id'][:20]}... | {trace['pipeline_name']}")


def debug_trace(trace_id: str) -> None:
    """Deep dive into a specific trace for debugging."""
    print_section(f"Debugging Trace: {trace_id}")

    response = requests.get(f"{XRAY_URL}/traces/{trace_id}", timeout=5)
    trace: Dict = response.json()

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

    response = requests.get(f"{XRAY_URL}/stats", timeout=5)
    stats = response.json()

    print(f"Total traces: {stats.get('total_traces')}\n")

    print("By status:")
    for status, count in stats.get("by_status", {}).items():
        print(f"  {status}: {count}")

    print("\nTop pipelines:")
    for pipeline, count in stats.get("top_pipelines", {}).items():
        print(f"  {pipeline}: {count}")

    print(f"\nHigh reduction count: {stats.get('high_reduction_count')}")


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

        # 4. Deep dive into bad trace
        if bad_trace_id:
            debug_trace(bad_trace_id)

        # 5. Show stats
        show_stats()

        print("\n" + "=" * 60)
        print("Query demo complete!")
        print("=" * 60 + "\n")

    except requests.exceptions.ConnectionError:
        print("\nERROR: Cannot connect to X-Ray backend at", XRAY_URL)
        print("Make sure the backend is running: python -m backend.main")


if __name__ == "__main__":
    main()


