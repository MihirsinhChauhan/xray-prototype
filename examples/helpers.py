"""Mock functions simulating LLM calls and search."""

from typing import Any, Dict, List, Tuple


def generate_keywords(product_title: str, aggressive: bool = False) -> List[str]:
    """
    Mock LLM keyword generation.
    If aggressive=True, generates overly generic keywords (causes bad matching).
    """
    # Simple tokenization
    _ = product_title.lower().split()

    if aggressive:
        # Bug: overly generic keywords
        keywords = ["premium", "aluminum", "stand", "case"]
    else:
        # Good: specific keywords
        keywords = [
            "laptop stand",
            "aluminum stand",
            "ergonomic desk",
            "computer riser",
        ]

    return keywords


def search_catalog(keywords: List[str], catalog: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Mock search - returns products matching keywords.
    """
    results: List[Dict[str, Any]] = []
    for product in catalog:
        title_lower = product["title"].lower()
        if any(kw in title_lower for kw in keywords):
            results.append(product)

    return results


def apply_filters(
    candidates: List[Dict[str, Any]],
    min_price: float = 15,
    max_price: float = 50,
    min_rating: float = 4.0,
    min_reviews: int = 100,
    aggressive: bool = False,
) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """
    Apply filters to candidates.
    If aggressive=True, uses stricter thresholds (eliminates good candidates).
    Returns (filtered_list, rejection_stats).
    """
    if aggressive:
        # Bug: overly strict filtering
        min_rating = 4.5
        min_reviews = 2000

    rejection_stats: Dict[str, int] = {
        "price_out_of_range": 0,
        "rating_too_low": 0,
        "insufficient_reviews": 0,
        "category_mismatch": 0,
    }

    filtered: List[Dict[str, Any]] = []
    for product in candidates:
        if product["price"] < min_price or product["price"] > max_price:
            rejection_stats["price_out_of_range"] += 1
            continue

        if product["rating"] < min_rating:
            rejection_stats["rating_too_low"] += 1
            continue

        if product["reviews"] < min_reviews:
            rejection_stats["insufficient_reviews"] += 1
            continue

        # Simple category check (should be more sophisticated)
        # In aggressive mode, we intentionally skip this check so that
        # bad-category items (like a phone case) can slip through and
        # be surfaced as bad_output later.
        if not aggressive and "Laptop" not in product.get("category", ""):
            rejection_stats["category_mismatch"] += 1
            continue

        filtered.append(product)

    return filtered, rejection_stats


def rank_candidates(
    candidates: List[Dict[str, Any]],
    confuse_keywords: bool = False,
) -> List[Tuple[Dict[str, Any], float]]:
    """
    Mock ranking function.
    If confuse_keywords=True, gives high scores to keyword overlap (bug).
    """
    ranked: List[Tuple[Dict[str, Any], float]] = []

    for product in candidates:
        if confuse_keywords:
            # Bug: "stand" + "case" in phone case gets high score
            score = float(product.get("relevance_score", 0.5))
            if (
                "case" in product["title"].lower()
                and "stand" in product["title"].lower()
            ):
                score += 0.3  # Artificial boost
        else:
            # Good: proper scoring
            score = float(product.get("relevance_score", 0.5))

        ranked.append((product, score))

    # Sort by score descending
    ranked.sort(key=lambda x: x[1], reverse=True)
    return ranked


def llm_explain_selection(product: Dict[str, Any], score: float) -> str:
    """Mock LLM reasoning."""
    return (
        f"Selected '{product['title']}' with confidence {score:.2f}. "
        "Strong keyword overlap and high ratings."
    )


