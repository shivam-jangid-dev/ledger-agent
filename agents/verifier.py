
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

VERIFIER_PROMPT = """You are a fact-checking agent. Below is a draft answer and the source data 
it was supposed to be based on. Check whether every factual claim in the draft is actually 
supported by the source data.

Respond ONLY with valid JSON in this format:
{{"verified": true, "issues": []}}
or
{{"verified": false, "issues": ["claim X is not supported by the source data because..."]}}

SOURCE DATA:
{source_data}

DRAFT ANSWER:
{draft}"""

def verifier_node(state):
    draft = state.get("draft_answer", "")
    table_results = state.get("table_results") or []
    narrative_results = state.get("narrative_results") or []
    
    source_str = json.dumps(table_results) + "\n" + json.dumps(
        [{"text": n["text"], "page": n["page_number"]} for n in narrative_results]
    )
    
    response = client.chat.completions.create(
        model=get_model_name(),
        response_format={"type": "json_object"},
        max_tokens=800,
        timeout=30.0,
        messages=[{
            "role": "user",
            "content": VERIFIER_PROMPT.format(source_data=source_str, draft=draft)
        }]
    )
    
    try:
        result = json.loads(response.choices[0].message.content)
    except json.JSONDecodeError:
        result = {"verified": False, "issues": ["Verifier response was not valid JSON."]}
    
    verified = result.get("verified", False)
    
    return {
        "verified": verified,
        "final_answer": draft if verified else f"[UNVERIFIED — {result.get('issues')}] {draft}",
    }

if __name__ == "__main__":
    good_state = {
        "draft_answer": "Revenue increased due to an increase in Nights and Seats Booked... [source: page 42]",
        "table_results": [{"label": "Revenue", "value": "12,241", "page_number": 82}],
        "narrative_results": [{
            "text": "Revenue increased $1.1 billion, or 10%, in 2025, primarily due to an increase in the number of check-ins relating to Nights and Seats Booked. On a constant-currency basis, revenue increased 10% compared to the same period in the prior year.",
            "page_number": 42,
        }],
    }
    print(verifier_node(good_state))