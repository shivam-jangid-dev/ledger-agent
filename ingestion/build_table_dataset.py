from ingestion.parser import clean_table, extract_tables_from_pages, split_merged_table


def build_full_table_dataset(pdf_path):
    all_rows = []

    # Canonical income statement (page 82) — clean 3-year format, use for
    # Revenue, Net income, Cost/expense breakdown, tax, interest, etc.
    tables_82 = extract_tables_from_pages(pdf_path, 82)
    all_rows.extend(clean_table(tables_82[0], 82, 0, pdf_path))

    # Adjusted EBITDA, FCF, margins — NOT available on page 82, so pull
    # only these specific rows from page 39's table, skip Net income/Revenue
    # duplicates since page 82 already has them
    tables_39 = extract_tables_from_pages(pdf_path, 39)
    cleaned_39 = clean_table(tables_39[2], 39, 2, pdf_path)
    wanted_labels_39 = {"Adjusted EBITDA", "Adjusted EBITDA Margin", "FCF", "FCF Margin"}
    all_rows.extend([r for r in cleaned_39 if r["label"] in wanted_labels_39])

    # Nights/Seats Booked + GBV (page 41, index 0, split) — unique data,
    # not duplicated elsewhere, keep all of it
    tables_41 = extract_tables_from_pages(pdf_path, 41)
    merged_0 = clean_table(tables_41[0], 41, 0, pdf_path)
    nights_seats, gbv = split_merged_table(merged_0, split_after_label="Total")
    for row in nights_seats:
        row["label"] = f"Nights and Seats Booked - {row['label']}"
    for row in gbv:
        row["label"] = f"Gross Booking Value - {row['label']}"
    all_rows.extend(nights_seats)
    all_rows.extend(gbv)

    # Revenue by region (page 41, index 1) — unique breakdown, not on page 82
    revenue_by_region = clean_table(tables_41[1], 41, 1, pdf_path)
    for row in revenue_by_region:
        row["label"] = f"Revenue by region - {row['label']}"
    all_rows.extend(revenue_by_region)

    # NOTE: intentionally skipping page 41 table[2] — it's a percentage-annotated
    # duplicate of page 82's income statement, would create ambiguous "Revenue"/
    # "Net income" collisions. Page 82 is the canonical clean source for those.

    return all_rows

if __name__ == "__main__":
    dataset = build_full_table_dataset("NASDAQ_ABNB_2025.pdf")
    print(f"Total rows: {len(dataset)}")
    for row in dataset:
        print(f"  {row['label']}: {row['value']}")