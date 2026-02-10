#!/usr/bin/env python3
"""
Budget Estimates 2026 — Web Search UI
Run: python3 app.py
Opens: http://localhost:8000
"""

import sqlite3
import os
import json
import webbrowser
import threading
from pathlib import Path
from fastapi import FastAPI, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
import anthropic
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"), override=True)

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "budget_estimates.db")
TEMPLATE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")

app = FastAPI(title="Budget Estimates 2026")

# Anthropic client — initialized lazily
_anthropic_client = None

def get_anthropic():
    global _anthropic_client
    if _anthropic_client is None:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY not set in .env file")
        _anthropic_client = anthropic.Anthropic(api_key=api_key)
    return _anthropic_client


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def fmt_amount(val):
    """Format G$'000 to readable string."""
    if val is None or val == 0:
        return "—"
    sign = "-" if val < 0 else ""
    v = abs(val)
    if v >= 1_000_000:
        return f"{sign}G${v/1_000_000:,.2f}B"
    elif v >= 1_000:
        return f"{sign}G${v/1_000:,.2f}M"
    else:
        return f"{sign}G${v:,.0f}K"


# ──────────────────────────────────────────────────────────────
# DOCUMENT-TO-BUDGET LINKAGE MAP
# Maps (agency_code, line_item substring) → list of document name patterns
# ──────────────────────────────────────────────────────────────

