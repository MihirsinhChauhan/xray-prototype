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


# ============================================================================
# Listing Quality Optimization Helpers
# ============================================================================

def analyze_listing_quality(listing: Dict[str, Any]) -> Dict[str, Any]:
    """
    Mock listing quality analysis.
    Returns strengths and weaknesses.
    """
    strengths = []
    weaknesses = []
    
    if len(listing.get("title", "")) > 50:
        strengths.append("Detailed title")
    else:
        weaknesses.append("Title too short")
    
    if listing.get("bullets", []):
        strengths.append(f"{len(listing['bullets'])} bullet points")
    else:
        weaknesses.append("Missing bullet points")
    
    if listing.get("description"):
        strengths.append("Has description")
    else:
        weaknesses.append("Missing description")
    
    return {
        "strengths": strengths,
        "weaknesses": weaknesses,
        "overall_score": len(strengths) / (len(strengths) + len(weaknesses)) if (strengths or weaknesses) else 0.5
    }


def extract_competitor_patterns(
    competitors: List[Dict[str, Any]],
    wrong_category: bool = False
) -> Dict[str, Any]:
    """
    Mock pattern extraction from competitors.
    If wrong_category=True, extracts from wrong product category (bug).
    """
    if wrong_category:
        # Bug: extract patterns from phone cases instead of laptop stands
        patterns = {
            "common_keywords": ["phone", "case", "protection", "silicone"],
            "title_structure": "Brand + Product Type + Features",
            "bullet_themes": ["protection", "fit", "design"],
            "avg_bullet_count": 5
        }
    else:
        patterns = {
            "common_keywords": ["ergonomic", "adjustable", "aluminum", "desk"],
            "title_structure": "Material + Use Case + Benefits",
            "bullet_themes": ["height", "stability", "ventilation"],
            "avg_bullet_count": 6
        }
    
    return {
        "patterns": patterns,
        "competitors_analyzed": len(competitors),
        "extraction_method": "llm_analysis"
    }


def generate_content_variations(
    product: Dict[str, Any],
    patterns: Dict[str, Any],
    wrong_patterns: bool = False
) -> List[Dict[str, Any]]:
    """
    Mock content generation.
    If wrong_patterns=True, generates content that doesn't match product (bug).
    """
    variations = []
    
    if wrong_patterns:
        # Bug: generate phone case content for laptop stand
        variations = [
            {
                "title": f"Premium {product.get('brand', 'Generic')} Phone Case - Protective Silicone Cover",
                "bullets": [
                    "Perfect fit for all phone models",
                    "Shock-absorbing protection",
                    "Sleek design with easy access"
                ],
                "description": "Protect your device with this premium phone case."
            },
            {
                "title": f"Ultra-Thin {product.get('brand', 'Generic')} Phone Case - Minimalist Design",
                "bullets": [
                    "Ultra-thin profile",
                    "Wireless charging compatible",
                    "Precise cutouts"
                ],
                "description": "Minimalist protection without bulk."
            }
        ]
    else:
        variations = [
            {
                "title": f"Premium Aluminum {product.get('type', 'Laptop')} Stand - Ergonomic Desk Riser",
                "bullets": [
                    "Adjustable height for perfect ergonomics",
                    "Sturdy aluminum construction",
                    "Improved ventilation for laptop cooling"
                ],
                "description": "Elevate your workspace with this premium laptop stand."
            },
            {
                "title": f"Adjustable {product.get('type', 'Laptop')} Stand - Space-Saving Design",
                "bullets": [
                    "Multiple height settings",
                    "Compact footprint",
                    "Compatible with all laptop sizes"
                ],
                "description": "Maximize desk space while improving posture."
            }
        ]
    
    return variations


def score_content_variations(
    variations: List[Dict[str, Any]],
    product: Dict[str, Any]
) -> List[Tuple[Dict[str, Any], float]]:
    """
    Mock scoring of content variations.
    Returns list of (variation, score) tuples.
    """
    scored = []
    for i, variation in enumerate(variations):
        # Simple scoring based on length and structure
        score = 0.5 + (i * 0.1)  # First variation scores higher
        if len(variation.get("title", "")) > 40:
            score += 0.1
        if len(variation.get("bullets", [])) >= 3:
            score += 0.1
        if variation.get("description"):
            score += 0.1
        scored.append((variation, min(score, 1.0)))
    
    # Sort by score descending
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored


