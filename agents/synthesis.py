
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

SYNTHESIS_PROMPT = """You are a financial analyst assistant. Answer the user's question using 
ONLY the data provided below. Do not use any outside knowledge or make up numbers.

Every factual claim in your answer MUST end with a citation in this format: [source: page X].
If the provided data doesn't fully answer the question, say so explicitly rather than guessing.

Write ONE integrated, fluent answer — do not write separate sentences per source. Combine the 
number and the explanation into a single coherent statement where possible.

Question: {question}

TABLE DATA:
{table_data}

NARRATIVE DATA:
{narrative_data}

Write a clear, concise answer (2-4 sentences) using only the above data, with citations."""


def synthesis_node(state):
    question = state.get("question", "")
    table_results = state.get("table_results") or []    
    narrative_results = state.get("narrative_results") or []

    table_str = "\n".join(
        f"- {t['label']}: {t.get('value', t.get('values'))} (page {t['page_number']})"
        for t in table_results
    ) or "None provided."
    
    narrative_str = "\n".join(
        f"- [{n['heading']}] {n['text']} (page {n['page_number']})"
        for n in narrative_results
    ) or "None provided."

    response = client.chat.completions.create(
        model=get_model_name(),
        max_tokens=400,
        timeout=30.0,
        messages=[
            {
                "role": "user",
                "content": SYNTHESIS_PROMPT.format(
                    question=question,
                    table_data=table_str,
                    narrative_data=narrative_str
                )
            }
        ]
    )
    draft = response.choices[0].message.content.strip()
    return {"draft_answer": draft}

if __name__ == "__main__":
    test_state = {
        "question": "why did revenue increase?",
        "table_results": [{"label": "Revenue", "value": "12,241", "page_number": 82}],
        "narrative_results": [{
            "heading": "Revenue",
            "text": "Revenue increased $1.1 billion, or 10%, in 2025, primarily due to an increase in the number of check-ins relating to Nights and Seats Booked.",
            "page_number": 42,
        }],
    }
    result = synthesis_node(test_state)
    print(result["draft_answer"])