DOCUMENT_LINKS = {
    "GPL": {
        "Capital Expenditure": [
            {"doc": "GPL Capital Expenditure Justification- Budget 2026.pdf",
             "label": "Capex Justification: 17+ rollover projects with contractors, costs & scope",
             "tag": "capex-detail"},
            {"doc": "GPL Capital Expenditure 2026 Details.pdf",
             "label": "Capex Details: Procurement table with tender status",
             "tag": "capex-procurement"},
            {"doc": "Justification for L1 and L3.pdf",
             "label": "L1/L3 Justification: 69kV transmission upgrades, Kingston-Sophia, East Bank",
             "tag": "l1-l3"},
        ],
        "Subsidy": [
            {"doc": "GPL Budget 2026 Revised.pdf",
             "label": "GPL Budget 2026: P&L, cash flow, generation plan, employment costs",
             "tag": "budget-revised"},
            {"doc": "Justification for L1 and L3.pdf",
             "label": "Strategic Overview: Infrastructure expansion & expected outcomes",
             "tag": "l1-l3"},
            {"doc": "GPL - Financial Summarizes Years 2014 to 2025 (Act) and Budget for Year2026.pdf",
             "label": "Financial History: Revenue/cost trends 2014-2025",
             "tag": "financial-history"},
            {"doc": "GPL Unit Cost Analysis 2024-2025.pdf",
             "label": "Unit Cost Analysis: Generation cost benchmarking",
             "tag": "unit-costs"},
        ],
        "_general": [
            {"doc": "GPL Budget 2026 Revised.pdf",
             "label": "GPL Full Budget 2026: Financial statements & projections",
             "tag": "budget-revised"},
        ],
    },
    "GWI": {
        "Water Supply Improvement": [
            {"doc": "GWI_Projects_Critical_Analysis_Feb2026.docx",
             "label": "Projects Critical Analysis: WSIP status, risk assessment, expenditure tracking",
             "tag": "critical-analysis"},
            {"doc": "GOG Budget Proposal Submission 2026 V9.xlsx",
             "label": "Capital Budget Proposal: Summary + IDB/CDB foreign-funded project breakdowns",
             "tag": "budget-proposal"},
        ],
        "Coastal Water": [
            {"doc": "GWI_Projects_Critical_Analysis_Feb2026.docx",
             "label": "Projects Critical Analysis: WTP status, Bachelor's Adventure, transmission",
             "tag": "critical-analysis"},
            {"doc": "GOG Budget Proposal Submission 2026 V9.xlsx",
             "label": "Capital Budget Proposal: G$15B coastal programme — Hope WTP, NRW, transmission mains",
             "tag": "budget-proposal"},
        ],
        "Urban Sewerage": [
            {"doc": "GWI_Projects_Critical_Analysis_Feb2026.docx",
             "label": "Projects Critical Analysis: Urban sewerage project status",
             "tag": "critical-analysis"},
            {"doc": "GOG Budget Proposal Submission 2026 V9.xlsx",
             "label": "Capital Budget Proposal: G$9B urban programme — wells, meters, Shelter Belt, head office",
             "tag": "budget-proposal"},
        ],
        "Hinterland Water": [
            {"doc": "GWI_Projects_Critical_Analysis_Feb2026.docx",
             "label": "Projects Critical Analysis: Hinterland water supply status",
             "tag": "critical-analysis"},
            {"doc": "GOG Budget Proposal Submission 2026 V9.xlsx",
             "label": "Capital Budget Proposal: G$4.7B hinterland — PV systems, well drilling, regional rehab",
             "tag": "budget-proposal"},
        ],
        "Subsidy": [
            {"doc": "GWI- Budget 2026 queries .docx",
             "label": "Budget Queries: Employment costs breakdown, field materials, work programme",
             "tag": "budget-queries"},
        ],
        "Capital": [
            {"doc": "GOG Budget Proposal Submission 2026 V9.xlsx",
             "label": "Capital Budget Proposal: Full G$40B programme — local + IDB/JICA/CDB foreign funded",
             "tag": "budget-proposal"},
        ],
        "_general": [
            {"doc": "GWI December 2025 Management Report.docx",
             "label": "Management Report Dec 2025: Tariff revenue, asset valuations, G$94.3B net assets",
             "tag": "mgmt-report"},
            {"doc": "GWI_Projects_Critical_Analysis_Feb2026.docx",
             "label": "Projects Critical Analysis: Full capital programme performance review",
             "tag": "critical-analysis"},
            {"doc": "GOG Budget Proposal Submission 2026 V9.xlsx",
             "label": "GOG Capital Budget Proposal 2026: Project-by-project breakdowns all water programmes",
             "tag": "budget-proposal"},
        ],
    },
    "CJIA": {
        "CJIA Corporation": [
            {"doc": "CJIA_Capital_Projects_Brief_Jan2026.docx",
             "label": "Capital Projects Brief: 5 projects — Commercial Bldg, Admin Bldg, Terminal, Solar, Runway",
             "tag": "projects-brief"},
            {"doc": "New Administrative Building Project Status-January 2026.pdf",
             "label": "Admin Building Status: Floor-by-floor completion %, contractor performance",
             "tag": "admin-bldg"},
            {"doc": "New Terminal Building Project Status-January 2026.pdf",
             "label": "Terminal Building Status: Design phase, Santander/UKEF funding",
             "tag": "terminal-bldg"},
        ],
        "Capital": [
            {"doc": "CJIA_Capital_Projects_Brief_Jan2026.docx",
             "label": "Capital Projects Brief: Portfolio overview, cost overruns, action items",
             "tag": "projects-brief"},
        ],
        "_general": [
            {"doc": "CJIA_Capital_Projects_Brief_Jan2026.docx",
             "label": "Capital Projects Executive Brief — Jan 2026",
             "tag": "projects-brief"},
        ],
    },
    "HECI": {
        "Hinterland Electrification": [
            {"doc": "HECI Strategic Plan 2026-2030.pptx",
             "label": "Strategic Plan 2026-2030: Community targets, satellite companies, solar expansion",
             "tag": "strategic-plan"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Hinterland Utilities Brief: 7 companies — staff, consumers, tariffs, capacity, financials",
             "tag": "utilities-brief"},
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "Subsidy Allocations 2026: G$7.5B across 7 power companies + KUI + HECI admin",
             "tag": "subsidy-table"},
        ],
        "Subsidy": [
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "Subsidy Allocations: Company-by-company breakdown — LINMINE G$4.8B, Lethem G$662M, KUI G$999M",
             "tag": "subsidy-table"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Hinterland Utilities Brief: Operational context for each subsidy recipient",
             "tag": "utilities-brief"},
            {"doc": "HECI Strategic Plan 2026-2030.pptx",
             "label": "Strategic Plan: Mission, performance indicators, budget context",
             "tag": "strategic-plan"},
            {"doc": "HECI - Appendix T - 2026 & 2025.xlsx",
             "label": "HECI Appendix T: G$95M admin budget — employment G$72M, recurrent G$23M",
             "tag": "appendix-t"},
        ],
        "Capital": [
            {"doc": "HECI Strategic Plan 2026-2030.pptx",
             "label": "Strategic Plan: Capital programme scope — 8 satellite companies",
             "tag": "strategic-plan"},
        ],
        "Employment": [
            {"doc": "HECI - Appendix T - 2026 & 2025.xlsx",
             "label": "HECI Appendix T: Employment costs G$72M (9 contracted staff), recurrent charges",
             "tag": "appendix-t"},
        ],
        "_general": [
            {"doc": "HECI Strategic Plan 2026-2030.pptx",
             "label": "HECI Strategic Plan 2026-2030: Full presentation",
             "tag": "strategic-plan"},
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "2026 Subsidy Allocations: All 9 companies under HECI — G$7.5B total",
             "tag": "subsidy-table"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Brief on Hinterland Utilities: Operational profiles for all 7 power companies + KUI",
             "tag": "utilities-brief"},
            {"doc": "HECI - Appendix T - 2026 & 2025.xlsx",
             "label": "HECI Appendix T: Statutory body financial summary 2025/2026",
             "tag": "appendix-t"},
        ],
    },
    "KUI": {
        "Subsidy": [
            {"doc": "KUI - Appendix T - 2026 & 2025.xlsx",
             "label": "KUI Appendix T: G$999M budget — fuel G$426M, employment G$339M, 119 staff",
             "tag": "appendix-t"},
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "Subsidy Allocations: KUI G$998.9M for fuel & admin costs",
             "tag": "subsidy-table"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Utilities Brief: KUI — 1,266 consumers, 893kW peak, electricity + water + sanitation",
             "tag": "utilities-brief"},
        ],
        "Employment": [
            {"doc": "KUI - Appendix T - 2026 & 2025.xlsx",
             "label": "KUI Appendix T: Employment G$339M — wages G$224M, overhead G$115M, 119 contracted staff",
             "tag": "appendix-t"},
        ],
        "Capital": [
            {"doc": "KUI - Appendix T - 2026 & 2025.xlsx",
             "label": "KUI Appendix T: Full financial summary — revenue, expenditure breakdown",
             "tag": "appendix-t"},
        ],
        "_general": [
            {"doc": "KUI - Appendix T - 2026 & 2025.xlsx",
             "label": "KUI Appendix T: Statutory body financial summary 2025/2026 — G$999M budget",
             "tag": "appendix-t"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Utilities Brief: Kwakwani Utilities — electricity, water & sanitation for 1,266 consumers",
             "tag": "utilities-brief"},
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "2026 Subsidy Table: KUI allocation G$998.9M",
             "tag": "subsidy-table"},
        ],
    },
    "LINMINE": {
        "Subsidy": [
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "Subsidy Allocations: LINMINE G$4.81B — largest hinterland fuel subvention",
             "tag": "subsidy-table"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Utilities Brief: LINMINE — 13,699 consumers, 14.1MW peak, 70 staff, BOSAI PPA",
             "tag": "utilities-brief"},
        ],
        "_general": [
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "2026 Subsidy Table: LINMINE G$4.81B fuel subvention",
             "tag": "subsidy-table"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Utilities Brief: Linden Electricity — 13,699 consumers, power via BOSAI PPA",
             "tag": "utilities-brief"},
        ],
    },
    "LPC": {
        "_general": [
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "2026 Subsidy Table: Lethem Power G$662.5M fuel subvention",
             "tag": "subsidy-table"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Utilities Brief: Lethem Power — 1,891 consumers, 2,520kW peak, 101 staff",
             "tag": "utilities-brief"},
        ],
    },
    "MABARUMA": {
        "_general": [
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "2026 Subsidy Table: Mabaruma Power G$545M fuel subvention (+139%)",
             "tag": "subsidy-table"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Utilities Brief: Mabaruma Power — 1,364 consumers, 1,062kW peak, 17 staff",
             "tag": "utilities-brief"},
        ],
    },
    "MAHDIA": {
        "_general": [
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "2026 Subsidy Table: Mahdia Power G$158.6M fuel subvention",
             "tag": "subsidy-table"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Utilities Brief: Mahdia Power — 823 consumers, 630kW peak, 31 staff",
             "tag": "utilities-brief"},
        ],
    },
    "PKAITUMA": {
        "_general": [
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "2026 Subsidy Table: Port Kaituma Power G$105.3M fuel subvention",
             "tag": "subsidy-table"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Utilities Brief: Port Kaituma Power — 1,070 consumers, 762kW peak, 23 staff",
             "tag": "utilities-brief"},
        ],
    },
    "MRIDGE": {
        "_general": [
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "2026 Subsidy Table: Matthew's Ridge Power G$75M fuel subvention (+53%)",
             "tag": "subsidy-table"},
            {"doc": "BRIEF ON HINTERLAND UTILITIES-1.docx",
             "label": "Utilities Brief: Matthew's Ridge Power — 172 consumers, 165kW peak, 6 staff",
             "tag": "utilities-brief"},
        ],
    },
    "MORUCA": {
        "_general": [
            {"doc": "All Companies - Subsidy for2026.xls",
             "label": "2026 Subsidy Table: Moruca Power G$60M fuel subvention (+150%)",
             "tag": "subsidy-table"},
        ],
    },
    "MARAD": {
        "Dredging": [
            {"doc": "DG MARAD BUDGET BRIEF FOR MINISTER.docx",
             "label": "DG Budget Brief: Vessel traffic +67%, port development, dredging programme",
             "tag": "dg-brief"},
            {"doc": "BUDGET 2026- Write Current Budget with edits-3.docx",
             "label": "Current Budget Write-Up: MARAD overview, capital grants, infrastructure maintenance",
             "tag": "budget-writeup"},
        ],
        "Navigational": [
            {"doc": "DG MARAD BUDGET BRIEF FOR MINISTER.docx",
             "label": "DG Budget Brief: G$800M for concrete leading beacons & vessel traffic service",
             "tag": "dg-brief"},
            {"doc": "BUDGET 2026- Write Current Budget with edits-3.docx",
             "label": "Current Budget Write-Up: Capital revenue from Central Govt for project execution",
             "tag": "budget-writeup"},
        ],
        "Employment": [
            {"doc": "BUDGET 2026- Write Current Budget with edits-3.docx",
             "label": "Current Budget Write-Up: Employment costs, training, education subventions",
             "tag": "budget-writeup"},
        ],
        "Revenue": [
            {"doc": "BUDGET 2026- Write Current Budget with edits-3.docx",
             "label": "Current Budget Write-Up: Revenue from fees, dues, charges & admin services",
             "tag": "budget-writeup"},
            {"doc": "DG MARAD BUDGET BRIEF FOR MINISTER.docx",
             "label": "DG Budget Brief: Marine traffic growth, port construction applications",
             "tag": "dg-brief"},
        ],
        "Capital": [
            {"doc": "DG MARAD BUDGET BRIEF FOR MINISTER.docx",
             "label": "DG Budget Brief: Capital programme — dredging, beacons, vessel traffic service",
             "tag": "dg-brief"},
            {"doc": "BUDGET 2026- Write Current Budget with edits-3.docx",
             "label": "Current Budget Write-Up: Capital grants from Central Govt, infrastructure maintenance",
             "tag": "budget-writeup"},
        ],
        "Maintenance": [
            {"doc": "BUDGET 2026- Write Current Budget with edits-3.docx",
             "label": "Current Budget Write-Up: Aged vessel repairs, maintenance costs from current revenue",
             "tag": "budget-writeup"},
        ],
        "_general": [
            {"doc": "DG MARAD BUDGET BRIEF FOR MINISTER.docx",
             "label": "DG MARAD Budget Brief for Minister — Feb 2026",
             "tag": "dg-brief"},
            {"doc": "BUDGET 2026- Write Current Budget with edits-3.docx",
             "label": "MARAD Current Budget Write-Up: Overview, revenue, expenditure projections 2026",
             "tag": "budget-writeup"},
        ],
    },
}


