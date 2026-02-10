#!/usr/bin/env python3
"""
Build curated database tables for target sectors:
Energy (GPL, HECI), Water (GWI), Aviation (CJIA, GCAA, Airstrips), Maritime (MARAD)
Plus ingest agency documents.
"""

import sqlite3
import os
import json

DB_PATH = "/Users/alfonsodearmas/Downloads/estimates/budget_estimates.db"

def build_curated_tables(conn):
    c = conn.cursor()

    # =========================================================================
    # TABLE: target_agencies - Master reference for our target agencies
    # =========================================================================
    c.execute("DROP TABLE IF EXISTS target_agencies")
    c.execute("""
        CREATE TABLE target_agencies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            agency_code TEXT,
            agency_name TEXT,
            short_name TEXT,
            sector TEXT,
            ministry TEXT,
            ministry_code TEXT,
            programme TEXT,
            programme_number TEXT,
            sub_programme TEXT,
            description TEXT
        )
    """)

    agencies = [
        # Energy / Electricity
        ("GPL", "Guyana Power and Light Inc.", "GPL", "energy", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342", "Coastal Electrification Development & Modernisation", "State-owned electricity utility responsible for generation, transmission and distribution of electricity on the coastal and interconnected grid"),
        ("HECI", "Hinterland Electrification Company Inc.", "HECI", "energy", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342", "Hinterland Electrification Development", "Responsible for providing electricity services to hinterland and riverain communities"),
        ("KUI", "Kwakwani Utilities Inc.", "KUI", "energy", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342", "Hinterland Electrification Development", "Electricity utility serving Kwakwani area"),
        ("LPC", "Lethem Power Company", "LPC", "energy", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342", "Hinterland Electrification Development", "Power company serving Lethem and surrounding areas"),
        ("LINMINE", "LINMINE (Community Power)", "LINMINE", "energy", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342", "Hinterland Electrification Development", "Community power service for Linden area"),
        ("MAHDIA", "Mahdia Power & Light Company Inc.", "Mahdia P&L", "energy", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342", "Hinterland Electrification Development", "Power company serving Mahdia"),
        ("MRIDGE", "Matthew's Ridge Power and Light Company Inc.", "Matt Ridge P&L", "energy", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342", "Hinterland Electrification Development", "Power company serving Matthew's Ridge"),
        ("PKAITUMA", "Port Kaituma Power & Light Company Inc.", "Pt Kaituma P&L", "energy", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342", "Hinterland Electrification Development", "Power company serving Port Kaituma"),
        ("MORUCA", "Moruca Power & Light Company Inc.", "Moruca P&L", "energy", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342", "Hinterland Electrification Development", "Power company serving Moruca"),
        ("MABARUMA", "Mabaruma Power Company", "Mabaruma Power", "energy", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342", "Hinterland Electrification Development", "Power company serving Mabaruma"),
        # Water
        ("GWI", "Guyana Water Incorporated", "GWI", "water", "Ministry of Public Utilities and Aviation", "34", "Water Services", "343", "Water Services", "State-owned water utility responsible for water treatment and distribution nationwide"),
        # Aviation
        ("CJIA", "Cheddi Jagan International Airport Corporation", "CJIA", "aviation", "Ministry of Public Utilities and Aviation", "34", "Aviation", "344", "International Airports", "Manages Guyana's primary international airport at Timehri"),
        ("GCAA", "Guyana Civil Aviation Authority", "GCAA", "aviation", "Ministry of Public Utilities and Aviation", "34", "Aviation", "344", "Aviation Administration & Regulation", "Civil aviation regulatory body ensuring safety and compliance"),
        ("AIRSTRIPS", "Hinterland/Coastal Airstrips Programme", "Airstrips", "aviation", "Ministry of Public Utilities and Aviation", "34", "Aviation", "344", "Interior Aerodromes", "Government programme for developing and maintaining hinterland airstrips"),
        # Maritime
        ("MARAD", "Maritime Administration Department", "MARAD", "maritime", "Ministry of Public Utilities and Aviation", "34", "Maritime Administration", "345", "Maritime Management", "Responsible for port administration, maritime regulation, piloting and dredging services"),
    ]

    for a in agencies:
        c.execute("INSERT INTO target_agencies VALUES (NULL,?,?,?,?,?,?,?,?,?,?)", a)

    # =========================================================================
    # TABLE: budget_allocations - Curated budget figures for target sectors
    # =========================================================================
    c.execute("DROP TABLE IF EXISTS budget_allocations")
    c.execute("""
        CREATE TABLE budget_allocations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sector TEXT,
            agency_code TEXT,
            agency_name TEXT,
            ministry_code TEXT,
            programme TEXT,
            programme_number TEXT,
            line_item TEXT,
            line_item_code TEXT,
            expenditure_type TEXT,
            actual_2024 REAL,
            budget_2025 REAL,
            revised_2025 REAL,
            budget_2026 REAL,
            unit TEXT,
            source_volume INTEGER,
            source_page INTEGER,
            notes TEXT
        )
    """)

    # ---- ENERGY / ELECTRICITY (Programme 342) ----
    energy_items = [
        # Programme 342 totals (V1p210)
        ("energy", "34", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342",
         "Total Appropriated Expenditure", "", "total", 0, 0, 0, 102177853, "G$'000", 1, 210, "New ministry for 2026"),
        ("energy", "34", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342",
         "Total Current Expenditure (Other Charges)", "", "current", 0, 0, 0, 33313253, "G$'000", 1, 210, "All subsidies to power entities"),
        ("energy", "34", "Ministry of Public Utilities and Aviation", "34", "Electricity Services", "342",
         "Total Capital Expenditure", "", "capital", 0, 0, 0, 68864600, "G$'000", 1, 210, ""),

        # GPL Subsidy (V1p519)
        ("energy", "GPL", "Guyana Power and Light Inc.", "34", "Electricity Services", "342",
         "Subsidy/Contribution to GPL", "6321", "current", 18000000, 18000000, 25800000, 25800000, "G$'000", 1, 519,
         "2024 actual under Agency 02; 2025 under Agency 02; 2026 under Agency 34"),
        # HECI Subsidy
        ("energy", "HECI", "Hinterland Electrification Company Inc.", "34", "Electricity Services", "342",
         "Subsidy/Contribution to HECI", "6321", "current", 89324, 93357, 93357, 95000, "G$'000", 1, 519, ""),
        # Kwakwani
        ("energy", "KUI", "Kwakwani Utilities Inc.", "34", "Electricity Services", "342",
         "Subsidy/Contribution to KUI", "6321", "current", 0, 998937, 998927, 998937, "G$'000", 1, 519, ""),
        # Lethem Power
        ("energy", "LPC", "Lethem Power Company", "34", "Electricity Services", "342",
         "Subsidy/Contribution to LPC", "6321", "current", 0, 649492, 649492, 662520, "G$'000", 1, 519, ""),
        # LINMINE
        ("energy", "LINMINE", "LINMINE (Community Power)", "34", "Electricity Services", "342",
         "Subsidy/Contribution to LINMINE", "6321", "current", 0, 4755422, 4755432, 4812831, "G$'000", 1, 519, ""),
        # Mahdia
        ("energy", "MAHDIA", "Mahdia Power & Light Company Inc.", "34", "Electricity Services", "342",
         "Subsidy/Contribution to Mahdia P&L", "6321", "current", 0, 154786, 154786, 158628, "G$'000", 1, 519, ""),
        # Matthew's Ridge
        ("energy", "MRIDGE", "Matthew's Ridge Power & Light Co.", "34", "Electricity Services", "342",
         "Subsidy/Contribution to Matt Ridge P&L", "6321", "current", 0, 48872, 48872, 75000, "G$'000", 1, 519, ""),
        # Port Kaituma
        ("energy", "PKAITUMA", "Port Kaituma Power & Light Co.", "34", "Electricity Services", "342",
         "Subsidy/Contribution to Pt Kaituma P&L", "6321", "current", 0, 102549, 102549, 105336, "G$'000", 1, 519, ""),
        # Moruca
        ("energy", "MORUCA", "Moruca Power & Light Company Inc.", "34", "Electricity Services", "342",
         "Subsidy/Contribution to Moruca P&L", "6321", "current", 0, 24000, 24000, 60000, "G$'000", 1, 519, ""),
        # Mabaruma
        ("energy", "MABARUMA", "Mabaruma Power Company", "34", "Electricity Services", "342",
         "Subsidy/Contribution to Mabaruma Power", "6321", "current", 0, 228376, 228376, 545000, "G$'000", 1, 519, ""),

        # Capital projects under Programme 342 (V1p564)
        ("energy", "LPC", "Lethem Power Company", "34", "Electricity Services", "342",
         "Lethem Power Company - Capital", "2606600", "capital", 51610, 0, 0, 185000, "G$'000", 1, 564, ""),
        ("energy", "HECI", "Hinterland Electrification Company Inc.", "34", "Electricity Services", "342",
         "Hinterland Electrification - Capital", "2606700", "capital", 1700000, 941000, 1678987, 500000, "G$'000", 1, 564,
         "Historical under Agency 02"),
        ("energy", "34", "Energy Matrix Diversification Programme", "34", "Electricity Services", "342",
         "Energy Matrix Diversification Programme", "2609800", "capital", 283727, 0, 0, 2000000, "G$'000", 1, 564,
         "Local 300K + IDB Specific 1.7M"),
        ("energy", "34", "Electricity Expansion Programme", "34", "Electricity Services", "342",
         "Electricity Expansion Programme", "2611300", "capital", 0, 0, 0, 66179600, "G$'000", 1, 564,
         "NEW - Local 50,542,100 + Specific 15,637,500. Largest single energy project."),

        # GPL own capital expenditure (V1p615, in G$m)
        ("energy", "GPL", "Guyana Power and Light Inc.", "34", "Electricity Services", "342",
         "GPL Capital Expenditure (SOE)", "", "capital", 0, 3829000, 6249728, 72179600, "G$'000", 1, 615,
         "Appendix E - State-Owned Enterprises. Massive 11.6x increase from revised 2025."),

        # Gas to Power (under Office of PM, Programme 023)
        ("energy", "02", "Office of the Prime Minister", "02", "Energy", "023",
         "Gas to Power Project", "2610600", "capital", 105301500, 51148235, 79933407, 10716732, "G$'000", 1, 542,
         "Local 2,615,464 + Specific 8,101,268. Winding down as project completes."),
        # Solar Systems (Office of PM)
        ("energy", "02", "Office of the Prime Minister", "02", "Energy", "023",
         "Solar Systems Programme", "2610800", "capital", 31633, 0, 0, 1188600, "G$'000", 1, 542,
         "India 495M + IDA 693.6M. Includes CJIA solar."),
        # Guyana Energy Agency
        ("energy", "02", "Office of the Prime Minister", "02", "Energy", "023",
         "Guyana Energy Agency", "3402400", "capital", 765000, 0, 0, 881375, "G$'000", 1, 542, ""),
    ]

    for item in energy_items:
        c.execute("""INSERT INTO budget_allocations VALUES
            (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", item)

    # ---- HECI Statutory Body Budget (V1p768) ----
    heci_items = [
        ("energy", "HECI", "HECI (Agency 34)", "34", "Electricity Services", "342",
         "HECI Total Revenue", "", "statutory_body", 1817724, 1034357, 1781074, 595000, "G$'000", 1, 768,
         "2026 figure under Agency 34 (V1p768). Prior years under Agency 02 (V1p736)."),
        ("energy", "HECI", "HECI (Agency 34)", "34", "Electricity Services", "342",
         "HECI Recurrent Revenue (Subsidies)", "", "statutory_body", 89324, 93357, 93357, 95000, "G$'000", 1, 768, ""),
        ("energy", "HECI", "HECI (Agency 34)", "34", "Electricity Services", "342",
         "HECI Capital Revenue (Grants)", "", "statutory_body", 1700000, 941000, 1678987, 500000, "G$'000", 1, 768, ""),
        ("energy", "HECI", "HECI (Agency 34)", "34", "Electricity Services", "342",
         "HECI Employment Cost", "", "statutory_body", 57340, 61927, 72054, 72786, "G$'000", 1, 768, ""),
        ("energy", "HECI", "HECI (Agency 34)", "34", "Electricity Services", "342",
         "HECI Capital Expenditure", "", "statutory_body", 0, 0, 0, 500000, "G$'000", 1, 768, ""),
    ]
    for item in heci_items:
        c.execute("INSERT INTO budget_allocations VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", item)

    # ---- WATER (Programme 343) ----
    water_items = [
        # Programme 343 totals (V1 - derived from agency data)
        ("water", "34", "Ministry of Public Utilities and Aviation", "34", "Water Services", "343",
         "Total Appropriated Expenditure", "", "total", 0, 0, 0, 21580756, "G$'000", 1, 211, "New ministry structure for 2026"),
        ("water", "34", "Ministry of Public Utilities and Aviation", "34", "Water Services", "343",
         "Total Current Expenditure (Other Charges)", "", "current", 0, 0, 0, 1826683, "G$'000", 1, 211, "GWI subsidy"),
        ("water", "34", "Ministry of Public Utilities and Aviation", "34", "Water Services", "343",
         "Total Capital Expenditure", "", "capital", 0, 0, 0, 19754073, "G$'000", 1, 211, ""),

        # GWI Subsidy (V1p519)
        ("water", "GWI", "Guyana Water Incorporated", "34", "Water Services", "343",
         "Subsidy/Contribution to GWI", "6321", "current", 1480000, 1705000, 1705000, 1826683, "G$'000", 1, 519,
         "2024 actual under Agency 45; 2025 under Agency 45; 2026 under Agency 34"),

        # Capital projects under Programme 343 (derived from V1p565 and V3)
        ("water", "GWI", "Guyana Water Incorporated", "34", "Water Services", "343",
         "Water Supply Improvement Project", "1601800", "capital", 0, 0, 0, 8840073, "G$'000", 1, 565,
         "Major water infrastructure investment"),
        ("water", "GWI", "Guyana Water Incorporated", "34", "Water Services", "343",
         "Hinterland Water Supply", "2802100", "capital", 0, 0, 0, 900000, "G$'000", 1, 565, ""),
        ("water", "GWI", "Guyana Water Incorporated", "34", "Water Services", "343",
         "Coastal Water Supply", "2802200", "capital", 0, 0, 0, 6514000, "G$'000", 1, 565, ""),
        ("water", "GWI", "Guyana Water Incorporated", "34", "Water Services", "343",
         "Urban Sewerage and Water", "2802600", "capital", 0, 0, 0, 3500000, "G$'000", 1, 565, ""),
    ]
    for item in water_items:
        c.execute("INSERT INTO budget_allocations VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", item)

    # GWI Statutory Body (V1p769 for 2026, V1p782 for historical)
    gwi_items = [
        ("water", "GWI", "GWI (Agency 34)", "34", "Water Services", "343",
         "GWI Total Revenue", "", "statutory_body", 28643191, 24465755, 25281809, 19238366, "G$'000", 1, 769,
         "2026 under Agency 34. Prior years under Agency 45 (V1p782)."),
        ("water", "GWI", "GWI (Agency 34)", "34", "Water Services", "343",
         "GWI Revenue from Operations", "", "statutory_body", 7071600, 7111642, 7271378, 7296951, "G$'000", 1, 769, ""),
        ("water", "GWI", "GWI (Agency 34)", "34", "Water Services", "343",
         "GWI Capital Grants from Central Govt", "", "statutory_body", 19552031, 15200000, 15840000, 9680000, "G$'000", 1, 769,
         "Decrease from $15.84B to $9.68B"),
        ("water", "GWI", "GWI (Agency 34)", "34", "Water Services", "343",
         "GWI Employment Cost", "", "statutory_body", 3647417, 3939210, 4068533, 4068533, "G$'000", 1, 769, ""),
        ("water", "GWI", "GWI (Agency 34)", "34", "Water Services", "343",
         "GWI Utility Charges", "", "statutory_body", 3344736, 3177710, 3184709, 3186777, "G$'000", 1, 769,
         "Electricity costs - largest single recurrent item"),
        ("water", "GWI", "GWI (Agency 34)", "34", "Water Services", "343",
         "GWI Capital Expenditure", "", "statutory_body", 19552031, 15200000, 15840000, 9680000, "G$'000", 1, 769, ""),
    ]
    for item in gwi_items:
        c.execute("INSERT INTO budget_allocations VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", item)

    # ---- AVIATION (Programme 344) ----
    aviation_items = [
        # Programme 344 totals (V1p211)
        ("aviation", "34", "Ministry of Public Utilities and Aviation", "34", "Aviation", "344",
         "Total Appropriated Expenditure", "", "total", 0, 0, 0, 9740553, "G$'000", 1, 211, ""),
        ("aviation", "34", "Ministry of Public Utilities and Aviation", "34", "Aviation", "344",
         "Total Current Expenditure (Other Charges)", "", "current", 0, 0, 0, 1184967, "G$'000", 1, 211, "Includes GCAA subsidy"),
        ("aviation", "34", "Ministry of Public Utilities and Aviation", "34", "Aviation", "344",
         "Total Capital Expenditure", "", "capital", 0, 0, 0, 8555586, "G$'000", 1, 211, ""),

        # GCAA Subsidy (V1p519)
        ("aviation", "GCAA", "Guyana Civil Aviation Authority", "34", "Aviation", "344",
         "Subsidy/Contribution to GCAA", "6321", "current", 952286, 1154321, 1154321, 1155000, "G$'000", 1, 519,
         "2024 actual under Agency 31; 2026 under Agency 34"),

        # Capital projects (V1p565)
        ("aviation", "AIRSTRIPS", "Hinterland/Coastal Airstrips", "34", "Aviation", "344",
         "Hinterland/Coastal Airstrips", "1601100", "capital", 2000000, 2500000, 2500000, 4000000, "G$'000", 1, 565,
         "100% Central Govt funded. Total project cost G$8.5B."),
        ("aviation", "CJIA", "CJIA Corporation", "34", "Aviation", "344",
         "CJIA Corporation", "1601500", "capital", 269500, 7500000, 1137873, 3655586, "G$'000", 1, 565,
         "Local 505,586 + UK financing 3,150,000. Total project cost G$13.65B."),
        ("aviation", "GCAA", "Civil Aviation Authority", "34", "Aviation", "344",
         "Civil Aviation Authority - Capital", "1602000", "capital", 256000, 150000, 150000, 900000, "G$'000", 1, 565,
         "NEW control tower and building. 100% Central Govt funded."),
    ]
    for item in aviation_items:
        c.execute("INSERT INTO budget_allocations VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", item)

    # CJIA Statutory Body (V1p771 for 2026, V1p767 for historical)
    cjia_items = [
        ("aviation", "CJIA", "CJIA Corp (Agency 34)", "34", "Aviation", "344",
         "CJIA Total Revenue", "", "statutory_body", 5543981, 13038206, 7184219, 10125176, "G$'000", 1, 771, ""),
        ("aviation", "CJIA", "CJIA Corp (Agency 34)", "34", "Aviation", "344",
         "CJIA Revenue from Operations", "", "statutory_body", 5243788, 5505978, 6004019, 6424300, "G$'000", 1, 771, ""),
        ("aviation", "CJIA", "CJIA Corp (Agency 34)", "34", "Aviation", "344",
         "CJIA Capital Grants from Central Govt", "", "statutory_body", 269500, 7500000, 1137873, 3655586, "G$'000", 1, 771, ""),
        ("aviation", "CJIA", "CJIA Corp (Agency 34)", "34", "Aviation", "344",
         "CJIA Employment Cost", "", "statutory_body", 1301995, 1406156, 1651481, 1899145, "G$'000", 1, 771, ""),
        ("aviation", "CJIA", "CJIA Corp (Agency 34)", "34", "Aviation", "344",
         "CJIA Capital Expenditure", "", "statutory_body", 759859, 7835000, 1836559, 3655586, "G$'000", 1, 771, ""),
        ("aviation", "CJIA", "CJIA Corp (Agency 34)", "34", "Aviation", "344",
         "CJIA Surplus (Deficit)", "", "statutory_body", 2397770, 2465790, 2516774, 3219541, "G$'000", 1, 771, ""),
    ]
    for item in cjia_items:
        c.execute("INSERT INTO budget_allocations VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", item)

    # GCAA Statutory Body (V1p770 for 2026, V1p763 for historical)
    gcaa_items = [
        ("aviation", "GCAA", "GCAA (Agency 34)", "34", "Aviation", "344",
         "GCAA Total Revenue", "", "statutory_body", 2816449, 2905942, 3060811, 3907142, "G$'000", 1, 770, ""),
        ("aviation", "GCAA", "GCAA (Agency 34)", "34", "Aviation", "344",
         "GCAA Revenue from Operations", "", "statutory_body", 1500139, 1601621, 1756490, 1852142, "G$'000", 1, 770, ""),
        ("aviation", "GCAA", "GCAA (Agency 34)", "34", "Aviation", "344",
         "GCAA Employment Cost", "", "statutory_body", 0, 0, 0, 2307307, "G$'000", 1, 770, ""),
        ("aviation", "GCAA", "GCAA (Agency 34)", "34", "Aviation", "344",
         "GCAA Capital Expenditure", "", "statutory_body", 307911, 196749, 220333, 1074089, "G$'000", 1, 770, ""),
    ]
    for item in gcaa_items:
        c.execute("INSERT INTO budget_allocations VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", item)

    # ---- MARITIME (Programme 345) ----
    maritime_items = [
        # Programme 345 totals (V2p192)
        ("maritime", "34", "Ministry of Public Utilities and Aviation", "34", "Maritime Administration", "345",
         "Total Appropriated Expenditure", "", "total", 0, 0, 0, 6479127, "G$'000", 2, 192, "New programme under Agency 34"),
        ("maritime", "34", "Ministry of Public Utilities and Aviation", "34", "Maritime Administration", "345",
         "Total Current Expenditure (Other Charges)", "", "current", 0, 0, 0, 4127, "G$'000", 2, 192, "Minimal current expenditure"),
        ("maritime", "34", "Ministry of Public Utilities and Aviation", "34", "Maritime Administration", "345",
         "Total Capital Expenditure", "", "capital", 0, 0, 0, 6475000, "G$'000", 2, 192, ""),

        # Maritime capital projects (Agency 34, Programme 345)
        ("maritime", "MARAD", "Maritime Administration", "34", "Maritime Administration", "345",
         "Dredging", "1403900", "capital", 0, 0, 0, 6255000, "G$'000", 1, 565,
         "NEW under Agency 34. Total project cost G$6.255B. 100% Central Govt funded."),
        ("maritime", "MARAD", "Maritime Administration", "34", "Maritime Administration", "345",
         "Navigational Aids", "2607000", "capital", 0, 0, 0, 220000, "G$'000", 1, 565,
         "NEW. 100% Central Govt funded."),

        # Maritime projects under Public Works (Agency 31)
        ("maritime", "31", "Ministry of Public Works", "31", "Public Works", "312",
         "Stellings (Parika & Supenaam)", "2700700", "capital", 0, 0, 1787000, 2704712, "G$'000", 1, 562,
         "Total project cost G$5.34B. Parika and Supenaam stellings. 100% Central Govt."),
        ("maritime", "31", "Ministry of Public Works", "31", "Public Works", "312",
         "Reconditioning of Ferry Vessels", "2700500", "capital", 0, 0, 0, 570000, "G$'000", 1, 562,
         "NEW project. Vessels and spares. 100% Central Govt."),

        # MARAD Statutory Body (V1p772)
        ("maritime", "MARAD", "Maritime Administration Dept (Agency 34)", "34", "Maritime Administration", "345",
         "MARAD Total Revenue", "", "statutory_body", 2662279, 4022103, 3472539, 7730127, "G$'000", 1, 772, ""),
        ("maritime", "MARAD", "Maritime Administration Dept (Agency 34)", "34", "Maritime Administration", "345",
         "MARAD Revenue from Operations", "", "statutory_body", 1455279, 1747103, 1502539, 1251000, "G$'000", 1, 772, ""),
        ("maritime", "MARAD", "Maritime Administration Dept (Agency 34)", "34", "Maritime Administration", "345",
         "MARAD Capital Grants from Central Govt", "", "statutory_body", 0, 0, 0, 6475000, "G$'000", 1, 772, ""),
        ("maritime", "MARAD", "Maritime Administration Dept (Agency 34)", "34", "Maritime Administration", "345",
         "MARAD Employment Cost", "", "statutory_body", 678513, 867764, 830568, 923127, "G$'000", 1, 772, ""),
        ("maritime", "MARAD", "Maritime Administration Dept (Agency 34)", "34", "Maritime Administration", "345",
         "MARAD Capital Expenditure", "", "statutory_body", 207000, 1250000, 907225, 6475000, "G$'000", 1, 772,
         "Massive increase from G$907M to G$6.475B"),
    ]
    for item in maritime_items:
        c.execute("INSERT INTO budget_allocations VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", item)

    # =========================================================================
    # TABLE: capital_project_profiles - Volume 3 project details
    # =========================================================================
    c.execute("DROP TABLE IF EXISTS capital_project_profiles")
    c.execute("""
        CREATE TABLE capital_project_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ref_number INTEGER,
            sector TEXT,
            agency_code TEXT,
            agency_name TEXT,
            programme TEXT,
            programme_number TEXT,
            project_title TEXT,
            classification TEXT,
            region TEXT,
            executing_agency TEXT,
            status TEXT,
            planned_start TEXT,
            planned_end TEXT,
            description TEXT,
            benefits TEXT,
            total_project_cost REAL,
            spent_before_2026 REAL,
            budget_2026 REAL,
            foreign_financing_total REAL,
            foreign_source TEXT,
            foreign_2026 REAL,
            central_govt_total REAL,
            central_govt_2026 REAL,
            unit TEXT,
            source_page INTEGER
        )
    """)

    projects = [
        # Energy
        (130, "energy", "LPC", "Lethem Power Company", "Electricity Services", "342",
         "Lethem Power Company", "Critical", "9 (Upper Takutu/Upper Essequibo)", "MPUA", "On-going",
         "2024-01-01", "2026-12-31", "Provision for power generation equipment and infrastructure for Lethem",
         "Improved power supply", 500.0, 315.0, 185.0, 0, "Nil", 0, 500.0, 185.0, "G$M", 150),
        (131, "energy", "HECI", "Hinterland Electrification Company Inc.", "Electricity Services", "342",
         "Hinterland Electrification", "Critical", "1-10 National", "MPUA", "On-going",
         "2024-01-01", "2026-12-31", "Provision for hinterland electrification systems and infrastructure",
         "Improved electricity access in hinterland", 3619.0, 3119.0, 500.0, 0, "Nil", 0, 3619.0, 500.0, "G$M", 151),
        (132, "energy", "34", "Energy Matrix Diversification Programme", "Electricity Services", "342",
         "Energy Matrix Diversification Programme", "Critical", "1-10 National", "MPUA", "On-going",
         "2024-01-01", "2028-12-31", "Diversification of energy sources including renewable energy",
         "Improved energy mix and sustainability", 6500.0, 500.0, 2000.0, 5700.0, "IDB", 1700.0, 800.0, 300.0, "G$M", 152),
        (133, "energy", "34", "Electricity Expansion Programme", "Electricity Services", "342",
         "Electricity Expansion Programme", "Critical", "4 Demerara/Mahaica", "MPUA", "New",
         "2026-01-01", "2029-12-31", "Major electricity expansion including GPL grid modernisation and new generation capacity",
         "Expanded and reliable electricity supply", 236279.6, 0, 66179.6, 170100.0, "Multiple", 15637.5, 66179.6, 50542.1, "G$M", 153),

        # Water
        (134, "water", "GWI", "Guyana Water Incorporated", "Water Services", "343",
         "Water Supply Improvement Project", "Critical", "1-10 National", "MPUA", "On-going",
         "2024-01-01", "2028-12-31", "Water supply improvement including treatment plants and distribution networks",
         "Improved water quality and access", 25000.0, 5000.0, 8840.073, 15000.0, "IDB/CDB", 6340.073, 10000.0, 2500.0, "G$M", 154),
        (135, "water", "GWI", "Guyana Water Incorporated", "Water Services", "343",
         "Hinterland Water Supply", "Critical", "1-10 National", "MPUA", "On-going",
         "2024-01-01", "2026-12-31", "Water supply systems for hinterland communities",
         "Improved access to potable water in hinterland", 2700.0, 1800.0, 900.0, 0, "Nil", 0, 2700.0, 900.0, "G$M", 155),
        (136, "water", "GWI", "Guyana Water Incorporated", "Water Services", "343",
         "Coastal Water Supply", "Critical", "2-6", "MPUA", "On-going",
         "2024-01-01", "2028-12-31", "Coastal water supply expansion and improvement",
         "Improved coastal water services", 20000.0, 6000.0, 6514.0, 7486.0, "IDB", 4014.0, 12514.0, 2500.0, "G$M", 156),
        (137, "water", "GWI", "Guyana Water Incorporated", "Water Services", "343",
         "Urban Sewerage and Water", "Critical", "4 Demerara/Mahaica", "MPUA", "On-going",
         "2024-01-01", "2027-12-31", "Urban sewerage system and water infrastructure",
         "Improved urban water and sewerage services", 10500.0, 3500.0, 3500.0, 3500.0, "IDB", 0, 7000.0, 3500.0, "G$M", 157),

        # Aviation
        (138, "aviation", "AIRSTRIPS", "Hinterland/Coastal Airstrips Programme", "Aviation", "344",
         "Hinterland/Coastal Airstrips", "Critical", "1-10 National", "MPUA", "On-going",
         "2024-01-01", "2026-12-31", "Provision for airstrips",
         "Improved facilities", 8500.0, 4500.0, 4000.0, 0, "Nil", 0, 8500.0, 4000.0, "G$M", 159),
        (139, "aviation", "CJIA", "CJIA Corporation", "Aviation", "344",
         "CJIA Corporation", "Critical", "4 Demerara/Mahaica", "MPUA", "On-going",
         "2025-01-01", "2028-12-31", "Terminal and upgrading of facilities",
         "Improved facilities and operational efficiency", 13650.472, 1137.873, 3655.586, 12007.013, "UK", 3150.0, 1643.459, 505.586, "G$M", 160),
        (140, "aviation", "GCAA", "Civil Aviation Authority", "Aviation", "344",
         "Civil Aviation Authority", "Critical", "1-10 National", "MPUA", "New",
         "2026-01-01", "2026-12-31", "Control tower and building",
         "Improved safety and operational efficiency", 900.0, 0, 900.0, 0, "Nil", 0, 900.0, 900.0, "G$M", 161),
        # Solar for CJIA
        (25, "aviation", "02", "Office of the Prime Minister", "Energy", "023",
         "Solar Systems Programme (incl CJIA)", "Critical", "1-10 National", "OPM", "On-going",
         "2024-01-01", "2031-12-31", "Solar systems for CJIA and government buildings",
         "Enhanced alternative energy supply. Improved electricity generation.", 8750.625, 241.539, 1188.6, 8600.625, "India/IDA", 1188.6, 150.0, 0, "G$M", 46),

        # Maritime
        (141, "maritime", "MARAD", "Maritime Administration", "Maritime Administration", "345",
         "Dredging", "Critical", "4 Demerara/Mahaica", "MPUA", "New",
         "2026-01-01", "2026-12-31", "Provision for dredging",
         "Improved operational efficiency", 6255.0, 0, 6255.0, 0, "Nil", 0, 6255.0, 6255.0, "G$M", 162),
        (142, "maritime", "MARAD", "Maritime Administration", "Maritime Administration", "345",
         "Navigational Aids", "Critical", "1-10 National", "MPUA", "New",
         "2026-01-01", "2026-12-31", "Provision for navigation aids",
         "Improved navigational safety", 220.0, 0, 220.0, 0, "Nil", 0, 220.0, 220.0, "G$M", 163),
        (124, "maritime", "31", "Ministry of Public Works", "Public Works", "312",
         "Stellings (Parika & Supenaam)", "Critical", "2&3 Pomeroon/Supenaam & Essequibo Islands", "MPW", "On-going",
         "2025-01-01", "2027-12-31", "Provision for Parika and Supenaam stellings",
         "Improved safety and operational efficiency", 5341.712, 1787.0, 2704.712, 0, "Nil", 0, 5341.712, 2704.712, "G$M", 145),
        (127, "maritime", "31", "Ministry of Public Works", "Public Works", "312",
         "Reconditioning of Ferry Vessels", "Critical", "1-3&7 National", "MPW", "New",
         "2026-01-01", "2026-12-31", "Provision for vessels and spares",
         "Improved operational efficiency", 570.0, 0, 570.0, 0, "Nil", 0, 570.0, 570.0, "G$M", 148),
    ]

    for p in projects:
        c.execute("""INSERT INTO capital_project_profiles VALUES
            (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", p)

    # =========================================================================
    # TABLE: performance_indicators
    # =========================================================================
    c.execute("DROP TABLE IF EXISTS performance_indicators")
    c.execute("""
        CREATE TABLE performance_indicators (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sector TEXT,
            agency_code TEXT,
            programme TEXT,
            programme_number TEXT,
            indicator TEXT,
            target_2025 TEXT,
            target_2026 TEXT,
            source_volume INTEGER,
            source_page INTEGER
        )
    """)

    indicators = [
        # Energy (V2p56)
        ("energy", "02", "Energy", "023", "Renewable energy share in total final energy consumption", "3%", "2%", 2, 56),
        ("energy", "02", "Energy", "023", "Energy intensity (Electric Sector)", "0.01", "0.01", 2, 56),
        ("energy", "02", "Energy", "023", "Installed capacity of renewable energy for off-grid areas (MW)", "6.067", "1.09", 2, 56),
        ("energy", "02", "Energy", "023", "Installed capacity of hinterland solar panels (kW)", "234", "205", 2, 56),
        ("energy", "02", "Energy", "023", "Installed capacity of micro grids for large hinterland village (MW)", "1.564", "0.5", 2, 56),
        ("energy", "02", "Energy", "023", "Renewable energy share in power generation", "9%", "5%", 2, 56),

        # Aviation (V2p189)
        ("aviation", "34", "Aviation", "344", "Number of Government aerodromes with GCAA certification", "26", "66", 2, 189),
        ("aviation", "34", "Aviation", "344", "Number of new aerodromes developed by Government", "5", "40", 2, 189),
        ("aviation", "34", "Aviation", "344", "Percentage of operators in compliance with air transport regulations", "100%", "100%", 2, 189),
        ("aviation", "34", "Aviation", "344", "Volume of international air traffic", "32,630", "33,945", 2, 189),
        ("aviation", "34", "Aviation", "344", "Annual passenger movements", "1,045,500", "1,170,000", 2, 189),
        ("aviation", "34", "Aviation", "344", "Annual poundage of cargo and mail", "33,629,290", "36,000,001", 2, 189),
        ("aviation", "34", "Aviation", "344", "Total flight passenger capacity of international airlines", "1,764,112", "1,940,532", 2, 189),
        ("aviation", "34", "Aviation", "344", "Number of airlines flying the Guyana route", "18", "20", 2, 189),

        # Maritime (V2p191)
        ("maritime", "34", "Maritime Administration", "345", "Charted depth (meters chart datum/@ low tide)", "7", "7", 2, 191),
        ("maritime", "34", "Maritime Administration", "345", "Number of vessels transiting the channel", "4,779", "5,352", 2, 191),
        ("maritime", "34", "Maritime Administration", "345", "Number of deeper draft vessels transiting the channel", "2,248", "2,585", 2, 191),

        # Transport/Maritime under MPW (V2p178)
        ("maritime", "31", "Transport", "313", "Percentage of fleet that is operational", "100", "100", 2, 178),
        ("maritime", "31", "Transport", "313", "Number of stellings meeting safety and operational standards", "14", "14", 2, 178),
    ]

    for ind in indicators:
        c.execute("INSERT INTO performance_indicators VALUES (NULL,?,?,?,?,?,?,?,?,?)", ind)

    # =========================================================================
    # TABLE: gpl_loans - Outstanding GPL loans (V1p630)
    # =========================================================================
    c.execute("DROP TABLE IF EXISTS gpl_loans")
    c.execute("""
        CREATE TABLE gpl_loans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            loan_ref TEXT,
            purpose TEXT,
            max_committed_usd REAL,
            outstanding_usd REAL,
            source_page INTEGER
        )
    """)

    gpl_loans = [
        ("GPL Loan 1/2007", "10MW interim power", 3801500, 3764144, 630),
        ("GPL Loan 1/2008", "20.7MW plant, transmission", 31354907, 32387813, 630),
        ("GPL Loan 1/2010", "Infrastructure development, SCADA", 39551747, 30856583, 630),
        ("GPL Loan 1/2011", "15.6MW plant", 18927795, 20046426, 630),
        ("GPL Loan 1/2012", "26MW plant", 26000000, 27392809, 630),
        ("GPL Loan 1/2013", "Power infrastructure", 23099274, 24270950, 630),
        ("GPL Loan 1/2014", "Power infrastructure", 12065000, 12758142, 630),
        ("GPL Loan 1/2020", "46MW Dual-Fuel", 5358417, 5637679, 630),
        ("GPL Loan 2/2020", "Power infrastructure", 21000000, 22122957, 630),
    ]

    for loan in gpl_loans:
        c.execute("INSERT INTO gpl_loans VALUES (NULL,?,?,?,?,?)", loan)

    # =========================================================================
    # Rebuild the FTS search index with curated data
    # =========================================================================
    c.execute("DROP TABLE IF EXISTS curated_search")
    c.execute("""
        CREATE VIRTUAL TABLE curated_search USING fts5(
            sector, agency_code, agency_name, programme, line_item,
            expenditure_type, notes, all_text,
            tokenize='porter unicode61'
        )
    """)

    # Index budget allocations
    for row in c.execute("SELECT sector, agency_code, agency_name, programme, line_item, expenditure_type, notes FROM budget_allocations").fetchall():
        all_text = " ".join(str(x) for x in row if x)
        c.execute("INSERT INTO curated_search VALUES (?,?,?,?,?,?,?,?)", (*row, all_text))

    # Index project profiles
    for row in c.execute("SELECT sector, agency_code, agency_name, programme, project_title, status, description FROM capital_project_profiles").fetchall():
        all_text = " ".join(str(x) for x in row if x)
        c.execute("INSERT INTO curated_search VALUES (?,?,?,?,?,?,?,?)", (*row, all_text))

    # Index performance indicators
    for row in c.execute("SELECT sector, agency_code, '', programme, indicator, '', '' FROM performance_indicators").fetchall():
        all_text = " ".join(str(x) for x in row if x)
        c.execute("INSERT INTO curated_search VALUES (?,?,?,?,?,?,?,?)", (*row, all_text))

    conn.commit()
    print("Curated tables built successfully!")


def print_summary(conn):
    c = conn.cursor()
    print(f"\n{'='*60}")
    print("CURATED DATABASE SUMMARY")
    print(f"{'='*60}")

    for table in ["target_agencies", "budget_allocations", "capital_project_profiles", "performance_indicators", "gpl_loans"]:
        count = c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"  {table}: {count} records")

    print(f"\nBudget allocations by sector:")
    for row in c.execute("SELECT sector, COUNT(*) FROM budget_allocations GROUP BY sector"):
        print(f"  {row[0]}: {row[1]} items")

    print(f"\nCapital project profiles by sector:")
    for row in c.execute("SELECT sector, COUNT(*) FROM capital_project_profiles GROUP BY sector"):
        print(f"  {row[0]}: {row[1]} projects")

    # Total 2026 budgets by sector
    print(f"\nTotal 2026 Budget by sector (G$'000, totals only):")
    for row in c.execute("""
        SELECT sector, SUM(budget_2026) FROM budget_allocations
        WHERE expenditure_type = 'total' GROUP BY sector
    """):
        print(f"  {row[0]}: G${row[1]:,.0f}'000")


if __name__ == "__main__":
    conn = sqlite3.connect(DB_PATH)
    build_curated_tables(conn)
    print_summary(conn)
    conn.close()
