import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from eval.dataset import EVAL_SET
from agents.graph import build_graph
from ingestion.build_table_dataset import build_full_table_dataset
from ingestion.parser import extract_narrative_text, chunk_by_section
from retrieval.vector_search import embed_chunks

def setup_data(pdf_path):
    table_data = build_full_table_dataset(pdf_path)

    text_by_page = extract_narrative_text(pdf_path, 36,44)
    chunks = chunk_by_section(text_by_page, pdf_path)
    embedded_chunks = embed_chunks(chunks)

    return table_data, embedded_chunks

def score_answer(final_answer, expected_facts):
    if not final_answer or not isinstance(final_answer, str):
        return 0.0, expected_facts

    answer_lower = final_answer.lower()
    found = [fact for fact in expected_facts if fact.lower() in answer_lower]
    missing = [fact for fact in expected_facts if fact.lower() not in answer_lower]

    score = len(found) / len(expected_facts) if expected_facts else 0.0
    return score, missing

def run_eval(pdf_path):
    app = build_graph()
    table_data, embedded_chunks = setup_data(pdf_path)

    # # temporary debug — add to the top of run_eval(), right after setup_data

    # test_state = {
    #     "question": "What was Airbnb's net income in 2025?",
    #     "table_data": table_data,
    #     "embedded_chunks": embedded_chunks,
    # }

    # output = app.invoke(test_state)
    # print("FULL OUTPUT KEYS:", output.keys())
    # print("FINAL ANSWER:", repr(output.get("final_answer")))
    # print("VERIFIED:", output.get("verified"))
    # print("TABLE RESULTS:", output.get("table_results"))
    # print("NARRATIVE RESULTS:", output.get("narrative_results"))

    results = []

    for item in EVAL_SET:
        initial_state = {
            "question": item["question"],
            "table_data": table_data,
            "embedded_chunks": embedded_chunks,
        }

        try:
            output = app.invoke(initial_state)
            final_answer = output.get("final_answer","")
            verified = output.get("verified", False)
        except Exception as e:
            final_answer = f"ERROR:{e}"
            verified = False

        # ADD THIS:
        print("DEBUG - final_answer:", repr(final_answer))
        print("DEBUG - expected_facts:", item["expected_facts"])

        score, missing = score_answer(final_answer, item["expected_facts"])

        results.append({
            "question": item["question"],
            "category": item["category"],
            "score": score,
            "missing_facts": missing,
            "verified": verified,
            "answer": final_answer,
        })

        print(f"[{item['category']}] {score:.0%} | {item['question']}")
    
    return results

if __name__ == "__main__":
    pdf_path = "NASDAQ_ABNB_2025.pdf"
    results = run_eval(pdf_path)
    
    # summary by category
    from collections import defaultdict
    by_category = defaultdict(list)
    for r in results:
        by_category[r["category"]].append(r["score"])
    
    print("\n=== SUMMARY ===")
    for cat, scores in by_category.items():
        avg = sum(scores) / len(scores)
        print(f"{cat}: {avg:.0%} average ({len(scores)} questions)")
    
    overall = sum(r["score"] for r in results) / len(results)
    print(f"\nOverall: {overall:.0%}")