# ============================================================================
# Product Categorization Helpers
# ============================================================================

def extract_product_attributes(product: Dict[str, Any]) -> Dict[str, Any]:
    """
    Mock attribute extraction from product title and description.
    """
    title_lower = product.get("title", "").lower()
    description_lower = product.get("description", "").lower()
    text = f"{title_lower} {description_lower}"
    
    attributes = {
        "keywords": [],
        "product_type": None,
        "material": None,
        "use_case": None
    }
    
    # Simple keyword extraction
    keywords = ["wireless", "charger", "phone", "stand", "case", "laptop", "desk"]
    for kw in keywords:
        if kw in text:
            attributes["keywords"].append(kw)
    
    # Determine product type
    if "charger" in text:
        attributes["product_type"] = "charger"
    elif "stand" in text:
        attributes["product_type"] = "stand"
    elif "case" in text:
        attributes["product_type"] = "case"
    
    # Material detection
    if "aluminum" in text or "metal" in text:
        attributes["material"] = "metal"
    elif "silicone" in text or "plastic" in text:
        attributes["material"] = "plastic"
    
    return attributes


def match_category_requirements(
    attributes: Dict[str, Any],
    categories: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Mock category matching.
    Returns list of matching categories with match scores.
    """
    matches = []
    for cat in categories:
        score = 0.0
        
        # Check keyword overlap
        cat_keywords = cat.get("keywords", [])
        attr_keywords = attributes.get("keywords", [])
        overlap = len(set(cat_keywords) & set(attr_keywords))
        score += overlap * 0.2
        
        # Check product type match
        if attributes.get("product_type") == cat.get("product_type"):
            score += 0.5
        
        matches.append({
            "category_id": cat["id"],
            "category_name": cat["name"],
            "match_score": min(score, 1.0),
            "matched_attributes": list(set(cat_keywords) & set(attr_keywords))
        })
    
    # Sort by score descending
    matches.sort(key=lambda x: x["match_score"], reverse=True)
    return matches[:10]  # Top 10 matches


def score_category_confidence(
    matches: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Mock confidence scoring for category matches.
    """
    scored = []
    for match in matches:
        base_score = match["match_score"]
        # Add confidence based on number of matched attributes
        confidence = base_score + (len(match.get("matched_attributes", [])) * 0.05)
        match["confidence"] = min(confidence, 1.0)
        scored.append(match)
    
    return scored


def resolve_category_ambiguity(
    scored_matches: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Mock ambiguity resolution.
    Returns decision with reasoning.
    """
    if not scored_matches:
        return {
            "selected_category": None,
            "reasoning": "No matching categories found",
            "confidence": 0.0
        }
    
    top_match = scored_matches[0]
    second_match = scored_matches[1] if len(scored_matches) > 1 else None
    
    # Check if there's ambiguity (top 2 are close)
    is_ambiguous = False
    if second_match:
        score_diff = top_match["confidence"] - second_match["confidence"]
        is_ambiguous = score_diff < 0.2
    
    if is_ambiguous:
        reasoning = (
            f"Ambiguous match: {top_match['category_name']} (score: {top_match['confidence']:.2f}) "
            f"vs {second_match['category_name']} (score: {second_match['confidence']:.2f}). "
            "Selected based on keyword overlap."
        )
    else:
        reasoning = (
            f"Clear match: {top_match['category_name']} with confidence {top_match['confidence']:.2f}. "
            f"Matched attributes: {', '.join(top_match.get('matched_attributes', []))}"
        )
    
    return {
        "selected_category": top_match["category_id"],
        "category_name": top_match["category_name"],
        "reasoning": reasoning,
        "confidence": top_match["confidence"],
        "is_ambiguous": is_ambiguous
    }


