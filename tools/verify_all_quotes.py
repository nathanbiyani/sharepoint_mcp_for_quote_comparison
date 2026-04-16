"""Comprehensive verification: compare ALL SharePoint indexed line items against source data.

For synthetic quotes: compare against the generator's defined data.
For the real quote (QWAQ22453): compare against the PDF extraction output.
"""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv()
from src.sharepoint_client import SharePointClient

# Expected data from generate_quotes.py definitions
# Format: {quote_number: {part_number: (qty, unit_price), ...}}
# For quotes with multiple groups, parts may repeat with different qtys

EXPECTED = {
    "QWAQ22453": {
        # Behavioral Medicine group
        ("P0100HPL1D00", 84.00, 69): 5796.00,
        ("P0700HPL1B00", 256.00, 2): 512.00,
        ("P0101HPL1A00", 33.00, 69): 2277.00,
        ("P2549A03", 49.84, 2): 99.68,
        ("P0600HPL1B00", 185.00, 2): 370.00,
        ("P0300HPL1C00", 69.00, 50): 3450.00,
        ("P0301HPL1B00", 7.00, 50): 350.00,
        ("P2536A0701", 728.00, 3): 2184.00,
        ("P2537C0101", 29.55, 2): 59.10,
        ("P2519NNC3B24", 1775.82, 1): 1775.82,
        ("P2519NNCFA00", 84.46, 1): 84.46,
        ("P2521B02", 720.27, 1): 720.27,
        ("P25HPL006", 219.00, 35): 7665.00,
        ("P2570IMPLSERV", 208.58, 19): 3963.02,
        ("P2570PMSERVICE", 304.00, 3): 912.00,
        ("P25NNC411-HRLY", 405.00, 6): 2430.00,
        ("RPLMAPSM", 7000.00, 1): 7000.00,
        ("P0700HPLSM", 1916.00, 1): 1916.00,
        ("P2570A0003", 46925.00, 1): 46925.00,
        # Med-Surg group
        ("P0100HPL1D00", 84.00, 73): 6132.00,
        ("P0700HPL1B00", 256.00, 3): 768.00,
        ("P2549A03", 49.84, 3): 149.52,
        ("P0600HPL1B00", 185.00, 2): 370.00,  # dup qty with BM
        ("P0300HPL1C00", 69.00, 50): 3450.00,  # dup
        ("P0301HPL1B00", 7.00, 50): 350.00,  # dup
        ("P2536A0701", 728.00, 3): 2184.00,  # dup
        ("P2537C0101", 29.55, 2): 59.10,  # dup
        ("P2519NNC3B24", 1775.82, 1): 1775.82,  # dup
        ("P2519NNCFA00", 84.46, 1): 84.46,  # dup
        ("P2521B02", 720.27, 1): 720.27,  # dup
        ("P25HPL006", 219.00, 37): 8103.00,
        ("P2570IMPLSERV", 208.58, 20): 4171.60,
        ("P2570PMSERVICE", 304.00, 3): 912.00,  # dup
        ("P25NNC411-HRLY", 405.00, 7): 2835.00,
        ("RPLMAPSM", 7000.00, 1): 7000.00,  # dup
        ("P0700HPLSM", 2046.00, 1): 2046.00,
        ("P2570A0003", 27127.00, 1): 27127.00,
        # Contingency
        ("P25PRJCONT1", 50000.00, 1): 50000.00,
    },
    "QWAQ22510": {
        # ICU
        ("P2500NNC3A00", 142.00, 32): 4544.00,
        ("P2500NNC4A00", 285.00, 32): 9120.00,
        ("P2501NNC1A00", 465.00, 8): 3720.00,
        ("P2502NNC1A00", 1285.00, 4): 5140.00,
        ("P2503NNC1B00", 178.00, 2): 356.00,
        ("P2536A0701", 728.00, 2): 1456.00,
        ("P2519NNC3B24", 1775.82, 1): 1775.82,
        ("P2521B02", 720.27, 1): 720.27,
        ("P25NNC003", 195.00, 32): 6240.00,
        ("P2570IMPLSERV", 208.58, 12): 2502.96,
        ("P2570PMSERVICE", 304.00, 2): 608.00,
        ("P25NNC411-HRLY", 405.00, 4): 1620.00,
        ("P2570A0003", 28500.00, 1): 28500.00,
        ("P25NNCSM01", 2840.00, 1): 2840.00,
        # PCU
        ("P2500NNC3A00", 142.00, 24): 3408.00,
        ("P2500NNC4A00", 285.00, 24): 6840.00,
        ("P2501NNC1A00", 465.00, 6): 2790.00,
        ("P2502NNC1A00", 1285.00, 2): 2570.00,
        ("P2503NNC1B00", 178.00, 2): 356.00,
        ("P2536A0701", 728.00, 2): 1456.00,
        ("P25NNC003", 195.00, 24): 4680.00,
        ("P2570IMPLSERV", 208.58, 10): 2085.80,
        ("P2570PMSERVICE", 304.00, 2): 608.00,
        ("P25NNC411-HRLY", 405.00, 3): 1215.00,
        ("P2570A0003", 21200.00, 1): 21200.00,
        ("P25NNCSM01", 2180.00, 1): 2180.00,
    },
    "QWAQ22587": {
        ("P0100HPL1D00", 84.00, 45): 3780.00,
        ("P0700HPL1B00", 256.00, 2): 512.00,
        ("P0101HPL1A00", 33.00, 45): 1485.00,
        ("P2549A03", 49.84, 2): 99.68,
        ("P0600HPL1B00", 185.00, 2): 370.00,
        ("P0300HPL1C00", 69.00, 40): 2760.00,
        ("P0301HPL1B00", 7.00, 40): 280.00,
        ("P2536A0701", 728.00, 2): 1456.00,
        ("P2537C0101", 29.55, 1): 29.55,
        ("P2519NNC3B24", 1775.82, 1): 1775.82,
        ("P2519NNCFA00", 84.46, 1): 84.46,
        ("P2521B02", 720.27, 1): 720.27,
        ("P25HPL006", 219.00, 22): 4818.00,
        ("P2570IMPLSERV", 208.58, 15): 3128.70,
        ("P2570PMSERVICE", 304.00, 2): 608.00,
        ("P25NNC411-HRLY", 405.00, 5): 2025.00,
        ("RPLMAPSM", 7000.00, 1): 7000.00,
        ("P0700HPLSM", 1540.00, 1): 1540.00,
        ("P2570A0003", 32750.00, 1): 32750.00,
    },
    "QWAQ22601": {
        # OR
        ("P0100HPL1D00", 79.00, 48): 3792.00,
        ("P0700HPL1B00", 248.00, 3): 744.00,
        ("P0101HPL1A00", 31.00, 48): 1488.00,
        ("P2549A03", 49.84, 3): 149.52,
        ("P0600HPL1B00", 175.00, 3): 525.00,
        ("P0300HPL1C00", 65.00, 60): 3900.00,
        ("P0301HPL1B00", 7.00, 60): 420.00,
        ("P2536A0701", 728.00, 4): 2912.00,
        ("P2537C0101", 29.55, 2): 59.10,
        ("P2519NNC3B24", 1775.82, 2): 3551.64,
        ("P2519NNCFA00", 84.46, 2): 168.92,
        ("P2521B02", 720.27, 1): 720.27,
        ("P25HPL006", 215.00, 24): 5160.00,
        ("P2570IMPLSERV", 195.00, 18): 3510.00,
        ("P2570PMSERVICE", 295.00, 3): 885.00,
        ("P25NNC411-HRLY", 395.00, 5): 1975.00,
        ("RPLMAPSM", 7000.00, 1): 7000.00,
        ("P0700HPLSM", 2250.00, 1): 2250.00,
        ("P2570A0003", 38500.00, 1): 38500.00,
        # PACU
        ("P0100HPL1D00", 79.00, 28): 2212.00,
        ("P0700HPL1B00", 248.00, 1): 248.00,
        ("P0101HPL1A00", 31.00, 28): 868.00,
        ("P2549A03", 49.84, 1): 49.84,
        ("P25HPL006", 215.00, 14): 3010.00,
        ("P2570IMPLSERV", 195.00, 8): 1560.00,
        ("P2570PMSERVICE", 295.00, 1): 295.00,
        ("P25NNC411-HRLY", 395.00, 3): 1185.00,
        ("P2570A0003", 18200.00, 1): 18200.00,
    },
}

