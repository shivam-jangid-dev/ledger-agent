import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from ingestion.parser import (
    chunk_by_section,
    clean_table,
    extract_narrative_text,
    extract_tables_from_pages,
    lookup_metric,
)
from retrieval.vector_search import search


def resolve_pdf_path():
    candidates = [
        os.environ.get("PDF_PATH"),
        os.path.join(ROOT_DIR, "NASDAQ_ABNB_2025.pdf"),
        os.path.join(ROOT_DIR, "ingestion", "NASDAQ_ABNB_2025.pdf"),
        os.path.join(ROOT_DIR, "data", "NASDAQ_ABNB_2025.pdf"),
    ]

    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return candidate

    raise FileNotFoundError(
        "PDF file not found. Put NASDAQ_ABNB_2025.pdf in the project root or set the PDF_PATH environment variable."
    )


# TODO: parse actual metric + year from `question` instead of hardcoding
# agents/retrievers.py

def table_retriever_node(state):
    if not state.get("needs_table"):
        return {"table_results": None}
    
    table_data = state.get("table_data", [])
    metric = state.get("metric", "revenue")
    year = state.get("year")
    
    results = lookup_metric(table_data, metric, year=year)
    
    return {"table_results": results}


def narrative_retriever_node(state):
    if not state.get("needs_narrative"):
        return {"narrative_results": None}
    
    question = state["question"]
    embedded_chunks = state.get("embedded_chunks", [])
    
    if not embedded_chunks:
        return {"narrative_results": []}
    
    results = search(question, embedded_chunks, top_k=3)
    
    formatted = [
        {
            "heading": chunk["heading"],
            "part": chunk.get("part"),
            "page_number": chunk["page_number"],
            "text": chunk["text"],
            "score": float(score),
        }
        for chunk, score in results
    ]
    
    return {"narrative_results": formatted}

if __name__ == "__main__":
    pdf_path = resolve_pdf_path()
    table_page = 82
    narrative_start_page = 36
    narrative_end_page = 44

    tables = extract_tables_from_pages(pdf_path, table_page)
    cleaned_data_page_82 = clean_table(tables[0], table_page, 0, pdf_path)

    text_by_page = extract_narrative_text(pdf_path, narrative_start_page, narrative_end_page)
    chunks = chunk_by_section(text_by_page, pdf_path)

    embedded_chunks = []
    try:
        from retrieval.vector_search import embed_chunks

        embedded_chunks = embed_chunks(chunks)
    except Exception:
        embedded_chunks = []

    test_state = {
        "question": "why did revenue increase?",
        "needs_table": True,
        "needs_narrative": True,
        "table_data": cleaned_data_page_82,
        "embedded_chunks": embedded_chunks,
        "year": 2025,
    }

    print(table_retriever_node(test_state))
    print(narrative_retriever_node(test_state))