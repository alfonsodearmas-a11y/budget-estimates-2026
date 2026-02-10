#!/usr/bin/env python3
"""
Budget Estimates 2026 - Search Tool
====================================
Search across budget line items, capital project profiles, performance indicators,
agency documents, and raw budget pages.

Usage:
    python3 search.py <query>
    python3 search.py GPL
    python3 search.py "hinterland electrification"
    python3 search.py --sector energy
    python3 search.py --agency CJIA
    python3 search.py --programme 342
    python3 search.py --capital
    python3 search.py --page V1p519
"""

import sqlite3
import sys
import os
import re
import textwrap

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "budget_estimates.db")

# ANSI colors
BOLD = "\033[1m"
RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
BLUE = "\033[94m"
MAGENTA = "\033[95m"
CYAN = "\033[96m"
RESET = "\033[0m"
DIM = "\033[2m"

SECTOR_COLORS = {
    "energy": RED,
    "water": BLUE,
    "aviation": CYAN,
    "maritime": GREEN,
}


def fmt_amount(val, unit="G$'000"):
    """Format a monetary amount nicely."""
    if val is None or val == 0:
        return f"{DIM}—{RESET}"
    if unit == "G$M":
        return f"G${val:,.3f}M"
    # Convert from G$'000 to a readable format
    if val >= 1_000_000:
        return f"G${val/1_000_000:,.2f}B"
    elif val >= 1_000:
        return f"G${val/1_000:,.2f}M"
    else:
        return f"G${val:,.0f}K"


def search_budget_allocations(conn, query, sector=None, agency=None, programme=None, exp_type=None):
    """Search curated budget allocation data."""
    c = conn.cursor()
    conditions = []
    params = []

    if sector:
        conditions.append("sector = ?")
        params.append(sector)
    if agency:
        conditions.append("(agency_code = ? OR agency_name LIKE ?)")
        params.extend([agency.upper(), f"%{agency}%"])
    if programme:
        conditions.append("(programme_number = ? OR programme LIKE ?)")
        params.extend([programme, f"%{programme}%"])
    if exp_type:
        conditions.append("expenditure_type = ?")
        params.append(exp_type)
    if query:
        conditions.append("""(
            line_item LIKE ? OR agency_name LIKE ? OR programme LIKE ? OR
            notes LIKE ? OR agency_code LIKE ? OR line_item_code LIKE ?
        )""")
        q = f"%{query}%"
        params.extend([q, q, q, q, q, q])

    where = " AND ".join(conditions) if conditions else "1=1"
    sql = f"""
        SELECT sector, agency_code, agency_name, programme, programme_number,
               line_item, line_item_code, expenditure_type,
               actual_2024, budget_2025, revised_2025, budget_2026,
               unit, source_volume, source_page, notes
        FROM budget_allocations
        WHERE {where}
        ORDER BY sector, programme_number, expenditure_type, line_item
    """

    rows = c.execute(sql, params).fetchall()
    return rows


def search_projects(conn, query, sector=None, agency=None):
    """Search capital project profiles."""
    c = conn.cursor()
    conditions = []
    params = []

    if sector:
        conditions.append("sector = ?")
        params.append(sector)
    if agency:
        conditions.append("(agency_code = ? OR agency_name LIKE ?)")
        params.extend([agency.upper(), f"%{agency}%"])
    if query:
        conditions.append("""(
            project_title LIKE ? OR description LIKE ? OR benefits LIKE ? OR
            agency_name LIKE ? OR executing_agency LIKE ? OR foreign_source LIKE ?
        )""")
        q = f"%{query}%"
        params.extend([q, q, q, q, q, q])

    where = " AND ".join(conditions) if conditions else "1=1"
    sql = f"""
        SELECT ref_number, sector, agency_code, project_title, classification, region,
               status, planned_start, planned_end, description, benefits,
               total_project_cost, spent_before_2026, budget_2026,
               foreign_financing_total, foreign_source, foreign_2026,
               central_govt_total, central_govt_2026, unit, source_page
        FROM capital_project_profiles
        WHERE {where}
        ORDER BY sector, budget_2026 DESC
    """
    return c.execute(sql, params).fetchall()


