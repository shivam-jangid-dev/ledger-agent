# agents/state.py
from typing import TypedDict, Optional, List

# agents/state.py
class AgentState(TypedDict):
    question: str
    needs_table: bool
    needs_narrative: bool
    table_data: list          # raw cleaned table rows, passed in at graph start
    embedded_chunks: list     # narrative chunks with embeddings, passed in at graph start
    year: Optional[int]
    table_results: Optional[List[dict]]
    narrative_results: Optional[List[dict]]
    metric: Optional[str]
    draft_answer: Optional[str]
    verified: Optional[bool]
    final_answer: Optional[str]        # what actually gets shown to user