# Compute expected grand totals
EXPECTED_TOTALS = {
    "QWAQ22453": 206727.12,
    "QWAQ22510": 118531.85,
    "QWAQ22587": 65222.48,
    "QWAQ22601": 105338.29,
    "QWAQ22634": 203149.75,
    "QWAQ22671": 66715.09,
    "QWAQ22715": 116838.60,
    "QWAQ22748": 83862.00,
    "QWAQ22789": 470900.00,
}

EXPECTED_LINE_COUNTS = {
    "QWAQ22453": 38,  # 19 BM + 18 MS + 1 contingency
    "QWAQ22510": 26,  # 14 ICU + 12 PCU
    "QWAQ22587": 19,
    "QWAQ22601": 28,  # 19 OR + 9 PACU
    "QWAQ22634": 17,  # 16 MS + 1 contingency
    "QWAQ22671": 21,
    "QWAQ22715": 24,
    "QWAQ22748": 27,  # 18 ONC + 9 INF
    "QWAQ22789": 12,  # 11 OR + 1 contingency
}


async def main():
    sp = SharePointClient(
        sharepoint_host=os.environ['SHAREPOINT_HOST'],
        site_path=os.environ['SHAREPOINT_SITE_PATH'],
        list_name='indexed_quotes',
    )
    items = await sp.get_all_list_items()
    await sp.close()

    total_issues = 0

    for row in sorted(items, key=lambda x: x.get("Title", "")):
        qnum = row.get("Title", "")
        cust = row.get("Customer_Name", "")
        acct = row.get("Account_Number", "")
        gt_str = row.get("Grand_Total", "0")
        gt = float(gt_str) if gt_str else 0.0

        li_raw = row.get("Line_Items", "[]")
        try:
            li = json.loads(li_raw) if isinstance(li_raw, str) else li_raw
        except:
            li = []

        print(f"\n{'='*80}")
        print(f"QUOTE: {qnum}  |  {cust}  |  Acct: {acct}")
        print(f"{'='*80}")

        issues = []

        # Check grand total
        expected_gt = EXPECTED_TOTALS.get(qnum)
        if expected_gt is not None:
            if abs(gt - expected_gt) > 0.02:
                issues.append(f"  GRAND TOTAL MISMATCH: SharePoint=${gt:.2f} vs Expected=${expected_gt:.2f}")
            else:
                print(f"  Grand Total: ${gt:.2f} ✓")
        else:
            print(f"  Grand Total: ${gt:.2f} (no expected value to check)")

        # Check line item count
        expected_count = EXPECTED_LINE_COUNTS.get(qnum)
        if expected_count is not None:
            if len(li) != expected_count:
                issues.append(f"  LINE ITEM COUNT: SharePoint={len(li)} vs Expected={expected_count}")
            else:
                print(f"  Line Items: {len(li)} ✓")

        # For quotes with detailed expected data, check each line item
        expected_items = EXPECTED.get(qnum)
        if expected_items:
            # Build lookup from SharePoint data
            sp_items = [(it["part_number"], it["unit_price"], it["qty"], it["extended"]) for it in li]

            matched = 0
            price_mismatches = []
            qty_mismatches = []
            missing = []

            for (pn, price, qty), ext in expected_items.items():
                # Find matching item in SP data
                found = False
                for sp_pn, sp_price, sp_qty, sp_ext in sp_items:
                    # Clean part numbers for comparison
                    clean_sp_pn = ''.join(c for c in sp_pn if c.isalnum())
                    clean_pn = ''.join(c for c in pn if c.isalnum())
                    if clean_sp_pn == clean_pn and sp_qty == qty:
                        found = True
                        if abs(sp_price - price) > 0.02:
                            price_mismatches.append(
                                f"    {pn} qty={qty}: price SP=${sp_price:.2f} vs Expected=${price:.2f}"
                            )
                        elif abs(sp_ext - ext) > 0.10:
                            price_mismatches.append(
                                f"    {pn} qty={qty}: extended SP=${sp_ext:.2f} vs Expected=${ext:.2f}"
                            )
                        else:
                            matched += 1
                        break
                if not found:
                    missing.append(f"    {pn} qty={qty} @ ${price:.2f}")

            total_expected = len(expected_items)
            print(f"  Detailed check: {matched}/{total_expected} items matched perfectly")

            if price_mismatches:
                issues.append("  PRICE MISMATCHES:")
                issues.extend(price_mismatches)
            if missing:
                issues.append("  MISSING FROM SHAREPOINT:")
                issues.extend(missing)
        else:
            # Just do a sanity check on the line items
            print(f"  (No detailed expected data - checking structure only)")
            bad = [it for it in li if not it.get("part_number") or it.get("qty", 0) == 0]
            if bad:
                issues.append(f"  {len(bad)} items with missing part_number or zero qty")
            else:
                print(f"  All {len(li)} items have part numbers and quantities ✓")

        if issues:
            print("\n  ⚠ ISSUES FOUND:")
            for iss in issues:
                print(iss)
            total_issues += len(issues)
        else:
            print("  ALL CHECKS PASSED ✓")

    print(f"\n{'='*80}")
    print(f"SUMMARY: {'ALL QUOTES VERIFIED ✓' if total_issues == 0 else f'{total_issues} ISSUES FOUND'}")
    print(f"{'='*80}")


if __name__ == "__main__":
    asyncio.run(main())