def search_indicators(conn, query, sector=None, agency=None):
    """Search performance indicators."""
    c = conn.cursor()
    conditions = []
    params = []

    if sector:
        conditions.append("sector = ?")
        params.append(sector)
    if agency:
        conditions.append("(agency_code = ? OR programme LIKE ?)")
        params.extend([agency.upper(), f"%{agency}%"])
    if query:
        conditions.append("(indicator LIKE ? OR programme LIKE ?)")
        q = f"%{query}%"
        params.extend([q, q])

    where = " AND ".join(conditions) if conditions else "1=1"
    sql = f"""
        SELECT sector, programme, programme_number, indicator, target_2025, target_2026,
               source_volume, source_page
        FROM performance_indicators
        WHERE {where}
        ORDER BY sector, programme_number
    """
    return c.execute(sql, params).fetchall()


def search_agency_docs(conn, query, agency=None):
    """Search agency documents."""
    c = conn.cursor()

    # Check if agency_doc_search table exists
    tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]

    if "agency_doc_search" in tables and query:
        try:
            sql = "SELECT agency, document_name, text_content FROM agency_doc_search WHERE agency_doc_search MATCH ? LIMIT 20"
            return c.execute(sql, (query,)).fetchall()
        except:
            pass

    # Fallback to LIKE search on agency_documents
    if "agency_documents" in tables:
        conditions = []
        params = []
        if agency:
            conditions.append("agency = ?")
            params.append(agency.upper())
        if query:
            conditions.append("text_content LIKE ?")
            params.append(f"%{query}%")
        where = " AND ".join(conditions) if conditions else "1=1"
        sql = f"""
            SELECT agency, document_name, SUBSTR(text_content, 1, 300)
            FROM agency_documents
            WHERE {where}
            LIMIT 20
        """
        return c.execute(sql, params).fetchall()
    return []


def search_raw_pages(conn, query, volume=None, page=None):
    """Search raw budget pages."""
    c = conn.cursor()
    conditions = []
    params = []

    if volume and page:
        conditions.append("volume = ? AND page_number = ?")
        params.extend([volume, page])
    elif query:
        conditions.append("text_content LIKE ?")
        params.append(f"%{query}%")
    else:
        return []

    where = " AND ".join(conditions)
    sql = f"""
        SELECT volume, page_number, SUBSTR(text_content, 1, 500)
        FROM raw_pages
        WHERE {where}
        ORDER BY volume, page_number
        LIMIT 15
    """
    return c.execute(sql, params).fetchall()


def search_gpl_loans(conn, query=None):
    """Search GPL outstanding loans."""
    c = conn.cursor()
    if query:
        sql = "SELECT loan_ref, purpose, max_committed_usd, outstanding_usd FROM gpl_loans WHERE loan_ref LIKE ? OR purpose LIKE ?"
        q = f"%{query}%"
        return c.execute(sql, (q, q)).fetchall()
    return c.execute("SELECT loan_ref, purpose, max_committed_usd, outstanding_usd FROM gpl_loans").fetchall()