def get_linked_docs(agency_code, line_item):
    """Return list of linked documents for a given budget line item."""
    agency_links = DOCUMENT_LINKS.get(agency_code, {})
    matched = []
    seen_docs = set()

    # Check each pattern against the line item
    for pattern, docs in agency_links.items():
        if pattern == "_general":
            continue
        if pattern.lower() in (line_item or "").lower():
            for d in docs:
                if d["doc"] not in seen_docs:
                    matched.append(d)
                    seen_docs.add(d["doc"])

    # If no specific match, use _general
    if not matched and "_general" in agency_links:
        for d in agency_links["_general"]:
            if d["doc"] not in seen_docs:
                matched.append(d)
                seen_docs.add(d["doc"])

    return matched


# ──────────────────────────────────────────────────────────────
# API ENDPOINTS
# ──────────────────────────────────────────────────────────────

@app.get("/api/search")
def search(
    q: str = Query(default="", description="Search keyword"),
    sector: str = Query(default="", description="Filter by sector"),
    agency: str = Query(default="", description="Filter by agency code"),
    programme: str = Query(default="", description="Filter by programme number"),
):
    conn = get_db()
    results = {
        "allocations": [],
        "projects": [],
        "indicators": [],
        "documents": [],
        "loans": [],
        "raw_pages": [],
    }

    # ── Budget Allocations ──
    conditions, params = [], []
    if sector:
        conditions.append("sector = ?")
        params.append(sector)
    if agency:
        conditions.append("(agency_code = ? OR agency_name LIKE ?)")
        params.extend([agency.upper(), f"%{agency}%"])
    if programme:
        conditions.append("(programme_number = ? OR programme LIKE ?)")
        params.extend([programme, f"%{programme}%"])
    if q:
        conditions.append("""(
            line_item LIKE ? OR agency_name LIKE ? OR programme LIKE ? OR
            notes LIKE ? OR agency_code LIKE ? OR line_item_code LIKE ?
        )""")
        qp = f"%{q}%"
        params.extend([qp, qp, qp, qp, qp, qp])

    where = " AND ".join(conditions) if conditions else "1=1"
    rows = conn.execute(f"""
        SELECT sector, agency_code, agency_name, programme, programme_number,
               line_item, line_item_code, expenditure_type,
               actual_2024, budget_2025, revised_2025, budget_2026,
               unit, source_volume, source_page, notes
        FROM budget_allocations WHERE {where}
        ORDER BY sector, programme_number, expenditure_type, budget_2026 DESC
    """, params).fetchall()

    for r in rows:
        results["allocations"].append({
            "sector": r["sector"],
            "agency_code": r["agency_code"],
            "agency_name": r["agency_name"],
            "programme": r["programme"],
            "programme_number": r["programme_number"],
            "line_item": r["line_item"],
            "line_item_code": r["line_item_code"],
            "expenditure_type": r["expenditure_type"],
            "actual_2024": r["actual_2024"],
            "budget_2025": r["budget_2025"],
            "revised_2025": r["revised_2025"],
            "budget_2026": r["budget_2026"],
            "actual_2024_fmt": fmt_amount(r["actual_2024"]),
            "budget_2025_fmt": fmt_amount(r["budget_2025"]),
            "revised_2025_fmt": fmt_amount(r["revised_2025"]),
            "budget_2026_fmt": fmt_amount(r["budget_2026"]),
            "source": f"V{r['source_volume']}p{r['source_page']}",
            "notes": r["notes"],
        })

    # ── Capital Projects ──
    conditions2, params2 = [], []
    if sector:
        conditions2.append("sector = ?")
        params2.append(sector)
    if agency:
        conditions2.append("(agency_code = ? OR agency_name LIKE ?)")
        params2.extend([agency.upper(), f"%{agency}%"])
    if q:
        conditions2.append("""(
            project_title LIKE ? OR description LIKE ? OR benefits LIKE ? OR
            agency_name LIKE ? OR foreign_source LIKE ?
        )""")
        qp = f"%{q}%"
        params2.extend([qp, qp, qp, qp, qp])

    where2 = " AND ".join(conditions2) if conditions2 else "1=1"
    rows2 = conn.execute(f"""
        SELECT * FROM capital_project_profiles WHERE {where2}
        ORDER BY sector, budget_2026 DESC
    """, params2).fetchall()

    for r in rows2:
        results["projects"].append({
            "ref_number": r["ref_number"],
            "sector": r["sector"],
            "agency_code": r["agency_code"],
            "project_title": r["project_title"],
            "classification": r["classification"],
            "region": r["region"],
            "executing_agency": r["executing_agency"],
            "status": r["status"],
            "planned_start": r["planned_start"],
            "planned_end": r["planned_end"],
            "description": r["description"],
            "benefits": r["benefits"],
            "total_project_cost": r["total_project_cost"],
            "spent_before_2026": r["spent_before_2026"],
            "budget_2026": r["budget_2026"],
            "foreign_financing_total": r["foreign_financing_total"],
            "foreign_source": r["foreign_source"],
            "foreign_2026": r["foreign_2026"],
            "central_govt_total": r["central_govt_total"],
            "central_govt_2026": r["central_govt_2026"],
            "source_page": r["source_page"],
        })

    # ── Performance Indicators ──
    conditions3, params3 = [], []
    if sector:
        conditions3.append("sector = ?")
        params3.append(sector)
    if agency:
        conditions3.append("(agency_code = ? OR programme LIKE ?)")
        params3.extend([agency.upper(), f"%{agency}%"])
    if q:
        conditions3.append("(indicator LIKE ? OR programme LIKE ?)")
        qp = f"%{q}%"
        params3.extend([qp, qp])

    where3 = " AND ".join(conditions3) if conditions3 else "1=1"
    rows3 = conn.execute(f"""
        SELECT * FROM performance_indicators WHERE {where3}
        ORDER BY sector, programme_number
    """, params3).fetchall()

    for r in rows3:
        results["indicators"].append({
            "sector": r["sector"],
            "programme": r["programme"],
            "programme_number": r["programme_number"],
            "indicator": r["indicator"],
            "target_2025": r["target_2025"],
            "target_2026": r["target_2026"],
            "source": f"V{r['source_volume']}p{r['source_page']}",
        })

    # ── Agency Documents ──
    try:
        doc_conds, doc_params = [], []
        if agency:
            doc_conds.append("agency = ?")
            doc_params.append(agency.upper())
        if q:
            doc_conds.append("text_content LIKE ?")
            doc_params.append(f"%{q}%")

        # Always search docs if there's a query (not just when agency is specified)
        if doc_conds:
            doc_where = " AND ".join(doc_conds)
            rows4 = conn.execute(f"""
                SELECT agency, document_name, SUBSTR(text_content, 1, 400) as snippet
                FROM agency_documents WHERE {doc_where} LIMIT 20
            """, doc_params).fetchall()

            for r in rows4:
                results["documents"].append({
                    "agency": r["agency"],
                    "document_name": r["document_name"],
                    "snippet": r["snippet"],
                })
    except Exception:
        pass

    # ── GPL Loans (if relevant) ──
    if (agency and agency.upper() == "GPL") or (q and "loan" in q.lower()) or (q and "gpl" in q.lower()):
        loan_conds, loan_params = [], []
        if q and q.lower() != "gpl":
            loan_conds.append("(loan_ref LIKE ? OR purpose LIKE ?)")
            loan_params.extend([f"%{q}%", f"%{q}%"])

        loan_where = " AND ".join(loan_conds) if loan_conds else "1=1"
        rows5 = conn.execute(f"""
            SELECT * FROM gpl_loans WHERE {loan_where}
        """, loan_params).fetchall()

        for r in rows5:
            results["loans"].append({
                "loan_ref": r["loan_ref"],
                "purpose": r["purpose"],
                "max_committed_usd": r["max_committed_usd"],
                "outstanding_usd": r["outstanding_usd"],
            })

    # ── Raw pages fallback ──
    if not any(results[k] for k in ["allocations", "projects", "indicators"]) and q:
        rows6 = conn.execute("""
            SELECT volume, page_number, SUBSTR(text_content, 1, 300) as snippet
            FROM raw_pages WHERE text_content LIKE ? LIMIT 10
        """, (f"%{q}%",)).fetchall()

        for r in rows6:
            results["raw_pages"].append({
                "volume": r["volume"],
                "page": r["page_number"],
                "snippet": r["snippet"],
            })

    conn.close()

    total = sum(len(results[k]) for k in results)
    results["total_results"] = total
    return results


