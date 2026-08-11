import pdfplumber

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


if __name__ == "__main__":
    pdf_path = "NASDAQ_ABNB_2025.pdf"
    start_page = 36
    end_page = 44

    text_by_page = extract_narrative_text(pdf_path, start_page, end_page)
    chunks = chunk_narrative(text_by_page, pdf_path)

    print(f"Total chunks: {len(chunks)}")
    for c in chunks[:3]:
        print(c["text"][:200])
        print("---")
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