def print_budget_results(rows):
    """Pretty-print budget allocation results."""
    if not rows:
        return

    print(f"\n{BOLD}{'='*90}{RESET}")
    print(f"{BOLD}  BUDGET ALLOCATIONS{RESET}")
    print(f"{BOLD}{'='*90}{RESET}")

    current_sector = None
    for row in rows:
        (sector, agency_code, agency_name, programme, prog_num, line_item,
         code, exp_type, actual_24, budget_25, revised_25, budget_26,
         unit, vol, page, notes) = row

        color = SECTOR_COLORS.get(sector, "")

        if sector != current_sector:
            current_sector = sector
            print(f"\n  {color}{BOLD}[{sector.upper()}]{RESET}")

        exp_tag = f"{DIM}({exp_type}){RESET}" if exp_type else ""
        code_tag = f" [{code}]" if code else ""

        print(f"  {color}▸{RESET} {BOLD}{line_item}{RESET}{code_tag} {exp_tag}")
        print(f"    {DIM}Agency: {agency_name} | Prog {prog_num} - {programme}{RESET}")
        print(f"    Actual 2024: {fmt_amount(actual_24)}  |  Budget 2025: {fmt_amount(budget_25)}  |  Revised 2025: {fmt_amount(revised_25)}  |  {BOLD}{YELLOW}Budget 2026: {fmt_amount(budget_26)}{RESET}")

        if notes:
            print(f"    {DIM}📝 {notes}{RESET}")
        print(f"    {DIM}Source: V{vol}p{page}{RESET}")
        print()


def print_project_results(rows):
    """Pretty-print capital project profiles."""
    if not rows:
        return

    print(f"\n{BOLD}{'='*90}{RESET}")
    print(f"{BOLD}  CAPITAL PROJECT PROFILES (Volume 3){RESET}")
    print(f"{BOLD}{'='*90}{RESET}")

    for row in rows:
        (ref, sector, agency, title, classification, region, status,
         start, end, desc, benefits, total_cost, spent_before, budget_26,
         foreign_total, foreign_src, foreign_26, cg_total, cg_26, unit, page) = row

        color = SECTOR_COLORS.get(sector, "")
        status_color = GREEN if status == "On-going" else YELLOW

        print(f"\n  {color}{BOLD}Ref #{ref}: {title}{RESET}  [{classification}]")
        print(f"    {DIM}Sector: {sector.upper()} | Agency: {agency} | Region: {region}{RESET}")
        print(f"    Status: {status_color}{status}{RESET}  |  Duration: {start} → {end}")
        print(f"    {desc}")
        print(f"    Benefits: {benefits}")
        print()
        print(f"    {BOLD}Total Project Cost: G${total_cost:,.3f}M{RESET}")
        print(f"    Spent before 2026: G${spent_before:,.3f}M")
        print(f"    {BOLD}{YELLOW}Budget 2026: G${budget_26:,.3f}M{RESET}")
        if foreign_total and foreign_total > 0:
            print(f"    Foreign Financing: G${foreign_total:,.3f}M total ({foreign_src}) | 2026: G${foreign_26:,.3f}M")
        print(f"    Central Govt: G${cg_total:,.3f}M total | 2026: G${cg_26:,.3f}M")
        print(f"    {DIM}Source: V3p{page}{RESET}")


def print_indicator_results(rows):
    """Pretty-print performance indicators."""
    if not rows:
        return

    print(f"\n{BOLD}{'='*90}{RESET}")
    print(f"{BOLD}  PERFORMANCE INDICATORS (Volume 2){RESET}")
    print(f"{BOLD}{'='*90}{RESET}")

    for row in rows:
        (sector, programme, prog_num, indicator, target_25, target_26, vol, page) = row
        color = SECTOR_COLORS.get(sector, "")

        print(f"  {color}▸{RESET} {indicator}")
        print(f"    Target 2025: {target_25}  |  {BOLD}{YELLOW}Target 2026: {target_26}{RESET}")
        print(f"    {DIM}Programme {prog_num} - {programme} | V{vol}p{page}{RESET}")
        print()


def print_doc_results(rows):
    """Pretty-print agency document results."""
    if not rows:
        return

    print(f"\n{BOLD}{'='*90}{RESET}")
    print(f"{BOLD}  AGENCY DOCUMENTS{RESET}")
    print(f"{BOLD}{'='*90}{RESET}")

    for row in rows:
        (agency, doc_name, snippet) = row
        snippet_clean = snippet.strip().replace('\n', ' ')[:200] if snippet else ""
        print(f"\n  {MAGENTA}▸ [{agency}]{RESET} {doc_name}")
        print(f"    {DIM}{snippet_clean}...{RESET}")