@app.get("/api/summary")
def summary():
    conn = get_db()
    sectors = []

    for sector, prog_num, label, color in [
        ("energy", "342", "Electricity Services", "#ef4444"),
        ("water", "343", "Water Services", "#3b82f6"),
        ("aviation", "344", "Aviation", "#06b6d4"),
        ("maritime", "345", "Maritime Administration", "#22c55e"),
    ]:
        total_row = conn.execute(
            "SELECT budget_2026 FROM budget_allocations WHERE sector=? AND expenditure_type='total' AND programme_number=?",
            (sector, prog_num)
        ).fetchone()
        current_row = conn.execute(
            "SELECT budget_2026 FROM budget_allocations WHERE sector=? AND expenditure_type='current' AND programme_number=?",
            (sector, prog_num)
        ).fetchone()
        capital_row = conn.execute(
            "SELECT budget_2026 FROM budget_allocations WHERE sector=? AND expenditure_type='capital' AND programme_number=?",
            (sector, prog_num)
        ).fetchone()

        total = total_row["budget_2026"] if total_row else 0
        current = current_row["budget_2026"] if current_row else 0
        capital = capital_row["budget_2026"] if capital_row else 0

        # Top items
        items = conn.execute("""
            SELECT line_item, budget_2026, expenditure_type, agency_code FROM budget_allocations
            WHERE sector=? AND programme_number=?
            AND expenditure_type NOT IN ('total')
            AND budget_2026 > 0
            ORDER BY budget_2026 DESC LIMIT 5
        """, (sector, prog_num)).fetchall()

        top_items = [{"line_item": i["line_item"], "budget_2026": i["budget_2026"],
                      "budget_2026_fmt": fmt_amount(i["budget_2026"]),
                      "type": i["expenditure_type"], "agency": i["agency_code"]} for i in items]

        sectors.append({
            "sector": sector,
            "programme_number": prog_num,
            "label": label,
            "color": color,
            "total": total,
            "total_fmt": fmt_amount(total),
            "current": current,
            "current_fmt": fmt_amount(current),
            "capital": capital,
            "capital_fmt": fmt_amount(capital),
            "top_items": top_items,
        })

    grand_total = sum(s["total"] for s in sectors)

    # OPM energy items still under Agency 02
    opm = conn.execute(
        "SELECT SUM(budget_2026) as t FROM budget_allocations WHERE ministry_code='02' AND budget_2026 > 0"
    ).fetchone()
    opm_total = opm["t"] if opm and opm["t"] else 0

    # MPW maritime items
    mpw = conn.execute(
        "SELECT SUM(budget_2026) as t FROM budget_allocations WHERE sector='maritime' AND ministry_code='31' AND budget_2026 > 0"
    ).fetchone()
    mpw_total = mpw["t"] if mpw and mpw["t"] else 0

    conn.close()
    return {
        "sectors": sectors,
        "grand_total": grand_total,
        "grand_total_fmt": fmt_amount(grand_total),
        "opm_energy": opm_total,
        "opm_energy_fmt": fmt_amount(opm_total),
        "mpw_maritime": mpw_total,
        "mpw_maritime_fmt": fmt_amount(mpw_total),
    }


