#!/usr/bin/env python3
"""
Budget Estimates 2026 - Full Extraction Pipeline
Extracts all text from Volumes 1-3, parses line items, and builds a SQLite database.
"""

import pdfplumber
import sqlite3
import re
import json
import os
import sys

BASE_DIR = "/Users/alfonsodearmas/Downloads/estimates"
DB_PATH = os.path.join(BASE_DIR, "budget_estimates.db")

VOLUMES = [
    os.path.join(BASE_DIR, "BudgetEstimates_2026_Volume1.pdf"),
    os.path.join(BASE_DIR, "BudgetEstimates_2026_Volume2.pdf"),
    os.path.join(BASE_DIR, "BudgetEstimates_2026_Volume3.pdf"),
]

# Target agencies/sectors
TARGET_KEYWORDS = [
    "GPL", "Guyana Power", "HECI", "Hydroelectric", "hydro",
    "GWI", "Guyana Water", "water",
    "CJIA", "Cheddi Jagan", "GCAA", "Civil Aviation", "aviation", "airstrip", "hinterland airstrip",
    "MARAD", "Maritime", "maritime administration",
    "energy", "electricity", "power generation", "solar", "wind energy",
    "transmission", "distribution", "metering",
]


def create_database():
    """Create the SQLite database with all required tables."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    # Raw pages table - stores full text of every page
    c.execute("""
        CREATE TABLE IF NOT EXISTS raw_pages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            volume INTEGER NOT NULL,
            page_number INTEGER NOT NULL,
            text_content TEXT,
            UNIQUE(volume, page_number)
        )
    """)

    # Structured budget line items
    c.execute("""
        CREATE TABLE IF NOT EXISTS budget_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            volume INTEGER,
            page_number INTEGER,
            agency TEXT,
            programme TEXT,
            programme_number TEXT,
            sub_programme TEXT,
            line_item TEXT,
            description TEXT,
            expenditure_type TEXT,  -- 'current' or 'capital'
            actual_previous_year REAL,
            revised_current_year REAL,
            budget_estimate REAL,
            narrative TEXT,
            raw_line TEXT
        )
    """)

    # Section headers/context tracking
    c.execute("""
        CREATE TABLE IF NOT EXISTS sections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            volume INTEGER,
            page_number INTEGER,
            section_type TEXT,  -- 'agency', 'programme', 'sub_programme', 'chart_of_account'
            title TEXT,
            parent_section_id INTEGER,
            FOREIGN KEY (parent_section_id) REFERENCES sections(id)
        )
    """)

    # Agency documents overlay (for Step 2)
    c.execute("""
        CREATE TABLE IF NOT EXISTS agency_documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agency TEXT,
            document_name TEXT,
            document_path TEXT,
            page_number INTEGER,
            text_content TEXT,
            linked_budget_item_id INTEGER,
            FOREIGN KEY (linked_budget_item_id) REFERENCES budget_items(id)
        )
    """)

    # Full-text search virtual table
    c.execute("""
        CREATE VIRTUAL TABLE IF NOT EXISTS budget_search USING fts5(
            volume, page_number, agency, programme, line_item, description,
            expenditure_type, narrative, raw_text,
            content='',
            tokenize='porter unicode61'
        )
    """)

    conn.commit()
    return conn


def extract_all_pages(conn):
    """Extract text from every page of all 3 volumes."""
    c = conn.cursor()

    for vol_idx, vol_path in enumerate(VOLUMES, 1):
        print(f"\n{'='*60}")
        print(f"Extracting Volume {vol_idx}: {os.path.basename(vol_path)}")
        print(f"{'='*60}")

        pdf = pdfplumber.open(vol_path)
        total_pages = len(pdf.pages)

        for page_num, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""

            # Also try extracting tables
            tables = page.extract_tables() or []
            table_text = ""
            for table in tables:
                for row in table:
                    if row:
                        cleaned = [str(cell).strip() if cell else "" for cell in row]
                        table_text += " | ".join(cleaned) + "\n"

            combined = text
            if table_text:
                combined += "\n[TABLE DATA]\n" + table_text

            c.execute(
                "INSERT OR REPLACE INTO raw_pages (volume, page_number, text_content) VALUES (?, ?, ?)",
                (vol_idx, page_num, combined)
            )

            if page_num % 50 == 0:
                print(f"  Volume {vol_idx}: {page_num}/{total_pages} pages extracted...")
                conn.commit()

        pdf.close()
        conn.commit()
        print(f"  Volume {vol_idx}: COMPLETE - {total_pages} pages extracted")


def parse_budget_items(conn):
    """Parse extracted text to identify budget line items and structure them."""
    c = conn.cursor()

    # Current tracking context
    current_agency = ""
    current_programme = ""
    current_programme_number = ""
    current_sub_programme = ""
    current_expenditure_type = ""

    # Patterns for identifying budget structures
    agency_pattern = re.compile(r"^(?:MINISTRY|AGENCY|DEPARTMENT)\s+(?:OF\s+)?(.+)", re.IGNORECASE)
    programme_pattern = re.compile(r"(?:Programme|PROGRAMME)\s*[:\-]?\s*(\d+)\s*[:\-]?\s*(.+)", re.IGNORECASE)
    sub_programme_pattern = re.compile(r"(?:Sub[\s\-]?Programme|SUB[\s\-]?PROGRAMME)\s*[:\-]?\s*(\d+)\s*[:\-]?\s*(.+)", re.IGNORECASE)

    # Number pattern for budget figures (handles commas, negatives, parentheses)
    number_pattern = re.compile(r'[\d,]+(?:\.\d+)?')

    # Expenditure type detection
    current_exp_pattern = re.compile(r"CURRENT\s+EXPENDITURE|Current\s+Estimates|RECURRENT", re.IGNORECASE)
    capital_exp_pattern = re.compile(r"CAPITAL\s+EXPENDITURE|Capital\s+Estimates|CAPITAL\s+PROGRAMME", re.IGNORECASE)

    rows = c.execute("SELECT volume, page_number, text_content FROM raw_pages ORDER BY volume, page_number").fetchall()

    items_found = 0

    for volume, page_number, text in rows:
        if not text:
            continue

        lines = text.split('\n')

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue

            # Track agency context
            agency_match = agency_pattern.search(stripped)
            if agency_match:
                current_agency = agency_match.group(1).strip()

            # Check for well-known agency names directly
            for kw in ["Guyana Power and Light", "GPL", "Guyana Water Inc", "GWI",
                       "Cheddi Jagan International Airport", "CJIA",
                       "Guyana Civil Aviation Authority", "GCAA",
                       "Maritime Administration Department", "MARAD",
                       "Hinterland Electrification", "HECI",
                       "Ministry of Public Works",
                       "Ministry of Natural Resources",
                       "Ministry of Housing",
                       "Ministry of Agriculture",
                       "Ministry of Amerindian Affairs",
                       "Ministry of Finance",
                       "Ministry of Health",
                       "Ministry of Education",
                       "Ministry of Home Affairs",
                       "Ministry of Public Service",
                       "Ministry of Legal Affairs",
                       "Ministry of Labour",
                       "Ministry of Local Government",
                       "Ministry of Foreign Affairs",
                       "Ministry of Tourism",
                       "Ministry of Culture",
                       "Ministry of Parliamentary Affairs",
                       "Office of the President",
                       "Office of the Prime Minister",
                       "Guyana Defence Force",
                       "Guyana Police Force",
                       "Guyana Fire Service",
                       "Guyana Prison Service",
                       "Guyana Revenue Authority"]:
                if kw.lower() in stripped.lower():
                    if len(kw) > len(current_agency) or current_agency == "":
                        current_agency = kw

            # Track programme context
            prog_match = programme_pattern.search(stripped)
            if prog_match:
                current_programme_number = prog_match.group(1).strip()
                current_programme = prog_match.group(2).strip()

            # Track sub-programme
            sub_match = sub_programme_pattern.search(stripped)
            if sub_match:
                current_sub_programme = sub_match.group(2).strip()

            # Track expenditure type
            if current_exp_pattern.search(stripped):
                current_expenditure_type = "current"
            elif capital_exp_pattern.search(stripped):
                current_expenditure_type = "capital"

            # Try to identify budget line items (lines with numbers that look like allocations)
            numbers = number_pattern.findall(stripped)
            # A budget line typically has 2-4 number columns and some descriptive text
            if len(numbers) >= 2:
                # Extract the text portion (before the numbers)
                text_part = stripped
                for n in numbers:
                    text_part = text_part.replace(n, "", 1)
                text_part = re.sub(r'\s+', ' ', text_part).strip(" |-")

                if len(text_part) > 3:  # Has meaningful description
                    # Parse amounts
                    amounts = []
                    for n in numbers:
                        try:
                            amounts.append(float(n.replace(',', '')))
                        except ValueError:
                            amounts.append(0.0)

                    actual = amounts[0] if len(amounts) > 0 else None
                    revised = amounts[1] if len(amounts) > 1 else None
                    budget = amounts[-1] if amounts else None

                    c.execute("""
                        INSERT INTO budget_items
                        (volume, page_number, agency, programme, programme_number,
                         sub_programme, line_item, description, expenditure_type,
                         actual_previous_year, revised_current_year, budget_estimate,
                         raw_line)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        volume, page_number, current_agency,
                        current_programme, current_programme_number,
                        current_sub_programme, text_part, text_part,
                        current_expenditure_type,
                        actual, revised, budget,
                        stripped
                    ))
                    items_found += 1

    conn.commit()
    print(f"\nTotal budget items extracted: {items_found}")


