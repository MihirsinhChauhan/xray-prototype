"""Sample product data for demonstration."""

# Input product (user's product)
LAPTOP_STAND = {
    "id": "B08XYZ123",
    "title": "Premium Aluminum Laptop Stand - Ergonomic Desk Riser for MacBook",
    "category": "Electronics > Computers & Accessories > Laptop Accessories",
    "price": 35.99,
    "rating": 4.5,
    "reviews": 1250,
}

# Candidate products (some good, some bad)
CANDIDATES = [
    # Good matches
    {
        "id": "B09GOOD001",
        "title": "Adjustable Laptop Stand - Silver Aluminum Computer Riser",
        "category": "Electronics > Computers & Accessories > Laptop Accessories",
        "price": 32.99,
        "rating": 4.6,
        "reviews": 2100,
        "relevance_score": 0.95,
    },
    {
        "id": "B09GOOD002",
        "title": "Ergonomic Laptop Stand for Desk - Metal Computer Stand",
        "category": "Electronics > Computers & Accessories > Laptop Accessories",
        "price": 39.99,
        "rating": 4.4,
        "reviews": 850,
        "relevance_score": 0.92,
    },
    # Bad match (phone case) - will be incorrectly selected in bad run
    {
        "id": "B09PHONE99",
        "title": "Premium Aluminum Phone Case Stand for iPhone 14",
        "category": "Electronics > Cell Phones & Accessories > Cases",
        "price": 24.99,
        "rating": 4.7,
        "reviews": 3500,
        "relevance_score": 0.78,  # High score due to keyword overlap
    },
    # Other products (filler)
    *[
        {
            "id": f"B09FILL{i:03d}",
            "title": f"Random Product {i}",
            "category": "Electronics > Other",
            "price": 20 + (i % 30),
            "rating": 3.5 + (i % 15) / 10,
            "reviews": 100 + i * 10,
            "relevance_score": 0.3 + (i % 50) / 100,
        }
        for i in range(200)
    ],
]


