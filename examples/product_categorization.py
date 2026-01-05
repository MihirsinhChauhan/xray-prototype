"""
Product Categorization Pipeline Demo
Demonstrates both good and bad runs with full X-Ray instrumentation.
"""

import sys
import time

from sdk import XRay

from examples.helpers import (
    extract_product_attributes,
    match_category_requirements,
    score_category_confidence,
    resolve_category_ambiguity,
)

# Sample product to categorize
SAMPLE_PRODUCT = {
    "id": "B08CHARGER123",
    "title": "Wireless Phone Charger - Fast Charging Stand for iPhone",
    "description": "Fast wireless charging stand compatible with iPhone and Android devices. LED indicator.",
    "category": None,  # To be determined
}

# Category taxonomy
CATEGORIES = [
    {
        "id": "cat_001",
        "name": "Electronics > Cell Phones & Accessories > Chargers & Power Adapters",
        "keywords": ["charger", "wireless", "phone", "charging", "power"],
        "product_type": "charger",
    },
    {
        "id": "cat_002",
        "name": "Electronics > Cell Phones & Accessories > Cases",
        "keywords": ["case", "phone", "protection", "cover"],
        "product_type": "case",
    },
    {
        "id": "cat_003",
        "name": "Electronics > Computers & Accessories > Laptop Accessories",
        "keywords": ["laptop", "stand", "desk", "computer"],
        "product_type": "stand",
    },
    {
        "id": "cat_004",
        "name": "Office Products > Office Supplies",
        "keywords": ["office", "supplies", "desk", "organizer"],
        "product_type": None,
    },
    {
        "id": "cat_005",
        "name": "Electronics > Cell Phones & Accessories > Stands & Holders",
        "keywords": ["stand", "holder", "phone", "mount"],
        "product_type": "stand",
    },
]


