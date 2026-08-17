# agents/graph.py
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from langgraph.graph import StateGraph, END
from agents.state import AgentState
from agents.planner import planner_node
from agents.retrivers import table_retriever_node, narrative_retriever_node, resolve_pdf_path
from agents.synthesis import synthesis_node
from agents.verifier import verifier_node
from ingestion.parser import chunk_by_section, clean_table, extract_narrative_text, extract_tables_from_pages

def build_graph():
    graph = StateGraph(AgentState)
    
    graph.add_node("planner", planner_node)
    graph.add_node("table_retriever", table_retriever_node)
    graph.add_node("narrative_retriever", narrative_retriever_node)
    graph.add_node("synthesis", synthesis_node)
    graph.add_node("verifier", verifier_node)
    
    graph.set_entry_point("planner")
    graph.add_edge("planner", "table_retriever")
    graph.add_edge("planner", "narrative_retriever")
    graph.add_edge("table_retriever", "synthesis")
    graph.add_edge("narrative_retriever", "synthesis")
    graph.add_edge("synthesis", "verifier")
    graph.add_edge("verifier", END)
    
    return graph.compile()

if __name__ == "__main__":
    app = build_graph()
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
    
    
    initial_state = {
        "question": "why did revenue increase?",
        "table_data": cleaned_data_page_82,
        "embedded_chunks": embedded_chunks,
    }
    
    result = app.invoke(initial_state)
    print("FINAL ANSWER:", result["final_answer"])
    print("VERIFIED:", result["verified"])