"""Three original fictional examples, separate from checker logic."""

EXAMPLES = [
    {
        "name": "Supported",
        "reference": "Riverdale Library opened on Jan 5, 2020. It contains 5 million books.",
        "answer": "Riverdale Library opened on January 5, 2020.",
        "expected_verdict": "Supported",
    },
    {
        "name": "Unsupported",
        "reference": "The Aurora Museum displays 1,000 paintings.",
        "answer": "The observatory discovered a new planet.",
        "expected_verdict": "Not Supported",
    },
    {
        "name": "Partially supported",
        "reference": "The Cedar Solar Plant produces 40% of the district's electricity.",
        "answer": "The Cedar Solar Plant produces 60% of the district's electricity.",
        "expected_verdict": "Partially Supported",
    },
]