def run_product_categorization(
    product: dict,
    run_mode: str = "good",  # "good" or "bad"
    xray_url: str = "http://localhost:8000",
) -> None:
    """
    Run product categorization pipeline.

    Args:
        product: Input product dict
        run_mode: "good" for correct run, "bad" for buggy run
        xray_url: X-Ray backend URL
    """
    # Allow running directly from examples/ by ensuring project root on path
    if str(sys.path[0]).endswith("examples"):
        sys.path.append("..")

    # Configuration for bad run (introduces bugs)
    confuse_categories = run_mode == "bad"

    # Initialize X-Ray
    xray = XRay(
        api_url=xray_url,
        project_name="product-categorization-demo",
    )

    print(f"\n{'=' * 60}")
    print(f"Running Product Categorization ({run_mode.upper()} mode)")
    print(f"Product: {product['title']}")
    print(f"{'=' * 60}\n")

    # Start trace
    with xray.trace(
        "product_categorization_v1",
        input_data={
            "product_id": product["id"],
            "title": product["title"],
            "description": product.get("description", ""),
        },
    ) as trace:
        # STEP 1: Extract Attributes
        print("Step 1: Extracting product attributes...")
        with trace.step("extract_attributes", step_type="extraction") as step:
            attributes = extract_product_attributes(product)

            step.log_artifact(
                "intermediate_items",
                {
                    "total_count": len(attributes.get("keywords", [])),
                    "sample_items": [
                        {
                            "keywords": attributes.get("keywords", []),
                            "product_type": attributes.get("product_type"),
                            "material": attributes.get("material"),
                        }
                    ],
                    "sampling_method": "all",
                    "sampled_count": 1,
                },
            )

            print(f"  → Extracted keywords: {', '.join(attributes.get('keywords', []))}")
            print(f"  → Product type: {attributes.get('product_type', 'unknown')}")

        # STEP 2: Match Categories
        print("Step 2: Matching against category requirements...")
        with trace.step("match_categories", step_type="matching") as step:
            step.set_input_count(len(CATEGORIES))

            matches = match_category_requirements(attributes, CATEGORIES)
            top_matches = matches[:5]  # Top 5

            step.set_output_count(len(top_matches))

            # Log reduction summary
            reduction_pct = (
                (len(CATEGORIES) - len(top_matches)) / len(CATEGORIES) * 100
                if CATEGORIES
                else 0
            )
            step.log_artifact(
                "reduction_summary",
                {
                    "input_count": len(CATEGORIES),
                    "output_count": len(top_matches),
                    "reduction_percentage": reduction_pct,
                },
            )

            print(f"  → Matched {len(top_matches)} categories")
            print(f"  → Top match: {top_matches[0]['category_name']}")

        # STEP 3: Score Category Confidence
        print("Step 3: Scoring category confidence...")
        with trace.step("score_categories", step_type="scoring") as step:
            step.set_input_count(len(top_matches))

            scored = score_category_confidence(top_matches)
            scores = [m["confidence"] for m in scored]

            step.log_artifact(
                "category_scores",
                {
                    "scores": [
                        {
                            "category_id": m["category_id"],
                            "category_name": m["category_name"],
                            "confidence": m["confidence"],
                        }
                        for m in scored[:5]
                    ],
                    "mean": sum(scores) / len(scores) if scores else 0,
                    "max": max(scores) if scores else 0,
                    "min": min(scores) if scores else 0,
                },
            )

            print(f"  → Scored {len(scored)} categories")
            print(f"  → Top confidence: {max(scores):.2f}")

        # STEP 4: Resolve Ambiguity
        print("Step 4: Resolving category ambiguity...")
        with trace.step("resolve_ambiguity", step_type="resolution") as step:
            resolution = resolve_category_ambiguity(scored)

            step.log_artifact(
                "selection_reasoning",
                {
                    "text": resolution["reasoning"],
                    "source": "ambiguity_resolver",
                    "confidence": resolution["confidence"],
                    "is_ambiguous": resolution.get("is_ambiguous", False),
                },
            )

            print(f"  → Reasoning: {resolution['reasoning'][:80]}...")

        # STEP 5: Select Category
        print("Step 5: Selecting best-fit category...")
        with trace.step("select_category", step_type="selection") as step:
            if confuse_categories:
                # Bug: Select wrong category (office supplies instead of charger)
                selected_category = "cat_004"  # Office Supplies
                selected_name = "Office Products > Office Supplies"
                reasoning = (
                    "Selected 'Office Products > Office Supplies' due to keyword "
                    "overlap with 'stand' and 'desk' terms. Confidence: 0.65"
                )
            else:
                selected_category = resolution["selected_category"]
                selected_name = resolution.get("category_name", "Unknown")
                reasoning = resolution["reasoning"]

            step.set_output(
                {
                    "category_id": selected_category,
                    "category_name": selected_name,
                    "confidence": resolution["confidence"],
                }
            )

            step.log_artifact(
                "selection_reasoning",
                {
                    "text": reasoning,
                    "source": "category_selector",
                    "confidence": resolution["confidence"],
                    "final_decision": True,
                },
            )

            print(f"  → Selected: {selected_name}")
            print(f"  → Confidence: {resolution['confidence']:.2f}")

            # Set trace output
            trace.set_output(
                {
                    "product_id": product["id"],
                    "category_id": selected_category,
                    "category_name": selected_name,
                    "confidence": resolution["confidence"],
                }
            )

            # Check if it's a bad match
            is_bad_match = (
                "office supplies" in selected_name.lower()
                and "charger" in product["title"].lower()
            )

            if is_bad_match:
                trace.set_status("bad_output")
                trace.add_tags(["category_mismatch", "needs_review", "debug"])
                print(
                    "\n  BAD MATCH DETECTED! "
                    "Wireless charger categorized as office supplies.",
                )
            else:
                trace.set_status("success")
                trace.add_tags(["categorized", "good_match"])
                print("\n  Good categorization!")

    print(f"\n{'=' * 60}")
    print("Trace complete.")
    print(f"{'=' * 60}\n")


if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("DEMO: Product Categorization with X-Ray")
    print("=" * 60)

    # Good run
    run_product_categorization(SAMPLE_PRODUCT, run_mode="good")

    # Wait a moment
    time.sleep(1)

    # Bad run (demonstrates debugging value)
    run_product_categorization(SAMPLE_PRODUCT, run_mode="bad")

    print("\nDemo complete!")
    print("Now run: python examples/query_demo.py")

