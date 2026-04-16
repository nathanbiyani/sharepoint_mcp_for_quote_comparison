"""Generate a 10th 'test' quote with deliberate pricing anomalies for QA agent demo.

This quote is for CHRISTUS Southern NM (same customer as 3 corpus quotes).
The agent should catch these issues when comparing against the corpus:

ANOMALIES PLANTED:
1. P0100HPL1D00 (RTLS Anchor) at $95/ea — corpus range is $79-$86 (13% above max)
2. P0300HPL1C00 (Staff Tags) at $69/ea — consistent with CHRISTUS history ✓ (no flag)
3. P25HPL006 (RTLS SW) at $245/ea — corpus range is $215-$225 (9% above max)
4. P2570IMPLSERV (Implementation) at $265/hr — corpus range is $195-$210 (26% above max)
5. P25NNC411-HRLY (Clinical Services) at $405/hr — consistent with CHRISTUS ✓
6. Installation lump sum at $58,000 — higher than similar scope quotes
7. NO project contingency line — CHRISTUS's original quote had $50K contingency
8. New part P2560WIFI01 (Wifi Survey) not in any prior quote — agent should note this
9. HPL Locating Map at $9,500 — corpus range is $7,000-$7,500 (27% above max)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools.generate_quotes import (
    build_quote_pdf, _compute_group, _compute_quote, CAT
)

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "quotes")


def main():
    # Add the new Wifi Survey part to category map
    cat = dict(CAT)
    cat["P2560WIFI01"] = "Services(SV)"

    test_group = _compute_group("PRECISION LOCATING — REHABILITATION UNIT", [
        {"qty": 58, "part_number": "P0100HPL1D00", "description": "PL ANCHOR DWM3001C", "unit_price": 95.00},          # ANOMALY: $95 vs corpus $79-$86
        {"qty": 3,  "part_number": "P0700HPL1B00", "description": "HPL Locating Hub", "unit_price": 256.00},
        {"qty": 58, "part_number": "P0101HPL1A00", "description": "HPL ANCHOR CLEAR DOME COVER", "unit_price": 33.00},
        {"qty": 3,  "part_number": "P2549A03",     "description": "ENCLOSURE, ROOM BOX, ASSY", "unit_price": 49.84},
        {"qty": 2,  "part_number": "P0600HPL1B00", "description": "Staff Tag Charging Station Table", "unit_price": 185.00},
        {"qty": 40, "part_number": "P0300HPL1C00", "description": "Staff Tag (Ships in packages of 10)", "unit_price": 69.00},
        {"qty": 40, "part_number": "P0301HPL1B00", "description": "Staff Tag Clip (Ships in packages of 10)", "unit_price": 7.00},
        {"qty": 3,  "part_number": "P2536A0701",   "description": "COMM CABLE, 4PR, CAT6, PLENUM", "unit_price": 728.00},
        {"qty": 2,  "part_number": "P2537C0101",   "description": "RJ45 PLUG, 100 PACK, CAT6 & 5E", "unit_price": 29.55},
        {"qty": 1,  "part_number": "P2519NNC3B24", "description": "POE SWITCH NNC 24-PORT RUBY TECH", "unit_price": 1775.82},
        {"qty": 1,  "part_number": "P2519NNCFA00", "description": "FIBER OPTIC SFF GBIC", "unit_price": 84.46},
        {"qty": 1,  "part_number": "P2521B02",     "description": "UPS RKMT 2U 1440VA NON-SEISMIC", "unit_price": 720.27},
        {"qty": 30, "part_number": "P25HPL006",    "description": "RTLS NC INT. SW PER LOCATION", "unit_price": 245.00},   # ANOMALY: $245 vs corpus $215-$225
        {"qty": 18, "part_number": "P2570IMPLSERV", "description": "IMPLEMENTATION SERVICES", "unit_price": 265.00},        # ANOMALY: $265 vs corpus $195-$210
        {"qty": 3,  "part_number": "P2570PMSERVICE", "description": "PROJECT MANAGEMENT SERVICES", "unit_price": 304.00},
        {"qty": 5,  "part_number": "P25NNC411-HRLY", "description": "CLINICAL SERVICES", "unit_price": 405.00},
        {"qty": 1,  "part_number": "RPLMAPSM",     "description": "HPL Locating Map", "unit_price": 9500.00},              # ANOMALY: $9500 vs corpus $7000-$7500
        {"qty": 1,  "part_number": "P0700HPLSM",   "description": "HPL SMA", "unit_price": 1780.00},
        {"qty": 1,  "part_number": "P2560WIFI01",  "description": "WIFI SITE SURVEY & ASSESSMENT", "unit_price": 4500.00}, # ANOMALY: new SKU not in any prior quote
        {"qty": 1,  "part_number": "P2570A0003",   "description": "INSTALLATION BY HILLROM", "unit_price": 58000.00},      # ANOMALY: high install cost
    ], cat)
    # NOTE: No contingency group — ANOMALY vs original CHRISTUS quote

    quote = _compute_quote({
        "quote_number": "QWAQ22999",
        "quote_date": "3/15/2026",
        "expiration_date": "6/15/2026",
        "prepared_by": "Jack Arnold",
        "account_number": "601297",
        "customer_name": "CHRISTUS SOUTHERN NEW MEXICO",
        "fka": "FKA GERALD CHAMPION RMC",
        "address_line1": "2669 N SCENIC DR",
        "address_line2": "ALAMOGORDO, NM 88310-8700",
        "project_name": "PRECISION LOCATING FOR REHABILITATION UNIT",
        "groups": [test_group],
    })

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filename = "PRC QWAQ22999 CHRISTUS SOUTHERN NEW MEXICO.pdf"
    path = os.path.join(OUTPUT_DIR, filename)
    build_quote_pdf(quote, path)

    print(f"\nTest quote generated: {filename}")
    print(f"Grand Total: ${quote['grand_total']:,.2f}")
    print(f"Line Items: {len(test_group['items'])}")
    print(f"\nAnomalies planted for QA agent to catch:")
    print(f"  1. RTLS Anchors at $95/ea (corpus: $79-$86)")
    print(f"  2. RTLS Software at $245/loc (corpus: $215-$225)")
    print(f"  3. Implementation at $265/hr (corpus: $195-$210)")
    print(f"  4. HPL Locating Map at $9,500 (corpus: $7,000-$7,500)")
    print(f"  5. New SKU P2560WIFI01 not in any prior quote")
    print(f"  6. No project contingency (original CHRISTUS had $50K)")
    print(f"  7. High installation lump sum ($58K for ~30 locations)")
    print(f"\nUpload this PDF to SharePoint, then ask the agent to review it.")


if __name__ == "__main__":
    main()
