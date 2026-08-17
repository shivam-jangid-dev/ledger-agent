import json
import os
from groq import Groq
from dotenv import load_dotenv
load_dotenv()

client = Groq()


def get_model_name():
    preferred = os.getenv("GROQ_MODEL")
    candidates = []
    if preferred:
        candidates.append(preferred)
    candidates.extend([
        "openai/gpt-oss-120b",
        "llama-3.1-70b-versatile",
        "llama-3.1-8b-instant",
    ])

    seen = set()
    for model_name in candidates:
        if model_name and model_name not in seen:
            seen.add(model_name)
            return model_name
    return "openai/gpt-oss-120b"

PLANNER_PROMPT = """You are a planning agent for a financial document Q&A system.
Given a user's question about a company's 10-K filing, decide:
1. needs_table: true if the answer requires an exact number (revenue, net income, expenses, etc.)
2. needs_narrative: true if the answer requires an explanation of WHY something happened
3. metric: the specific financial metric mentioned (e.g. "revenue", "net income", "cost of revenue"), or null if none is clearly mentioned
4. year: the year mentioned as an integer, or 2025 if not specified

IMPORTANT: Questions asking "why did X increase/decrease/change" need BOTH needs_table=true 
(to state the actual number) AND needs_narrative=true (to explain the cause). Do not set 
needs_table=false just because the question is phrased causally — a complete answer to a 
"why" question about a metric still states the metric's value.

Respond ONLY with valid JSON, no other text, in this exact format:
{{"needs_table": true, "needs_narrative": false, "metric": "revenue", "year": 2025}}

Question: {question}"""

def planner_node(state):
    question = state["question"].lower()

    response = client.chat.completions.create(
        model=get_model_name(),
        response_format={"type": "json_object"},
        max_tokens=400,
        timeout=30.0,
        messages=[{"role": "user", "content": PLANNER_PROMPT.format(question=question)}]
    )

    raw_text = response.choices[0].message.content

    try:
        plan = json.loads(raw_text)
    except json.JSONDecodeError:
        plan = {"needs_table": True, "needs_narrative": True, "metric": "revenue", "year": 2025}

    return {
        "needs_table": plan.get("needs_table", True),
        "needs_narrative": plan.get("needs_narrative", True),
        "metric": plan.get("metric", "revenue"),
        "year": plan.get("year", 2025),
    }

if __name__ == "__main__":

    test_questions = [
        "why did revenue increase?",
        "what was net income in 2025?",
        "how did operating expenses change?",
    ]
    for q in test_questions:
        result = planner_node({"question": q})
        print(q, "->", result)