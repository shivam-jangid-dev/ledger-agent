import os
import sys
import re

# Ensure the repository root is on sys.path when running this script directly
ROOT_DIR = os.path.dirname(os.path.dirname(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

import pdfplumber
from retrieval.vector_search import embed_chunks, search

def find_relevant_pages(pdf_path, keyword="total revenue"):
    with pdfplumber.open(pdf_path) as pdf:
        pages = []
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            if keyword.lower() in text.lower():   # lowercase both sides
                pages.append(i)
        return pages

def extract_tables_from_pages(pdf_path, page_numbers):
    with pdfplumber.open(pdf_path) as pdf:
        page = pdf.pages[page_numbers] 
        return page.extract_tables() 

def clean_row(row):
    label = row[0]
    value = [cell for cell in row[1:] if cell not in (None,'$', "")]
    return label, value

def clean_table(raw_table, page_number, table_index, source_file):
    cleaned_rows = []
    for row in raw_table:
        label, values = clean_row(row)
        label = label.strip()
        if not label or not values:   # skip blank rows and header-only rows
            continue
        cleaned_rows.append({
            "label": label,
            "value": values,
            "page_number": page_number,
            "table_index": table_index,
            "source_file": source_file,
        })
    return cleaned_rows

def extract_narrative_text(pdf_path, start_page, end_page):
    with pdfplumber.open(pdf_path) as pdf:
        text_by_page = []
        for i in range(start_page, end_page + 1):
            page = pdf.pages[i]
            text = page.extract_text() or ""
            text_by_page.append({"page_number": i, "text": text})
    return text_by_page

def chunk_narrative(text_by_page, source_file, chunk_size=800, overlap=150):
    """
    Splits page text into paragraph-based chunks with overlap between
    consecutive chunks, tagged with source page.
    """
    chunks = []
    for page_data in text_by_page:
        page_number = page_data["page_number"]
        paragraphs = [p.strip() for p in page_data["text"].split("\n\n") if p.strip()]

        current_chunk = ""
        for para in paragraphs:
            if len(current_chunk) + len(para) > chunk_size and current_chunk:
                chunks.append({
                    "text": current_chunk.strip(),
                    "page_number": page_number,
                    "source_file": source_file,
                })
                # start next chunk with the tail of the previous one (the overlap)
                current_chunk = current_chunk[-overlap:] + "\n\n"
            current_chunk += para + "\n\n"

        if current_chunk.strip():
            chunks.append({
                "text": current_chunk.strip(),
                "page_number": page_number,
                "source_file": source_file,
            })
    return chunks

SECTION_HEADINGS = [
    "Revenue", "Cost of Revenue", "Operations and Support",
    "Product Development", "Sales and Marketing",
    "General and Administrative", "Other expense, net",
    "Provision for income taxes", "Liquidity and Capital Resources"
]

def looks_like_table_row(line):
    """A line is probably part of a table if it's mostly digits/%/$ characters."""
    stripped = line.strip()
    if not stripped:
        return False
    non_numeric_chars = sum(1 for c in stripped if c.isalpha())
    return non_numeric_chars < len(stripped) * 0.3


def split_definition_from_explanation(text):
    """
    Splits a section's text into (definition, explanation).
    Explanation sentences start with '<Thing> increased/decreased $'.
    """
    match = re.search(r'[A-Z][a-zA-Z ]+ (?:increased|decreased) \$', text)
    if match:
        split_point = match.start()
        return text[:split_point].strip(), text[split_point:].strip()
    return text.strip(), ""


def chunk_by_section(text_by_page, source_file):
    """
    Pass 1: split narrative text into one chunk per MD&A section heading
            (Revenue, Cost of Revenue, etc.), guarding against false
            matches inside tables.
    Pass 2: split each section chunk further into a 'definition' chunk
            and an 'explanation' chunk, so the embedding for each isn't
            diluted by mixing accounting-policy text with the actual
            year-over-year change explanation.
    """
    # ---- Pass 1: one chunk per section ----
    raw_chunks = []
    current_heading = "Intro"
    current_text = ""
    current_page = None

    for page_data in text_by_page:
        page_number = page_data["page_number"]
        lines = page_data["text"].split("\n")

        for idx, line in enumerate(lines):
            stripped = line.strip()
            next_line = lines[idx + 1].strip() if idx + 1 < len(lines) else ""

            is_heading = (
                stripped in SECTION_HEADINGS
                and len(stripped) < 40
                and not looks_like_table_row(next_line)
            )

            if is_heading:
                if current_text.strip():
                    raw_chunks.append({
                        "heading": current_heading,
                        "text": current_text.strip(),
                        "page_number": current_page,
                        "source_file": source_file,
                    })
                    current_text = ""
                current_heading = stripped
                current_page = page_number
            else:
                current_text += line + "\n"
                if current_page is None:
                    current_page = page_number

    if current_text.strip():
        raw_chunks.append({
            "heading": current_heading,
            "text": current_text.strip(),
            "page_number": current_page,
            "source_file": source_file,
        })

    # ---- Pass 2: split each section into definition + explanation ----
    final_chunks = []
    for c in raw_chunks:
        definition, explanation = split_definition_from_explanation(c["text"])
        if definition:
            final_chunks.append({**c, "text": definition, "part": "definition"})
        if explanation:
            final_chunks.append({**c, "text": explanation, "part": "explanation"})

    return final_chunks

# TODO: search across all extracted tables, not just one hardcoded page
def lookup_metric(cleaned_rows, label_query, year = None):
    year_columns = {2023: 0, 2024: 1, 2025: 2}
    matches = [
        row for row in cleaned_rows
        if label_query.lower() in row["label"].lower()
    ]

    if not matches:
        return None

    result = []
    for row in matches:
        entry = {
            "label": row["label"],
            "page_number": row["page_number"],
            "source_file": row["source_file"],
        }
        if year and year in year_columns:
            idx = year_columns[year]
            if idx < len(row["value"]):
                entry["value"] = row["value"][idx]
                entry["year"] = year
        else:
            entry["value"] = row["value"]
        result.append(entry)
    return result

if __name__ == "__main__":
    pdf_path = "NASDAQ_ABNB_2025.pdf"
    start_page = 82
    end_page = 44

    tables = extract_tables_from_pages(pdf_path, start_page)
    cleaned_data_page_82 = clean_table(tables[0], start_page, 0, pdf_path)
    results = lookup_metric(cleaned_data_page_82, "revenue", year=2025)
    print(results)

    results = lookup_metric(cleaned_data_page_82, "net income")
    print(results)

    # text_by_page = extract_narrative_text("NASDAQ_ABNB_2025.pdf", 36, 44)
    # chunks = chunk_by_section(text_by_page, "NASDAQ_ABNB_2025.pdf")

    # # sanity check: see what the split actually produced
    # for c in chunks:
    #     print(f"[{c['heading']}] ({c.get('part', '?')}) page {c['page_number']} — {c['text'][:100]}")

    # print("\n" + "="*50)

    # embedded_chunks = embed_chunks(chunks)

    # for q in ["why did revenue increase?", "what drove the increase in revenue"]:
    #     print(f"\n=== Query: {q} ===")
    #     results = search(q, embedded_chunks, top_k=3)
    #     for chunk, score in results:
    #         print(f"Score: {score:.4f} | [{chunk['heading']}] ({chunk.get('part','?')}) page {chunk['page_number']}")
    #         print(chunk["text"][:150])
    #         print("---")

    # for kw in ["md&a", "results of operations", "discussion and analysis"]:
    #     pages = find_relevant_pages(pdf_path, kw)
    #     print(f"'{kw}': {pages}")
    # print(f"Relevant pages containing '{keywords}': {relevant_pages}")
    
    # for page_number in relevant_pages:
    #     tables = extract_tables_from_pages(pdf_path, page_number)

    #     for table_index, table in enumerate(tables):
    #         cleaned_data = clean_table(table, page_number, table_index, pdf_path)
    #         # print(f"Cleaned data from page {page_number}, table {table_index}: {cleaned_data}")


    #     mdanda = extract_narrative_text(pdf_path, page_number, page_number)
    #     chunks = chunk_narrative(mdanda, pdf_path) 
    #     print(f"Chunks of narrative text from page {page_number}: {chunks}")     