def print_raw_results(rows):
    """Pretty-print raw page results."""
    if not rows:
        return

    print(f"\n{BOLD}{'='*90}{RESET}")
    print(f"{BOLD}  RAW BUDGET PAGES{RESET}")
    print(f"{BOLD}{'='*90}{RESET}")

    for row in rows:
        (vol, page, snippet) = row
        snippet_clean = snippet.strip().replace('\n', ' | ')[:250] if snippet else ""
        print(f"\n  {DIM}V{vol}p{page}:{RESET} {snippet_clean}...")


def print_loan_results(rows):
    """Pretty-print GPL loan results."""
    if not rows:
        return

    print(f"\n{BOLD}{'='*90}{RESET}")
    print(f"{BOLD}  GPL OUTSTANDING LOANS{RESET}")
    print(f"{BOLD}{'='*90}{RESET}")

    total_outstanding = 0
    for row in rows:
        (ref, purpose, max_usd, outstanding_usd) = row
        total_outstanding += outstanding_usd or 0
        print(f"  {RED}▸{RESET} {ref}: {purpose}")
        print(f"    Committed: US${max_usd:,.2f}  |  Outstanding: {YELLOW}US${outstanding_usd:,.2f}{RESET}")
    print(f"\n  {BOLD}Total Outstanding: US${total_outstanding:,.2f}{RESET}")


