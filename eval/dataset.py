EVAL_SET = [
    # --- single-claim: table lookup only ---

    {
        "question": "What was Airbnb's net income in 2025?",
        "category": "single_table",
        "expected_facts": ["2,511"],
    },
    {
        "question": "How much revenue did Airbnb report in 2025?",
        "category": "single_table",
        "expected_facts": ["12,241"],
    },
    {
        "question": "How many Nights and Seats Booked did Airbnb record in 2025?",
        "category": "single_table",
        "expected_facts": ["533 million"],
    },
    {
        "question": "What was Airbnb's Gross Booking Value (GBV) in 2025?",
        "category": "single_table",
        "expected_facts": ["91,273"],
    },
    {
        "question": "What was the Sales and Marketing expense in 2025?",
        "category": "single_table",
        "expected_facts": ["2,588"],
    },

    # --- single-claim: narrative + table ---

    {
        "question": "Why did Airbnb's revenue increase in 2025?",
        "category": "single_narrative",
        "expected_facts": [
            "$1.1 billion",
            "10%",
            "increase in the number of check-ins",
            "Nights and Seats Booked",
        ],
    },
    {
        "question": "Why did cost of revenue increase in 2025?",
        "category": "single_narrative",
        "expected_facts": [
            "$208 million",
            "11%",
            "higher merchant fees",
            "higher pay-in volumes",
            "increase in amortization costs",
            "increase in data hosting services",
        ],
    },
    {
        "question": "Why did operations and support expense increase in 2025?",
        "category": "single_narrative",
        "expected_facts": [
            "$45 million",
            "4%",
            "higher payroll-related expenses",
            "higher insurance costs",
            "higher facilities and information technology costs",
        ],
    },
    {
        "question": "What primarily drove the increase in Gross Booking Value during 2025?",
        "category": "single_narrative",
        "expected_facts": [
            "increase in Nights and Seats Booked",
            "modest increase in ADR",
            "growth in all regions",
        ],
    },
    {
        "question": "Why did Adjusted EBITDA increase in 2025?",
        "category": "single_narrative",
        "expected_facts": [
            "revenue growth",
            "increase in check-ins",
            "Nights and Seats Booked",
            "modest increase in ADR",
        ],
    },

    # --- multi-claim: combining categories ---

    {
        "question": "How did Airbnb's operating expenses change across major categories in 2025?",
        "category": "multi_claim",
        "expected_facts": [
            "Cost of revenue", "$2,086", "11%",
            "Operations and support", "$1,327", "4%",
            "Product development", "$2,354", "14%",
            "Sales and marketing", "$2,588", "20%",
            "General and administrative", "$1,342", "13%",
        ],
    },
    {
        "question": "How did Airbnb perform across its key business metrics in 2025?",
        "category": "multi_claim",
        "expected_facts": [
            "Nights and Seats Booked", "533 million", "8%",
            "Gross Booking Value", "$91,273 million", "12%",
            "Revenue", "$12,241 million", "10%",
        ],
    },
    {
        "question": "Which geographic region generated the most revenue in 2025, and how did each region grow?",
        "category": "multi_claim",
        "expected_facts": [
            "North America", "$5,196 million", "4%",
            "EMEA", "$4,729 million", "14%",
            "Latin America", "$1,160 million", "20%",
            "Asia Pacific", "$1,156 million", "17%",
        ],
    },
    {
        "question": "Summarize Airbnb's profitability in 2025 using revenue, operating income, and net income.",
        "category": "multi_claim",
        "expected_facts": [
            "Revenue", "$12,241 million",
            "Income from operations", "$2,544 million",
            "Net income", "$2,511 million",
            "21%",
        ],
    },
    {
        "question": "How did Free Cash Flow and Adjusted EBITDA perform in 2025, and what primarily drove the improvement?",
        "category": "multi_claim",
        "expected_facts": [
            "Adjusted EBITDA", "$4,297 million",
            "35%",
            "Free Cash Flow", "$4,613 million",
            "38%",
            "increase in check-ins",
            "Nights and Seats Booked",
            "modest increase in ADR",
        ],
    },
]