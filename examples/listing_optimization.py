"""
Listing Quality Optimization Pipeline Demo
Demonstrates both good and bad runs with full X-Ray instrumentation.
"""

import sys
import time

from sdk import XRay

from examples.helpers import (
    analyze_listing_quality,
    extract_competitor_patterns,
    generate_content_variations,
    score_content_variations,
)

# Sample listing data
SAMPLE_LISTING = {
    "id": "B08XYZ123",
    "title": "Premium Aluminum Laptop Stand",
    "bullets": [
        "Adjustable height",
        "Sturdy construction",
    ],
    "description": "A laptop stand for your desk.",
    "brand": "TechPro",
    "type": "Laptop Stand",
    "category": "Electronics > Computers & Accessories > Laptop Accessories",
}

# Sample competitors (laptop stands)
COMPETITOR_LISTINGS = [
    {
        "id": "B09COMP001",
        "title": "Ergonomic Adjustable Laptop Stand - Aluminum Desk Riser",
        "bullets": [
            "6 height adjustment levels",
            "Aerospace-grade aluminum",
            "Improved ventilation",
            "Fits all laptop sizes",
            "Space-saving design",
            "Cable management system",
        ],
        "rating": 4.7,
        "reviews": 5000,
    },
    {
        "id": "B09COMP002",
        "title": "Premium Laptop Stand with Cooling Fan - Metal Computer Riser",
        "bullets": [
            "Built-in cooling fan",
            "Adjustable angle",
            "Sturdy metal construction",
            "Ergonomic design",
            "Portable and lightweight",
        ],
        "rating": 4.6,
        "reviews": 3200,
    },
]

# Wrong competitors (phone cases - for bad run)
WRONG_COMPETITORS = [
    {
        "id": "B09PHONE001",
        "title": "Premium Phone Case - Protective Silicone Cover",
        "bullets": [
            "Shock-absorbing protection",
            "Perfect fit",
            "Sleek design",
        ],
        "rating": 4.8,
        "reviews": 10000,
    },
]