def interactive_mode(conn):
    """Run in interactive mode."""
    print(f"""
{BOLD}{CYAN}╔══════════════════════════════════════════════════════════════╗
║   BUDGET ESTIMATES 2026 — SEARCH TOOL                       ║
║   Energy | Water | Aviation | Maritime                       ║
╚══════════════════════════════════════════════════════════════╝{RESET}

{BOLD}Commands:{RESET}
  <keyword>          — Search everything (e.g. "GPL", "dredging", "airstrip")
  --sector <name>    — Filter by sector (energy/water/aviation/maritime)
  --agency <code>    — Filter by agency (GPL/GWI/CJIA/GCAA/MARAD/HECI)
  --programme <num>  — Filter by programme number (342/343/344/345)
  --capital          — Show capital projects only
  --loans            — Show GPL outstanding loans
  --page V1p519      — View a specific budget page
  --summary          — Show sector summary
  quit / q / exit    — Exit
""")

    while True:
        try:
            user_input = input(f"\n{BOLD}{GREEN}search>{RESET} ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue

        if user_input.lower() in ("quit", "q", "exit"):
            print("Goodbye!")
            break

        # Parse special commands
        query = None
        sector = None
        agency = None
        programme = None
        exp_type = None
        show_loans = False
        show_summary = False
        view_page = None

        parts = user_input.split()
        i = 0
        query_parts = []
        while i < len(parts):
            if parts[i] == "--sector" and i + 1 < len(parts):
                sector = parts[i + 1].lower()
                i += 2
            elif parts[i] == "--agency" and i + 1 < len(parts):
                agency = parts[i + 1]
                i += 2
            elif parts[i] == "--programme" and i + 1 < len(parts):
                programme = parts[i + 1]
                i += 2
            elif parts[i] == "--capital":
                exp_type = "capital"
                i += 1
            elif parts[i] == "--loans":
                show_loans = True
                i += 1
            elif parts[i] == "--summary":
                show_summary = True
                i += 1
            elif parts[i] == "--page" and i + 1 < len(parts):
                view_page = parts[i + 1]
                i += 2
            else:
                query_parts.append(parts[i])
                i += 1

        if query_parts:
            query = " ".join(query_parts)

        # Handle special commands
        if show_loans:
            rows = search_gpl_loans(conn, query)
            print_loan_results(rows)
            continue

        if show_summary:
            print_sector_summary(conn)
            continue

        if view_page:
            m = re.match(r'V(\d+)p(\d+)', view_page)
            if m:
                vol, pg = int(m.group(1)), int(m.group(2))
                rows = search_raw_pages(conn, None, vol, pg)
                if rows:
                    print(f"\n{BOLD}VOLUME {vol}, PAGE {pg}{RESET}")
                    print("=" * 80)
                    full_row = conn.cursor().execute(
                        "SELECT text_content FROM raw_pages WHERE volume=? AND page_number=?",
                        (vol, pg)
                    ).fetchone()
                    if full_row:
                        print(full_row[0])
                else:
                    print(f"Page V{vol}p{pg} not found.")
            else:
                print("Format: --page V1p519")
            continue

        # Auto-detect agency codes
        if query and not agency:
            upper_q = query.upper()
            for code in ["GPL", "GWI", "CJIA", "GCAA", "MARAD", "HECI"]:
                if upper_q == code:
                    agency = code
                    query = None
                    break

        # Run all searches
        found = False

        # Budget allocations
        budget_rows = search_budget_allocations(conn, query, sector, agency, programme, exp_type)
        if budget_rows:
            print_budget_results(budget_rows)
            found = True

        # Capital projects
        proj_rows = search_projects(conn, query, sector, agency)
        if proj_rows:
            print_project_results(proj_rows)
            found = True

        # Performance indicators
        ind_rows = search_indicators(conn, query, sector, agency)
        if ind_rows:
            print_indicator_results(ind_rows)
            found = True

        # Agency documents
        doc_rows = search_agency_docs(conn, query, agency)
        if doc_rows:
            print_doc_results(doc_rows)
            found = True

        # If specific agency was searched, also show loans for GPL
        if agency and agency.upper() == "GPL":
            loan_rows = search_gpl_loans(conn)
            if loan_rows:
                print_loan_results(loan_rows)
                found = True

        # If nothing found in curated data, search raw pages
        if not found and query:
            raw_rows = search_raw_pages(conn, query)
            if raw_rows:
                print_raw_results(raw_rows)
                found = True
            else:
                print(f"\n  {DIM}No results found for '{query}'{RESET}")

        # Result count
        total = len(budget_rows) + len(proj_rows) + len(ind_rows) + len(doc_rows)
        if found:
            print(f"\n{DIM}  Found: {len(budget_rows)} budget items, {len(proj_rows)} projects, {len(ind_rows)} indicators, {len(doc_rows)} documents{RESET}")


def print_sector_summary(conn):
    """Print a comprehensive sector summary."""
    c = conn.cursor()

    print(f"\n{BOLD}{'='*90}{RESET}")
    print(f"{BOLD}  MINISTRY OF PUBLIC UTILITIES AND AVIATION (Agency 34) — 2026 BUDGET SUMMARY{RESET}")
    print(f"{BOLD}{'='*90}{RESET}")

    sectors = [
        ("energy", "342", "ELECTRICITY SERVICES", RED),
        ("water", "343", "WATER SERVICES", BLUE),
        ("aviation", "344", "AVIATION", CYAN),
        ("maritime", "345", "MARITIME ADMINISTRATION", GREEN),
    ]

    grand_total = 0

    for sector, prog_num, label, color in sectors:
        total_row = c.execute("""
            SELECT budget_2026 FROM budget_allocations
            WHERE sector=? AND expenditure_type='total'
            AND programme_number=?
        """, (sector, prog_num)).fetchone()

        current_row = c.execute("""
            SELECT budget_2026 FROM budget_allocations
            WHERE sector=? AND expenditure_type='current'
            AND programme_number=?
        """, (sector, prog_num)).fetchone()

        capital_row = c.execute("""
            SELECT budget_2026 FROM budget_allocations
            WHERE sector=? AND expenditure_type='capital'
            AND programme_number=?
        """, (sector, prog_num)).fetchone()

        total = total_row[0] if total_row else 0
        current = current_row[0] if current_row else 0
        capital = capital_row[0] if capital_row else 0
        grand_total += total

        print(f"\n  {color}{BOLD}Programme {prog_num} — {label}{RESET}")
        print(f"    Total:   {BOLD}{fmt_amount(total):>15s}{RESET}")
        print(f"    Current: {fmt_amount(current):>15s}")
        print(f"    Capital: {fmt_amount(capital):>15s}")

        # Top items
        items = c.execute("""
            SELECT line_item, budget_2026, expenditure_type FROM budget_allocations
            WHERE sector=? AND programme_number=?
            AND expenditure_type NOT IN ('total')
            AND budget_2026 > 0
            ORDER BY budget_2026 DESC LIMIT 5
        """, (sector, prog_num)).fetchall()

        if items:
            print(f"    {DIM}Top allocations:{RESET}")
            for item_name, amount, exp in items:
                print(f"      {color}▸{RESET} {item_name}: {fmt_amount(amount)} ({exp})")

    print(f"\n  {BOLD}{'─'*60}{RESET}")
    print(f"  {BOLD}GRAND TOTAL Agency 34: {YELLOW}{fmt_amount(grand_total)}{RESET}")

    # Also show OPM energy items
    opm_total = c.execute("""
        SELECT SUM(budget_2026) FROM budget_allocations
        WHERE ministry_code='02' AND budget_2026 > 0
    """).fetchone()[0] or 0

    if opm_total:
        print(f"\n  {DIM}Plus Office of PM (Energy/023): {fmt_amount(opm_total)}{RESET}")

    # Plus Public Works maritime items
    mpw_total = c.execute("""
        SELECT SUM(budget_2026) FROM budget_allocations
        WHERE sector='maritime' AND ministry_code='31' AND budget_2026 > 0
    """).fetchone()[0] or 0

    if mpw_total:
        print(f"  {DIM}Plus Ministry of Public Works (Maritime): {fmt_amount(mpw_total)}{RESET}")


def main():
    conn = sqlite3.connect(DB_PATH)

    if len(sys.argv) > 1:
        # Command-line mode
        args = " ".join(sys.argv[1:])

        if args.startswith("--"):
            # Parse flags and run single search
            parts = args.split()
            if parts[0] == "--summary":
                print_sector_summary(conn)
            elif parts[0] == "--loans":
                rows = search_gpl_loans(conn, parts[1] if len(parts) > 1 else None)
                print_loan_results(rows)
            elif parts[0] == "--page" and len(parts) > 1:
                m = re.match(r'V(\d+)p(\d+)', parts[1])
                if m:
                    vol, pg = int(m.group(1)), int(m.group(2))
                    full_row = conn.cursor().execute(
                        "SELECT text_content FROM raw_pages WHERE volume=? AND page_number=?",
                        (vol, pg)
                    ).fetchone()
                    if full_row:
                        print(f"\nVOLUME {vol}, PAGE {pg}")
                        print("=" * 80)
                        print(full_row[0])
            else:
                # Pass through to interactive search logic
                interactive_mode(conn)
        else:
            # Simple keyword search
            query = args
            agency = None
            upper_q = query.upper()
            for code in ["GPL", "GWI", "CJIA", "GCAA", "MARAD", "HECI"]:
                if upper_q == code:
                    agency = code
                    query = None
                    break

            budget_rows = search_budget_allocations(conn, query, agency=agency)
            print_budget_results(budget_rows)

            proj_rows = search_projects(conn, query, agency=agency)
            print_project_results(proj_rows)

            ind_rows = search_indicators(conn, query)
            print_indicator_results(ind_rows)

            doc_rows = search_agency_docs(conn, query, agency)
            if doc_rows:
                print_doc_results(doc_rows)

            if agency and agency.upper() == "GPL":
                print_loan_results(search_gpl_loans(conn))

            if not (budget_rows or proj_rows or ind_rows or doc_rows):
                raw_rows = search_raw_pages(conn, query or agency)
                if raw_rows:
                    print_raw_results(raw_rows)
                else:
                    print(f"No results found for '{args}'")
    else:
        interactive_mode(conn)

    conn.close()


if __name__ == "__main__":
    main()