@app.get("/api/sector/{name}")
def sector_detail(name: str):
    conn = get_db()
    sector = name.lower()

    SECTOR_META = {
        "energy": {"label": "Electricity Services", "programme_number": "342", "color": "#ef4444"},
        "water": {"label": "Water Services", "programme_number": "343", "color": "#3b82f6"},
        "aviation": {"label": "Aviation", "programme_number": "344", "color": "#06b6d4"},
        "maritime": {"label": "Maritime Administration", "programme_number": "345", "color": "#22c55e"},
    }
    meta = SECTOR_META.get(sector, {"label": sector.title(), "programme_number": "", "color": "#6b7280"})

    # All allocations in this sector
    allocs = conn.execute("""
        SELECT sector, agency_code, agency_name, programme, programme_number,
               line_item, line_item_code, expenditure_type,
               actual_2024, budget_2025, revised_2025, budget_2026,
               unit, source_volume, source_page, notes
        FROM budget_allocations WHERE sector = ?
        ORDER BY programme_number, expenditure_type, budget_2026 DESC
    """, (sector,)).fetchall()

    allocations = []
    for r in allocs:
        allocations.append({
            "sector": r["sector"],
            "agency_code": r["agency_code"],
            "agency_name": r["agency_name"],
            "programme": r["programme"],
            "programme_number": r["programme_number"],
            "line_item": r["line_item"],
            "line_item_code": r["line_item_code"],
            "expenditure_type": r["expenditure_type"],
            "actual_2024": r["actual_2024"],
            "budget_2025": r["budget_2025"],
            "revised_2025": r["revised_2025"],
            "budget_2026": r["budget_2026"],
            "actual_2024_fmt": fmt_amount(r["actual_2024"]),
            "budget_2025_fmt": fmt_amount(r["budget_2025"]),
            "revised_2025_fmt": fmt_amount(r["revised_2025"]),
            "budget_2026_fmt": fmt_amount(r["budget_2026"]),
            "source": f"V{r['source_volume']}p{r['source_page']}",
            "notes": r["notes"],
        })

    # Projects in this sector
    projects = conn.execute("""
        SELECT * FROM capital_project_profiles WHERE sector = ?
        ORDER BY budget_2026 DESC
    """, (sector,)).fetchall()

    # Indicators in this sector
    indicators = conn.execute("""
        SELECT * FROM performance_indicators WHERE sector = ?
        ORDER BY programme_number
    """, (sector,)).fetchall()

    # Distinct agencies in this sector
    agencies_rows = conn.execute("""
        SELECT DISTINCT ta.agency_code, ta.agency_name, ta.short_name, ta.description
        FROM target_agencies ta WHERE ta.sector = ?
    """, (sector,)).fetchall()

    # Sector totals
    total_row = conn.execute(
        "SELECT budget_2026 FROM budget_allocations WHERE sector=? AND expenditure_type='total' AND programme_number=?",
        (sector, meta["programme_number"])
    ).fetchone()
    current_row = conn.execute(
        "SELECT budget_2026 FROM budget_allocations WHERE sector=? AND expenditure_type='current' AND programme_number=?",
        (sector, meta["programme_number"])
    ).fetchone()
    capital_row = conn.execute(
        "SELECT budget_2026 FROM budget_allocations WHERE sector=? AND expenditure_type='capital' AND programme_number=?",
        (sector, meta["programme_number"])
    ).fetchone()

    conn.close()

    return {
        "sector": sector,
        "label": meta["label"],
        "programme_number": meta["programme_number"],
        "color": meta["color"],
        "total": total_row["budget_2026"] if total_row else 0,
        "total_fmt": fmt_amount(total_row["budget_2026"]) if total_row else "—",
        "current": current_row["budget_2026"] if current_row else 0,
        "current_fmt": fmt_amount(current_row["budget_2026"]) if current_row else "—",
        "capital": capital_row["budget_2026"] if capital_row else 0,
        "capital_fmt": fmt_amount(capital_row["budget_2026"]) if capital_row else "—",
        "allocations": allocations,
        "projects": [dict(r) for r in projects],
        "indicators": [dict(r) for r in indicators],
        "agencies": [dict(r) for r in agencies_rows],
    }


@app.get("/api/agency/{code}")
def agency_detail(code: str):
    conn = get_db()
    code_upper = code.upper()

    # Agency info
    agency_info = conn.execute(
        "SELECT * FROM target_agencies WHERE agency_code = ?", (code_upper,)
    ).fetchone()

    # All allocations for this agency
    allocs = conn.execute("""
        SELECT * FROM budget_allocations
        WHERE agency_code = ? OR agency_name LIKE ?
        ORDER BY expenditure_type, budget_2026 DESC
    """, (code_upper, f"%{code}%")).fetchall()

    allocations = []
    for r in allocs:
        d = dict(r)
        d["actual_2024_fmt"] = fmt_amount(d.get("actual_2024"))
        d["budget_2025_fmt"] = fmt_amount(d.get("budget_2025"))
        d["revised_2025_fmt"] = fmt_amount(d.get("revised_2025"))
        d["budget_2026_fmt"] = fmt_amount(d.get("budget_2026"))
        d["source"] = f"V{d.get('source_volume','')}p{d.get('source_page','')}"
        # Attach linked supporting documents
        d["linked_docs"] = get_linked_docs(code_upper, d.get("line_item", ""))
        allocations.append(d)

    # Projects
    projects = conn.execute("""
        SELECT * FROM capital_project_profiles
        WHERE agency_code = ? OR agency_name LIKE ?
    """, (code_upper, f"%{code}%")).fetchall()

    # Indicators
    indicators = conn.execute("""
        SELECT * FROM performance_indicators
        WHERE agency_code = ? OR programme LIKE ?
    """, (code_upper, f"%{code}%")).fetchall()

    # Documents — grouped by document with chunk count and first snippet
    # Include docs stored under this agency AND any cross-referenced via DOCUMENT_LINKS
    linked_doc_names = set()
    agency_links = DOCUMENT_LINKS.get(code_upper, {})
    for _pattern, docs in agency_links.items():
        for d in docs:
            linked_doc_names.add(d["doc"])

    doc_rows = conn.execute("""
        SELECT document_name, COUNT(*) as chunk_count,
               SUBSTR(MIN(text_content), 1, 400) as first_snippet
        FROM agency_documents WHERE agency = ?
        GROUP BY document_name ORDER BY document_name
    """, (code_upper,)).fetchall()

    seen_docs = set()
    documents = []
    for r in doc_rows:
        documents.append({
            "agency": code_upper,
            "document_name": r["document_name"],
            "chunk_count": r["chunk_count"],
            "snippet": r["first_snippet"],
        })
        seen_docs.add(r["document_name"])

    # Also pull in cross-referenced docs stored under other agencies
    for doc_name in linked_doc_names:
        if doc_name not in seen_docs:
            xref = conn.execute("""
                SELECT document_name, COUNT(*) as chunk_count,
                       SUBSTR(MIN(text_content), 1, 400) as first_snippet
                FROM agency_documents WHERE document_name = ?
                GROUP BY document_name
            """, (doc_name,)).fetchone()
            if xref:
                documents.append({
                    "agency": code_upper,
                    "document_name": xref["document_name"],
                    "chunk_count": xref["chunk_count"],
                    "snippet": xref["first_snippet"],
                })
                seen_docs.add(doc_name)

    # Loans (GPL only)
    loans = []
    gpl_detail = None
    if code_upper == "GPL":
        loans = conn.execute("SELECT * FROM gpl_loans").fetchall()
        gpl_detail = _build_gpl_detail(conn)

    conn.close()

    result = {
        "agency": dict(agency_info) if agency_info else {"agency_code": code_upper},
        "allocations": allocations,
        "projects": [dict(r) for r in projects],
        "indicators": [dict(r) for r in indicators],
        "documents": documents,
        "loans": [dict(r) for r in loans],
    }
    if gpl_detail:
        result["gpl_detail"] = gpl_detail
    return result


