# Ledger Agent

**A multi-agent RAG system that answers questions about financial filings — with every claim traced to an exact source line and checked before it's shown, or flagged as unverified.**

Most tools that let you "chat with a PDF" will confidently state a number they never actually retrieved. Ledger Agent is built around the opposite default: numbers come from structured extraction (not vector search), every answer is stitched together with citations, and a separate verifier agent re-checks each claim against the source data before anything reaches the user.

> ⚠️ **Status: active portfolio project, built over 5 days.** This README documents both what works and what doesn't. Known limitations are called out explicitly rather than hidden — see [Known Limitations](#known-limitations).

---

## Table of Contents

- [Why this exists](#why-this-exists)
- [Architecture](#architecture)
- [Design decisions](#design-decisions-and-why)
- [Tech stack](#tech-stack)
- [How it works, end to end](#how-it-works-end-to-end)
- [What I debugged along the way](#what-i-debugged-along-the-way)
- [Known limitations](#known-limitations)
- [Setup](#setup)
- [Roadmap](#roadmap)

---

## Why this exists

Financial filings (10-Ks, 10-Qs) mix two fundamentally different kinds of content:

- **Structured data** — balance sheets, income statements, cash flow statements. Numbers that need to be *exact*.
- **Unstructured narrative** — MD&A, risk factors, footnotes. Explanations that need to be *found*, not guessed.

Naive RAG treats both the same way: chunk everything, embed everything, retrieve by similarity. That approach breaks specifically on financial documents, because the same number (e.g. "revenue") appears in multiple places with different meanings — a total, a segment breakdown, a passing mention in a risk factor — and a plain vector search has no way to know which one actually answers the question.

Ledger Agent's core design bet: **use structured lookup for numbers, hybrid retrieval for narrative, and verify every claim against its source before it's shown.** The rest of this README is about how that bet was built and what broke along the way.

---

## Architecture

### System-level view

The production design (partially built, partially scoped — see [Roadmap](#roadmap)) separates ingestion (async, once per filing) from the per-query agent pipeline, with dedicated storage for structured vs. unstructured data:

```
Client → API Gateway
              │
              ├─→ [Ingestion Pipeline] (async, on upload)
              │      Job Queue/Worker → Object Storage (raw PDFs)
              │                       → Table Store (structured line items)
              │                       → Hybrid Search Index (vector + BM25, narrative chunks)
              │
              └─→ [Agent Orchestration Service] (LangGraph)
                     → Planner → Table Retriever + Narrative Retriever (parallel)
                     → Synthesis → Verifier → Response Cache → Answer + citations
```

### Request-level flow (what actually runs per question)

```
Query received
     │
     ▼
Cache lookup ──(hit)──→ Return cached answer
     │ (miss)
     ▼
Planner agent
  decides: needs_table? needs_narrative? which metric? which year?
     │
     ├──────────────┬──────────────┐
     ▼              ▼              
Table Retriever   Narrative Retriever
  (structured        (hybrid search:
   lookup, no          dense + BM25,
   embeddings)         with RRF fusion)
     │              │
     └──────┬───────┘
            ▼
      Synthesis agent
   drafts answer, tags every claim with its source
            │
            ▼
      Verifier agent
   re-checks each claim against the actual retrieved data
            │
      ┌─────┴─────┐
   passed       failed → retry (max 2) → if still failing, 
      │                   flag as unverified rather than 
      ▼                   silently shipping the claim
 Final answer + citations
```

**Why the verifier is a hard gate, not a formality:** the synthesis agent is the highest-hallucination-risk step in the pipeline — it's the one place an LLM might blend retrieved facts with something it "remembers" from pretraining. The verifier's only job is to catch that gap, by re-showing the source data and the draft and asking, explicitly, whether each claim is actually supported.

---

## Design decisions, and why

| Decision | Reasoning |
|---|---|
| **Structured SQL/dict lookup for tables, not RAG** | Financial tables are already structured — running vector search over them introduces retrieval error (wrong period, wrong row) where none is needed. "What was revenue in 2025" should be a direct lookup, not a semantic search that might return a similar-sounding but wrong line item. |
| **Hybrid retrieval (planned) for narrative only** | Narrative text needs both concept matching ("why did margin decline") and exact terminology matching ("goodwill impairment") — dense embeddings alone can blur related-but-different terms. |
| **Two separate agents for retrieval, not one** | Table and narrative retrieval have different failure modes and different tools underneath. Keeping them separate means a failure/timeout in one doesn't block the other, and each is independently testable. |
| **A dedicated verifier agent, separate from synthesis** | Asking a model to "write an accurate answer" and asking it to "check whether this answer is accurate" are different tasks. Separating them into two calls, with the second one re-shown the raw source data, catches errors the first call can't see in itself. |
| **Section-heading-based chunking over fixed character-count chunking** | Discovered empirically (see [debugging log](#what-i-debugged-along-the-way)) — fixed-size chunks mixed unrelated topics (e.g. stock comp table + revenue explanation) into one chunk, diluting the embedding for both. Splitting at real document structure (section headings, then definition-vs-explanation) fixed this. |
| **Small/fast LLM (Llama 3.1 8B via Groq) over a larger model** | Free tier, low latency, no billing setup — appropriate for a 5-day build. Traded off against reliability on complex multi-claim verification (documented as a known limitation, not hidden). |
| **Local embeddings (`sentence-transformers`) over an embedding API** | No external dependency, no cost, runs fully offline — reasonable for this scale of project. |

---

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Agent orchestration | **LangGraph** | Explicit state graph with conditional/parallel edges — matches the planner → retrieve (parallel) → synthesize → verify → retry flow directly. |
| LLM (planner, synthesis, verifier) | **Llama 3.1 8B via Groq** | Fast, free-tier, no billing friction for a time-boxed build. Known trade-off on complex reasoning — see limitations. |
| PDF parsing | **pdfplumber** | Explicit control over table vs. text extraction — chosen over `unstructured.io` specifically to understand the extraction mechanics, not hide behind an auto-detector. |
| Embeddings | **sentence-transformers (`all-MiniLM-L6-v2`)**, local | No API key, no cost, sufficient quality for portfolio scale. |
| Narrative search (current) | **In-memory cosine similarity** over embedded chunks | At ~15-20 chunks per filing, no index is needed — a real vector store (Chroma/Qdrant) is scoped for when this scales past one filing. |
| Table storage (current) | **Python dicts / in-memory structured rows** | Proven correct first at small scale; Postgres is scoped for the production version. |

---

## How it works, end to end

1. **Ingestion (one filing, done once):** A 10-K PDF is parsed with `pdfplumber`. Tables (balance sheet, income statement, footnote tables) are extracted as structured rows, each tagged with its exact page and table index. The MD&A narrative section is located, split by section heading (Revenue, Cost of Revenue, Operations and Support, etc.), and each section is further split into a "definition" chunk and a "change explanation" chunk.

2. **Embedding:** Narrative chunks are embedded locally. Table rows are left as structured data — no embedding, since they're queried directly.

3. **A question comes in.** The **planner agent** (LLM call) reads it and decides: does this need table data, narrative data, or both? It also extracts which specific metric and year are being asked about.

4. **Retrieval runs in parallel.** The **table retriever** does a direct structured lookup for the extracted metric/year. The **narrative retriever** embeds the question and finds the closest chunks by cosine similarity.

5. **Synthesis** (LLM call) drafts an answer using *only* the retrieved data, with every claim tagged with a page citation.

6. **Verification** (LLM call) re-checks each claim in the draft against the actual retrieved data, independently. If a claim isn't supported, the system flags it rather than shipping it silently.

7. **The final answer**, with citations, is returned — along with (in the full UI) an expandable trace showing what the planner decided and what each agent retrieved.

---

## What I debugged along the way

This section exists because the debugging process is arguably more informative than the finished pipeline.

**Chunking, round 1 — fixed character count.** Splitting narrative text every ~800 characters produced chunks that mixed multiple topics (a stock-compensation table bleeding into the actual "Revenue increased..." explanation on the same page). Retrieval for "why did revenue increase?" surfaced an EBITDA reconciliation table and a Product Development paragraph ahead of the actual revenue explanation — technically topically related, not actually the answer.

**Chunking, round 2 — section-heading-based splitting.** Detected real MD&A section headings (Revenue, Cost of Revenue, Operations and Support, ...) as chunk boundaries instead of a fixed character count. This fixed topic-mixing across sections, but the `[Revenue]` chunk still didn't win top rank for causal questions — because each section chunk itself mixed a long *accounting-policy definition* paragraph with a short *year-over-year change explanation* sentence, and the definition dominated the embedding.

**Chunking, round 3 — definition/explanation split.** Split each section further at the pattern `"<Metric> increased/decreased $..."`, isolating the actual causal explanation into its own chunk. This fixed retrieval: the correct `[Revenue] (explanation)` chunk moved from ranking 3rd (~0.40 similarity) to 1st (~0.67-0.70 similarity, a clear margin over runner-ups) for both "why did revenue increase?" and paraphrased versions of the same question.

**Planner prompt gap.** The first version of the LLM planner classified "why did revenue increase?" as narrative-only (`needs_table: False`), missing that a complete answer to a "why did X change" question still needs to state the actual number. This wasn't a code bug — it was an unstated assumption in the prompt. Making it explicit ("questions asking why X increased still need needs_table=true to state the value") fixed it immediately.

**Verifier reliability.** Tested against a deliberately fabricated draft (invented numbers, invented cause) — correctly flagged as unverified with accurate reasoning. Tested against a truthful single-claim draft — initially failed, traced to a truncated test fixture rather than a real bug (the test's mock narrative text literally didn't contain the fact being claimed). Once corrected, passed. However, on the *real* multi-claim synthesis output (table fact + 3 narrative facts combined), the verifier incorrectly rejected some true, well-supported claims — see [Known Limitations](#known-limitations).

---

## Known limitations

Documented honestly, not hidden, because this is more useful to a reader than a project that claims to have no rough edges.

- **Verifier reliability degrades on multi-claim answers.** Reliably catches fabricated single claims. On answers synthesizing 3+ claims across multiple source chunks, it sometimes flags true, supported claims as unsupported — likely a reasoning-capacity limit of the 8B model when cross-checking several claims against several sources simultaneously. Current behavior fails conservative (under-trusts good answers) rather than permissive (over-trusts bad ones), which is the safer failure mode, but it will show up as reduced accuracy in eval scoring. Planned fix: verify one claim at a time in separate calls, or use a larger model specifically for verification.
- **Section-heading chunking is filing-specific.** The heading list (`Revenue`, `Cost of Revenue`, etc.) was hardcoded from direct observation of one company's 10-K. A different filer's MD&A structure or heading wording would need the list extended or a more general heading-detection approach.
- **Table retrieval covers one filing/page range at a time.** The lookup function currently searches within a pre-selected table extraction rather than across all tables in a filing automatically — noted in code as a TODO, not yet generalized.
- **No hybrid (dense + BM25) search yet.** Narrative retrieval currently uses dense embeddings only. BM25 fusion (for exact-terminology matches like specific accounting terms) is scoped but not built — see Roadmap.
- **In-memory storage only.** No persistent database yet; state doesn't survive a process restart. Scoped for Postgres + a vector store in the production architecture.
- **Synthesis prose quality is uneven.** The small model sometimes produces answers as loosely-joined separate sentences per source rather than one fluent integrated statement. Factually grounded (every citation traces correctly), but not always elegant.

---

## Setup

```bash
git clone <repo-url>
cd ledger-agent
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file with:
```
GROQ_API_KEY=your_key_here
```

Place a 10-K PDF in the `ingestion/` folder, then:
```bash
python agents/graph.py
```

---

## Roadmap

Scoped but not yet built, in priority order:
1. Fix table retrieval to search across all extracted tables, not a pre-selected page
2. Add BM25 + RRF fusion alongside dense retrieval for narrative
3. Per-claim verification (one LLM call per claim) to address multi-claim reliability
4. Move table/narrative storage to Postgres + a real vector store (Qdrant/pgvector)
5. Async ingestion via job queue, so upload doesn't block on parsing
6. Response caching
7. Second domain adapter (codebase/docs research agent) reusing the same graph, to demonstrate the architecture generalizes beyond financial filings

---

*Built as a portfolio project focused on demonstrating agent orchestration and retrieval-grounded verification, not production completeness. See [Known Limitations](#known-limitations) for an honest account of what's solid and what's scoped for later.*