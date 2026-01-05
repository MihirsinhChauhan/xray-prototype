"""
Competitor Selection Pipeline Demo
Demonstrates both good and bad runs with full X-Ray instrumentation.
"""

import sys
import time

from sdk import XRay

from examples.helpers import (
    apply_filters,
    generate_keywords,
    llm_explain_selection,
    rank_candidates,
    search_catalog,
)
from examples.test_data import CANDIDATES, LAPTOP_STAND


def run_competitor_selection(
    product: dict,
    run_mode: str = "good",  # "good" or "bad"
    xray_url: str = "http://localhost:8000",
) -> None:
    """
    Run competitor selection pipeline.

    Args:
        product: Input product dict
        run_mode: "good" for correct run, "bad" for buggy run
        xray_url: X-Ray backend URL
    """
    # Allow running directly from examples/ by ensuring project root on path
    if str(sys.path[0]).endswith("examples"):
        sys.path.append("..")

    # Configuration for bad run (introduces bugs)
    aggressive_keywords = run_mode == "bad"
    aggressive_filters = run_mode == "bad"
    confuse_ranking = run_mode == "bad"

    # Initialize X-Ray
    xray = XRay(
        api_url=xray_url,
        project_name="competitor-selection-demo",
    )

    print(f"\n{'=' * 60}")
    print(f"Running Competitor Selection ({run_mode.upper()} mode)")
    print(f"Product: {product['title']}")
    print(f"{'=' * 60}\n")

    # Start trace
    with xray.trace(
        "competitor_selection_v2",
        input_data={
            "product_id": product["id"],
            "product_title": product["title"],
            "category": product["category"],
        },
    ) as trace:
        # STEP 1: Keyword Generation
        print("Step 1: Generating keywords...")
        with trace.step("keyword_generation", step_type="generation") as step:
            keywords = generate_keywords(
                product["title"],
                aggressive=aggressive_keywords,
            )

            step.set_output({"keywords": keywords})
            step.log_artifact(
                "selection_reasoning",
                {
                    "text": (
                        f"Generated {len(keywords)} keywords from product title "
                        "using LLM"
                    ),
                    "source": "llm",
                    "model": "gpt-4o-mini",
                    "keywords": keywords,
                },
            )

            print(f"  → Keywords: {keywords}")

        # STEP 2: Candidate Retrieval
        print("Step 2: Retrieving candidates...")
        with trace.step("candidate_retrieval", step_type="retrieval") as step:
            candidates = search_catalog(keywords, CANDIDATES)

            step.set_output_count(len(candidates))
            step.log_artifact(
                "intermediate_items",
                {
                    "total_count": len(candidates),
                    "sample_items": candidates[:5],  # Only store sample
                    "sampling_method": "first_n",
                    "sampled_count": min(5, len(candidates)),
                },
            )

            print(f"  → Found {len(candidates)} candidates")

        # STEP 3: Filtering
        print("Step 3: Applying filters...")
        with trace.step("filtering", step_type="filtering") as step:
            step.set_input_count(len(candidates))

            filtered, rejection_stats = apply_filters(
                candidates,
                aggressive=aggressive_filters,
            )

            step.set_output_count(len(filtered))

            # Log reduction summary
            reduction_pct = (
                (len(candidates) - len(filtered)) / len(candidates) * 100
                if candidates
                else 0
            )
            step.log_artifact(
                "reduction_summary",
                {
                    "input_count": len(candidates),
                    "output_count": len(filtered),
                    "reduction_percentage": reduction_pct,
                },
            )

            # Log elimination reasons
            step.log_artifact(
                "elimination_summary",
                {
                    "reasons": rejection_stats,
                    "sample_eliminated": [
                        c["title"] for c in candidates[:3] if c not in filtered
                    ],
                },
            )

            # Add metadata about filter settings
            step.add_metadata("aggressive_mode", aggressive_filters)

            print(
                f"  → Filtered to {len(filtered)} candidates "
                f"({reduction_pct:.1f}% reduction)",
            )
            print(f"  → Rejections: {rejection_stats}")

        # STEP 4: Ranking
        print("Step 4: Ranking candidates...")
        with trace.step("ranking", step_type="ranking") as step:
            step.set_input_count(len(filtered))

            ranked = rank_candidates(filtered, confuse_keywords=confuse_ranking)
            scores = [score for _, score in ranked]

            step.log_artifact(
                "score_distribution",
                {
                    "scores": scores[:10],  # Top 10 scores
                    "mean": sum(scores) / len(scores) if scores else 0,
                    "max": max(scores) if scores else 0,
                    "min": min(scores) if scores else 0,
                },
            )

            step.add_metadata("confuse_keywords_bug", confuse_ranking)

            print(f"  → Scored {len(ranked)} candidates")

        # STEP 5: Final Selection
        print("Step 5: Selecting best competitor...")
        with trace.step("final_selection", step_type="selection") as step:
            if ranked:
                best_product, best_score = ranked[0]

                reasoning = llm_explain_selection(best_product, best_score)

                step.set_output(
                    {
                        "competitor_id": best_product["id"],
                        "competitor_title": best_product["title"],
                        "score": best_score,
                    },
                )

                step.log_artifact(
                    "selection_reasoning",
                    {
                        "text": reasoning,
                        "source": "llm",
                        "confidence": best_score,
                        "alternatives_count": len(ranked) - 1,
                    },
                )

                print(f"  → Selected: {best_product['title']}")
                print(f"  → Score: {best_score:.2f}")

                # Set trace output
                trace.set_output(
                    {
                        "competitor_id": best_product["id"],
                        "competitor_title": best_product["title"],
                        "competitor_category": best_product.get("category"),
                        "confidence": best_score,
                    },
                )

                # Check if it's a bad match
                is_bad_match = (
                    "Phone" in best_product.get("category", "")
                    and "Laptop" in product.get("category", "")
                )

                if is_bad_match:
                    trace.set_status("bad_output")
                    trace.add_tags(["category_mismatch", "needs_review", "debug"])
                    print(
                        "\n  BAD MATCH DETECTED! "
                        "Phone case selected for laptop stand.",
                    )
                else:
                    trace.set_status("success")
                    trace.add_tags(["good_match"])
                    print("\n  Good match!")

            else:
                trace.set_status("failure")
                trace.set_output({"error": "No candidates after filtering"})
                print("  No candidates found!")

    print(f"\n{'=' * 60}")
    print("Trace complete.")
    print(f"{'=' * 60}\n")


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("DEMO: Competitor Selection with X-Ray")
    print("=" * 60)

    # Good run
    run_competitor_selection(LAPTOP_STAND, run_mode="good")

    # Wait a moment
    time.sleep(1)

    # Bad run (demonstrates debugging value)
    run_competitor_selection(LAPTOP_STAND, run_mode="bad")

    print("\nDemo complete!")
    print("Now run: python examples/query_demo.py")