def _build_gpl_detail(conn):
    """Build disaggregated GPL detail from parsed tables."""

    def fmt(val):
        if val is None or val == 0:
            return "—"
        sign = "-" if val < 0 else ""
        v = abs(val) / 1000  # tables are in G$ not G$'000
        if v >= 1_000_000:
            return f"{sign}G${v/1_000_000:,.2f}B"
        elif v >= 1_000:
            return f"{sign}G${v/1_000:,.2f}M"
        elif v >= 1:
            return f"{sign}G${v:,.0f}K"
        else:
            return f"{sign}G${abs(val):,.0f}"

    # Capital projects
    cap_rows = conn.execute("""
        SELECT * FROM gpl_capital_projects ORDER BY project_number
    """).fetchall()
    capital_projects = []
    for r in cap_rows:
        d = dict(r)
        d["project_cost_usd_fmt"] = f"US${d['project_cost_usd']/1e6:,.1f}M" if d.get("project_cost_usd") else "—"
        d["project_cost_gyd_fmt"] = f"G${d['project_cost_gyd']/1e9:,.2f}B" if d.get("project_cost_gyd") else "—"
        capital_projects.append(d)

    # P&L
    pnl = [dict(r) for r in conn.execute(
        "SELECT * FROM gpl_financials WHERE statement_type='pnl' ORDER BY id"
    ).fetchall()]
    for r in pnl:
        for k in ['budget_2026', 'projection_2025', 'budget_2025', 'actual_2024']:
            r[f"{k}_fmt"] = fmt_amount(r[k]) if r[k] else "—"

    # Detailed P&L
    pnl_detailed = [dict(r) for r in conn.execute(
        "SELECT * FROM gpl_financials WHERE statement_type='pnl_detailed' ORDER BY id"
    ).fetchall()]
    for r in pnl_detailed:
        for k in ['budget_2026', 'projection_2025', 'actual_2024']:
            r[f"{k}_fmt"] = fmt_amount(r[k]) if r[k] else "—"

    # Cash budget
    cash_budget = [dict(r) for r in conn.execute(
        "SELECT * FROM gpl_financials WHERE statement_type='cash_budget' ORDER BY id"
    ).fetchall()]
    for r in cash_budget:
        for k in ['budget_2026', 'projection_2025', 'actual_2024']:
            r[f"{k}_fmt"] = fmt_amount(r[k]) if r[k] else "—"

    # Balance sheet
    balance_sheet = [dict(r) for r in conn.execute(
        "SELECT * FROM gpl_financials WHERE statement_type='balance_sheet' ORDER BY id"
    ).fetchall()]
    for r in balance_sheet:
        for k in ['budget_2026', 'projection_2025', 'actual_2024']:
            r[f"{k}_fmt"] = fmt_amount(r[k]) if r[k] else "—"

    # Capital summary
    capital_summary = [dict(r) for r in conn.execute(
        "SELECT * FROM gpl_financials WHERE statement_type='capital' ORDER BY id"
    ).fetchall()]
    for r in capital_summary:
        for k in ['budget_2026', 'projection_2025', 'actual_2024']:
            r[f"{k}_fmt"] = fmt_amount(r[k]) if r[k] else "—"

    # Employment
    employment = [dict(r) for r in conn.execute(
        "SELECT * FROM gpl_employment ORDER BY id"
    ).fetchall()]
    for r in employment:
        for k in ['budget_2026', 'estimate_2025', 'variance']:
            r[f"{k}_fmt"] = fmt(r[k]) if r[k] else "—"

    # Generation
    generation = [dict(r) for r in conn.execute(
        "SELECT * FROM gpl_generation ORDER BY id"
    ).fetchall()]

    # Admin expenses
    admin = [dict(r) for r in conn.execute(
        "SELECT * FROM gpl_admin_expenses ORDER BY id"
    ).fetchall()]
    for r in admin:
        for k in ['budget_2026', 'actual_2025', 'change_amount']:
            r[f"{k}_fmt"] = fmt(r[k]) if r[k] else "—"

    return {
        "capital_projects": capital_projects,
        "pnl": pnl,
        "pnl_detailed": pnl_detailed,
        "cash_budget": cash_budget,
        "balance_sheet": balance_sheet,
        "capital_summary": capital_summary,
        "employment": employment,
        "generation": generation,
        "admin_expenses": admin,
    }


@app.get("/api/document/{agency}/{doc_name}")
def get_document(agency: str, doc_name: str):
    """Return full document content — all chunks concatenated."""
    conn = get_db()
    rows = conn.execute("""
        SELECT id, page_number, text_content
        FROM agency_documents
        WHERE agency = ? AND document_name = ?
        ORDER BY id
    """, (agency.upper(), doc_name)).fetchall()

    # Fallback: if not found under requested agency, search all agencies
    if not rows:
        rows = conn.execute("""
            SELECT id, page_number, text_content
            FROM agency_documents
            WHERE document_name = ?
            ORDER BY id
        """, (doc_name,)).fetchall()

    conn.close()

    if not rows:
        return {"error": "Document not found"}

    sections = []
    for r in rows:
        sections.append({
            "page": r["page_number"],
            "content": r["text_content"],
        })

    return {
        "agency": agency.upper(),
        "document_name": doc_name,
        "sections": sections,
        "total_sections": len(sections),
    }


@app.get("/api/page/{volume}/{page}")
def raw_page(volume: int, page: int):
    conn = get_db()
    row = conn.execute(
        "SELECT text_content FROM raw_pages WHERE volume=? AND page_number=?",
        (volume, page)
    ).fetchone()
    conn.close()
    if row:
        return {"volume": volume, "page": page, "content": row["text_content"]}
    return {"error": "Page not found"}


@app.get("/", response_class=HTMLResponse)
def serve_ui():
    html_path = os.path.join(TEMPLATE_DIR, "index.html")
    with open(html_path, "r") as f:
        return f.read()


# ──────────────────────────────────────────────────────────────
# AI ANALYSIS — Claude Opus 4.6
# ──────────────────────────────────────────────────────────────

ANALYSIS_SYSTEM_PROMPT = """You are the senior budget analyst preparing the Honourable Minister of Public Utilities & Aviation for parliamentary committee defence of Guyana's 2026 Budget Estimates.

Produce a crisp, executive-style defence brief. Structure EVERY response exactly as follows:

## Executive Summary
One paragraph (3-4 sentences max) giving the key number, what it funds, why it's justified, and the single strongest talking point. This is what the Minister reads aloud if put on the spot.

## The Numbers
A clean table or bullet list showing the 4-year trend:
- 2024 Actual → 2025 Budget → 2025 Revised → 2026 Budget
- Calculate and state the year-over-year change (% and absolute)
- Cite the source page (e.g. V1p342)

## What This Funds
Concise explanation of what the allocation covers — programmes, projects, or operations. Reference specific capital projects, documents, or KPIs from the evidence. Keep it factual and tight.

## Key Justifications
Bullet points (3-5 max) with the strongest arguments for the allocation. Each bullet should be one concrete, citable fact. Lead with the most compelling point.

## Anticipated Questions & Rebuttals
Format as Q/A pairs. Anticipate 2-3 tough opposition questions and provide sharp, evidence-backed rebuttals the Minister can use verbatim.

---

Rules:
- Convert all G$'000 amounts to readable format: use "G$X.XXB" for billions, "G$X.XXM" for millions, "G$X.XXK" for thousands
- Cite sources inline: (V1p342), (GPL Budget Justification), etc.
- Agency 34 is NEW for 2026 — functions transferred from Agency 02, 45, and 31. Prior-year zeros are expected due to restructuring, not because programmes are new. Always explain this proactively.
- Be direct and confident. No hedging. This is parliamentary defence, not academic analysis.
- Keep the total response under 800 words. The Minister needs precision, not length."""