def build_search_index(conn):
    """Build the FTS5 search index from all extracted data."""
    c = conn.cursor()

    # Clear existing index
    c.execute("DELETE FROM budget_search")

    # Index budget items
    rows = c.execute("""
        SELECT volume, page_number, agency, programme, line_item, description,
               expenditure_type, narrative
        FROM budget_items
    """).fetchall()

    for row in rows:
        c.execute("""
            INSERT INTO budget_search (volume, page_number, agency, programme,
                                       line_item, description, expenditure_type,
                                       narrative, raw_text)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (*row, " ".join(str(x) for x in row if x)))

    # Also index raw pages for full-text search
    raw_rows = c.execute("SELECT volume, page_number, text_content FROM raw_pages").fetchall()
    for vol, pg, text in raw_rows:
        if text:
            c.execute("""
                INSERT INTO budget_search (volume, page_number, agency, programme,
                                           line_item, description, expenditure_type,
                                           narrative, raw_text)
                VALUES (?, ?, '', '', '', '', '', '', ?)
            """, (vol, pg, text))

    conn.commit()
    print(f"Search index built: {len(rows)} budget items + {len(raw_rows)} raw pages indexed")


def print_summary(conn):
    """Print summary statistics."""
    c = conn.cursor()

    total_pages = c.execute("SELECT COUNT(*) FROM raw_pages").fetchone()[0]
    total_items = c.execute("SELECT COUNT(*) FROM budget_items").fetchone()[0]

    print(f"\n{'='*60}")
    print(f"EXTRACTION COMPLETE")
    print(f"{'='*60}")
    print(f"Total pages extracted: {total_pages}")
    print(f"Total budget items parsed: {total_items}")

    print(f"\nItems by volume:")
    for vol in [1, 2, 3]:
        count = c.execute("SELECT COUNT(*) FROM budget_items WHERE volume = ?", (vol,)).fetchone()[0]
        print(f"  Volume {vol}: {count} items")

    print(f"\nItems by expenditure type:")
    for exp in c.execute("SELECT expenditure_type, COUNT(*) FROM budget_items GROUP BY expenditure_type").fetchall():
        print(f"  {exp[0] or 'unclassified'}: {exp[1]} items")

    print(f"\nTop agencies found:")
    for row in c.execute("""
        SELECT agency, COUNT(*) as cnt FROM budget_items
        WHERE agency != '' GROUP BY agency ORDER BY cnt DESC LIMIT 20
    """).fetchall():
        print(f"  {row[0]}: {row[1]} items")


if __name__ == "__main__":
    print("Budget Estimates 2026 - Extraction Pipeline")
    print("=" * 60)

    conn = create_database()

    print("\nStep 1: Extracting all pages from PDFs...")
    extract_all_pages(conn)

    print("\nStep 2: Parsing budget line items...")
    parse_budget_items(conn)

    print("\nStep 3: Building search index...")
    build_search_index(conn)

    print_summary(conn)

    conn.close()
    print(f"\nDatabase saved to: {DB_PATH}")