def run_listing_optimization(
    listing: dict,
    run_mode: str = "good",  # "good" or "bad"
    xray_url: str = "http://localhost:8000",
) -> None:
    """
    Run listing optimization pipeline.

    Args:
        listing: Input listing dict
        run_mode: "good" for correct run, "bad" for buggy run
        xray_url: X-Ray backend URL
    """
    # Allow running directly from examples/ by ensuring project root on path
    if str(sys.path[0]).endswith("examples"):
        sys.path.append("..")

    # Configuration for bad run (introduces bugs)
    use_wrong_competitors = run_mode == "bad"
    generate_wrong_content = run_mode == "bad"

    # Initialize X-Ray
    xray = XRay(
        api_url=xray_url,
        project_name="listing-optimization-demo",
    )

    print(f"\n{'=' * 60}")
    print(f"Running Listing Optimization ({run_mode.upper()} mode)")
    print(f"Listing: {listing['title']}")
    print(f"{'=' * 60}\n")

    # Start trace
    with xray.trace(
        "listing_optimization_v1",
        input_data={
            "listing_id": listing["id"],
            "title": listing["title"],
            "category": listing["category"],
        },
    ) as trace:
        # STEP 1: Analyze Current Listing
        print("Step 1: Analyzing current listing quality...")
        with trace.step("analyze_listing", step_type="analysis") as step:
            analysis = analyze_listing_quality(listing)

            step.set_output({"quality_score": analysis["overall_score"]})
            step.log_artifact(
                "content_analysis",
                {
                    "strengths": analysis["strengths"],
                    "weaknesses": analysis["weaknesses"],
                    "overall_score": analysis["overall_score"],
                    "analysis_method": "llm_review",
                },
            )

            print(f"  → Quality score: {analysis['overall_score']:.2f}")
            print(f"  → Strengths: {', '.join(analysis['strengths'])}")
            print(f"  → Weaknesses: {', '.join(analysis['weaknesses'])}")

        # STEP 2: Extract Patterns from Competitors
        print("Step 2: Extracting patterns from top competitors...")
        with trace.step("extract_patterns", step_type="extraction") as step:
            competitors = (
                WRONG_COMPETITORS if use_wrong_competitors else COMPETITOR_LISTINGS
            )
            patterns = extract_competitor_patterns(
                competitors, wrong_category=use_wrong_competitors
            )

            step.set_output_count(len(competitors))
            step.log_artifact(
                "pattern_summary",
                {
                    "patterns": patterns["patterns"],
                    "competitors_analyzed": patterns["competitors_analyzed"],
                    "extraction_method": patterns["extraction_method"],
                },
            )

            print(f"  → Analyzed {patterns['competitors_analyzed']} competitors")
            print(
                f"  → Common keywords: {', '.join(patterns['patterns']['common_keywords'])}"
            )

        # STEP 3: Generate Content Variations
        print("Step 3: Generating content variations...")
        with trace.step("generate_variations", step_type="generation") as step:
            variations = generate_content_variations(
                listing, patterns["patterns"], wrong_patterns=generate_wrong_content
            )

            step.set_output_count(len(variations))
            step.log_artifact(
                "intermediate_items",
                {
                    "total_count": len(variations),
                    "sample_items": variations[:2],  # Store sample
                    "sampling_method": "first_n",
                    "sampled_count": min(2, len(variations)),
                },
            )

            print(f"  → Generated {len(variations)} variations")

        # STEP 4: Score Variations
        print("Step 4: Scoring content variations...")
        with trace.step("score_variations", step_type="scoring") as step:
            step.set_input_count(len(variations))

            scored = score_content_variations(variations, listing)
            scores = [score for _, score in scored]

            step.log_artifact(
                "score_distribution",
                {
                    "scores": scores,
                    "mean": sum(scores) / len(scores) if scores else 0,
                    "max": max(scores) if scores else 0,
                    "min": min(scores) if scores else 0,
                },
            )

            print(f"  → Scored {len(scored)} variations")
            print(f"  → Top score: {max(scores):.2f}")

        # STEP 5: Select Best Version
        print("Step 5: Selecting best optimized version...")
        with trace.step("select_best", step_type="selection") as step:
            if scored:
                best_variation, best_score = scored[0]

                reasoning = (
                    f"Selected variation with score {best_score:.2f}. "
                    f"Title: '{best_variation['title'][:50]}...' "
                    f"Has {len(best_variation.get('bullets', []))} bullet points."
                )

                step.set_output(
                    {
                        "optimized_title": best_variation["title"],
                        "optimized_bullets": best_variation["bullets"],
                        "score": best_score,
                    }
                )

                step.log_artifact(
                    "selection_reasoning",
                    {
                        "text": reasoning,
                        "source": "scoring_algorithm",
                        "confidence": best_score,
                        "alternatives_count": len(scored) - 1,
                    },
                )

                print(f"  → Selected: {best_variation['title'][:60]}...")
                print(f"  → Score: {best_score:.2f}")

                # Set trace output
                trace.set_output(
                    {
                        "optimized_listing_id": listing["id"],
                        "optimized_title": best_variation["title"],
                        "optimization_score": best_score,
                    }
                )

                # Check if it's a bad match (wrong category content)
                is_bad_match = (
                    "phone" in best_variation["title"].lower()
                    and "laptop" in listing.get("type", "").lower()
                )

                if is_bad_match:
                    trace.set_status("bad_output")
                    trace.add_tags(["content_mismatch", "needs_review", "debug"])
                    print(
                        "\n  BAD MATCH DETECTED! "
                        "Phone case content generated for laptop stand listing.",
                    )
                else:
                    trace.set_status("success")
                    trace.add_tags(["optimized", "good_content"])
                    print("\n  Good optimization!")

            else:
                trace.set_status("failure")
                trace.set_output({"error": "No variations generated"})
                print("  No variations generated!")

    print(f"\n{'=' * 60}")
    print("Trace complete.")
    print(f"{'=' * 60}\n")


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("DEMO: Listing Optimization with X-Ray")
    print("=" * 60)

    # Good run
    run_listing_optimization(SAMPLE_LISTING, run_mode="good")

    # Wait a moment
    time.sleep(1)

    # Bad run (demonstrates debugging value)
    run_listing_optimization(SAMPLE_LISTING, run_mode="bad")

    print("\nDemo complete!")
    print("Now run: python examples/query_demo.py")