def _build_analysis_context(conn, agency_code, line_item, budget_2026=None):
    """Assemble all relevant evidence for a budget line item."""
    sections = []

    # 1. Budget allocation row
    alloc = conn.execute("""
        SELECT * FROM budget_allocations
        WHERE agency_code = ? AND line_item LIKE ?
        LIMIT 1
    """, (agency_code, f"%{line_item}%")).fetchone()

    if alloc:
        alloc_d = dict(alloc)
        sections.append(f"""## BUDGET ALLOCATION
Line Item: {alloc_d.get('line_item', '')}
Agency: {alloc_d.get('agency_code', '')} — {alloc_d.get('agency_name', '')}
Programme: {alloc_d.get('programme', '')} (Programme {alloc_d.get('programme_number', '')})
Sector: {alloc_d.get('sector', '')}
Type: {alloc_d.get('expenditure_type', '')}
2024 Actual: G${alloc_d.get('actual_2024', 0):,}K
2025 Budget: G${alloc_d.get('budget_2025', 0):,}K
2025 Revised: G${alloc_d.get('revised_2025', 0):,}K
2026 Budget: G${alloc_d.get('budget_2026', 0):,}K
Source: Volume {alloc_d.get('source_volume', '')}, Page {alloc_d.get('source_page', '')}
Notes: {alloc_d.get('notes', '') or 'None'}""")

    # 2. Linked documents — full text
    linked = get_linked_docs(agency_code, line_item)
    for doc_info in linked:
        doc_name = doc_info["doc"]
        rows = conn.execute("""
            SELECT text_content FROM agency_documents
            WHERE document_name = ? ORDER BY id
        """, (doc_name,)).fetchall()
        if rows:
            full_text = "\n---\n".join(r["text_content"] for r in rows)
            # Cap each document at ~15K chars
            if len(full_text) > 15000:
                full_text = full_text[:15000] + "\n... [truncated]"
            sections.append(f"""## SUPPORTING DOCUMENT: {doc_name}
Relevance: {doc_info.get('relevance', 'Supporting evidence')}
{full_text}""")

    # 3. Capital project profiles
    keywords = [w for w in line_item.split() if len(w) > 3]
    if keywords:
        kw_clauses = " OR ".join(["project_title LIKE ? OR description LIKE ?"] * len(keywords))
        kw_params = []
        for kw in keywords:
            kw_params.extend([f"%{kw}%", f"%{kw}%"])

        projects = conn.execute(f"""
            SELECT * FROM capital_project_profiles
            WHERE (agency_code = ? OR agency_name LIKE ?) AND ({kw_clauses})
        """, [agency_code, f"%{agency_code}%"] + kw_params).fetchall()

        if not projects:
            projects = conn.execute("""
                SELECT * FROM capital_project_profiles
                WHERE agency_code = ? OR agency_name LIKE ?
            """, (agency_code, f"%{agency_code}%")).fetchall()

        if projects:
            proj_text = ""
            for p in projects:
                pd = dict(p)
                proj_text += f"""
- {pd.get('project_title', '')} (Ref: {pd.get('ref_number', '')})
  Status: {pd.get('status', '')} | Region: {pd.get('region', '')}
  Total Cost: G${pd.get('total_project_cost', 0):,}K | 2026 Budget: G${pd.get('budget_2026', 0):,}K
  Spent Before 2026: G${pd.get('spent_before_2026', 0):,}K
  Foreign Financing: G${pd.get('foreign_financing_total', 0):,}K ({pd.get('foreign_source', '')})
  Description: {pd.get('description', '')}
  Benefits: {pd.get('benefits', '')}
"""
            sections.append(f"## CAPITAL PROJECT PROFILES\n{proj_text}")

    # 4. Performance indicators
    indicators = conn.execute("""
        SELECT * FROM performance_indicators
        WHERE agency_code = ? OR programme LIKE ?
    """, (agency_code, f"%{agency_code}%")).fetchall()
    if indicators:
        ind_text = ""
        for i in indicators:
            id_ = dict(i)
            ind_text += f"- {id_.get('indicator', '')}: Target 2025={id_.get('target_2025', '')} → Target 2026={id_.get('target_2026', '')} (Source: V{id_.get('source_volume', '')}p{id_.get('source_page', '')})\n"
        sections.append(f"## PERFORMANCE INDICATORS\n{ind_text}")

    # 5. GPL disaggregated data (if GPL)
    if agency_code == "GPL":
        try:
            gpl = _build_gpl_detail(conn)
            # Capital projects summary
            if gpl.get("capital_projects"):
                cp_text = "### GPL Capital Projects (Disaggregated)\n"
                for cp in gpl["capital_projects"]:
                    cp_text += f"- Project #{cp.get('project_number','')}: {cp.get('project_name','')} | Contractor: {cp.get('contractor','')} | Cost: {cp.get('project_cost_gyd_fmt','—')} | Status: {'Rollover' if cp.get('is_rollover') else 'New'}\n"
                sections.append(cp_text)

            # P&L summary
            if gpl.get("pnl"):
                pnl_text = "### GPL Profit & Loss Summary\n"
                for row in gpl["pnl"][:15]:
                    pnl_text += f"- {row.get('item','')}: 2024 Actual={row.get('actual_2024_fmt','—')} | 2025 Proj={row.get('projection_2025_fmt','—')} | 2026 Budget={row.get('budget_2026_fmt','—')}\n"
                sections.append(pnl_text)

            # Employment
            if gpl.get("employment"):
                emp_text = "### GPL Employment Costs\n"
                for row in gpl["employment"][:10]:
                    emp_text += f"- {row.get('category','')}: 2025 Est={row.get('estimate_2025_fmt','—')} | 2026 Budget={row.get('budget_2026_fmt','—')}\n"
                sections.append(emp_text)
        except Exception:
            pass

    # 6. Related raw budget pages (limited)
    try:
        # Search for pages mentioning this line item
        search_terms = [w for w in line_item.split() if len(w) > 4][:3]
        if search_terms:
            like_clause = " AND ".join(["text_content LIKE ?"] * len(search_terms))
            page_params = [f"%{t}%" for t in search_terms]
            raw_pages = conn.execute(f"""
                SELECT volume, page_number, SUBSTR(text_content, 1, 2000) as excerpt
                FROM raw_pages WHERE {like_clause}
                ORDER BY volume, page_number LIMIT 5
            """, page_params).fetchall()
            if raw_pages:
                rp_text = ""
                for rp in raw_pages:
                    rp_text += f"### V{rp['volume']}p{rp['page_number']}\n{rp['excerpt']}\n\n"
                sections.append(f"## RELEVANT RAW BUDGET PAGES\n{rp_text}")
    except Exception:
        pass

    # 7. Other allocations for same agency (for context)
    other_allocs = conn.execute("""
        SELECT line_item, expenditure_type, budget_2026, actual_2024, budget_2025, revised_2025
        FROM budget_allocations
        WHERE agency_code = ? AND line_item NOT LIKE ?
        ORDER BY budget_2026 DESC LIMIT 10
    """, (agency_code, f"%{line_item}%")).fetchall()
    if other_allocs:
        oa_text = ""
        for oa in other_allocs:
            oad = dict(oa)
            oa_text += f"- {oad['line_item']} ({oad['expenditure_type']}): 2026={fmt_amount(oad['budget_2026'])}\n"
        sections.append(f"## OTHER ALLOCATIONS FOR {agency_code} (CONTEXT)\n{oa_text}")

    context = "\n\n".join(sections)
    # Cap total context at ~80K chars
    if len(context) > 80000:
        context = context[:80000] + "\n\n... [context truncated due to length]"

    return context


def _build_ask_context(conn, question):
    """Assemble context for a general Q&A question."""
    sections = []

    # Search budget_allocations
    words = [w for w in question.split() if len(w) > 3]
    if words:
        like_clauses = " OR ".join(
            ["line_item LIKE ? OR agency_name LIKE ? OR programme LIKE ? OR notes LIKE ?"] * len(words)
        )
        params = []
        for w in words:
            params.extend([f"%{w}%"] * 4)
        allocs = conn.execute(f"""
            SELECT sector, agency_code, agency_name, programme, line_item,
                   expenditure_type, actual_2024, budget_2025, revised_2025, budget_2026,
                   source_volume, source_page, notes
            FROM budget_allocations WHERE {like_clauses}
            ORDER BY budget_2026 DESC LIMIT 20
        """, params).fetchall()

        if allocs:
            alloc_text = ""
            for a in allocs:
                ad = dict(a)
                alloc_text += f"- [{ad['agency_code']}] {ad['line_item']} ({ad['expenditure_type']}): 2024={fmt_amount(ad['actual_2024'])} | 2025={fmt_amount(ad['budget_2025'])} | Rev={fmt_amount(ad['revised_2025'])} | 2026={fmt_amount(ad['budget_2026'])} (V{ad['source_volume']}p{ad['source_page']})\n"
            sections.append(f"## MATCHING BUDGET ALLOCATIONS\n{alloc_text}")

    # Search agency_documents
    if words:
        doc_like = " OR ".join(["text_content LIKE ?"] * len(words))
        doc_params = [f"%{w}%" for w in words]
        docs = conn.execute(f"""
            SELECT agency, document_name, SUBSTR(text_content, 1, 3000) as excerpt
            FROM agency_documents WHERE {doc_like}
            LIMIT 10
        """, doc_params).fetchall()
        if docs:
            doc_text = ""
            for d in docs:
                doc_text += f"### {d['document_name']} ({d['agency']})\n{d['excerpt']}\n\n"
            sections.append(f"## MATCHING AGENCY DOCUMENTS\n{doc_text}")

    # Search raw pages
    if words:
        rp_like = " AND ".join(["text_content LIKE ?"] * min(len(words), 3))
        rp_params = [f"%{w}%" for w in words[:3]]
        raw = conn.execute(f"""
            SELECT volume, page_number, SUBSTR(text_content, 1, 2000) as excerpt
            FROM raw_pages WHERE {rp_like}
            LIMIT 5
        """, rp_params).fetchall()
        if raw:
            rp_text = ""
            for r in raw:
                rp_text += f"### V{r['volume']}p{r['page_number']}\n{r['excerpt']}\n\n"
            sections.append(f"## MATCHING RAW BUDGET PAGES\n{rp_text}")

    # Sector summaries
    sector_totals = conn.execute("""
        SELECT sector, SUM(CASE WHEN expenditure_type='total' THEN budget_2026 ELSE 0 END) as total_2026,
               SUM(CASE WHEN expenditure_type='current' THEN budget_2026 ELSE 0 END) as current_2026,
               SUM(CASE WHEN expenditure_type='capital' THEN budget_2026 ELSE 0 END) as capital_2026
        FROM budget_allocations
        GROUP BY sector
    """).fetchall()
    if sector_totals:
        st_text = ""
        for s in sector_totals:
            st_text += f"- {s['sector'].title()}: Total={fmt_amount(s['total_2026'])} (Current={fmt_amount(s['current_2026'])}, Capital={fmt_amount(s['capital_2026'])})\n"
        sections.append(f"## SECTOR TOTALS\n{st_text}")

    context = "\n\n".join(sections)
    if len(context) > 80000:
        context = context[:80000] + "\n\n... [context truncated]"
    return context


@app.post("/api/analyze")
async def analyze_line_item(request: Request):
    """AI analysis of a budget line item — streaming response."""
    body = await request.json()
    agency_code = body.get("agency_code", "").upper()
    line_item = body.get("line_item", "")
    budget_2026 = body.get("budget_2026")
    question = body.get("question", "")

    if not agency_code or not line_item:
        return JSONResponse({"error": "agency_code and line_item required"}, status_code=400)

    try:
        client = get_anthropic()
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=500)

    conn = get_db()
    context = _build_analysis_context(conn, agency_code, line_item, budget_2026)
    conn.close()

    user_msg = f"""Defence brief for: **{line_item}** — Agency {agency_code} — 2026 Budget: G${budget_2026:,}K

{f'Minister asks: {question}' if question else 'Provide the standard defence brief.'}

Evidence:
{context}"""

    def stream_response():
        try:
            with client.messages.stream(
                model="claude-opus-4-6",
                max_tokens=16000,
                system=ANALYSIS_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_msg}],
            ) as stream:
                for text in stream.text_stream:
                    yield f"data: {json.dumps({'text': text})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(stream_response(), media_type="text/event-stream")


@app.post("/api/ask")
async def ask_ai(request: Request):
    """General Q&A about the budget — streaming response."""
    body = await request.json()
    question = body.get("question", "").strip()

    if not question:
        return JSONResponse({"error": "question required"}, status_code=400)

    try:
        client = get_anthropic()
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=500)

    conn = get_db()
    context = _build_ask_context(conn, question)
    conn.close()

    user_msg = f"""Minister's question: **{question}**

Relevant budget data:
{context}"""

    def stream_response():
        try:
            with client.messages.stream(
                model="claude-opus-4-6",
                max_tokens=8000,
                system=ANALYSIS_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_msg}],
            ) as stream:
                for text in stream.text_stream:
                    yield f"data: {json.dumps({'text': text})}\n\n"
            yield f"data: {json.dumps({'done': True})}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(stream_response(), media_type="text/event-stream")


# ──────────────────────────────────────────────────────────────
# MAIN
# ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    os.makedirs(TEMPLATE_DIR, exist_ok=True)
    port = int(os.environ.get("PORT", 8000))
    # Only auto-open browser when running locally
    if not os.environ.get("RAILWAY_ENVIRONMENT"):
        threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{port}")).start()
    uvicorn.run(app, host="0.0.0.0", port=port, log_level="warning")
