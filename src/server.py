"""Quote QA MCP Server.

Exposes tools for a QA agent to review Hillrom medical-device quotes:
  1. generate_qa_report  — single-call PDF extraction + full comparison report
  2. refresh_corpus      — force-reload the quote index from SharePoint
"""

import json
import logging
import os

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP

from src.sharepoint_client import SharePointClient
from src.document_intelligence import DocumentIntelligenceClient

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
SP_HOST = os.environ.get("SHAREPOINT_HOST")
SP_SITE_PATH = os.environ.get("SHAREPOINT_SITE_PATH")
SP_LIST_NAME = os.environ.get("SHAREPOINT_LIST_NAME")
DOC_INTEL_ENDPOINT = os.environ.get("CONTENT_UNDERSTANDING_ENDPOINT")

# ---------------------------------------------------------------------------
# MCP server + clients
# ---------------------------------------------------------------------------
mcp = FastMCP(
    "Quote QA Server",
    instructions=(
        "QA tools for reviewing Hillrom medical-device quotes. "
        "Use generate_qa_report to extract a quote PDF and get a complete "
        "comparison report with pre-computed tables ready to render. "
        "Use refresh_corpus to reload the index after adding new quotes."
    ),
    host="0.0.0.0",
    port=8000,
    streamable_http_path="/mcp/",
)

sp_client = SharePointClient(
    sharepoint_host=SP_HOST,
    site_path=SP_SITE_PATH,
    list_name=SP_LIST_NAME,
)

doc_intel = DocumentIntelligenceClient(endpoint=DOC_INTEL_ENDPOINT)

# ---------------------------------------------------------------------------
# In-memory cache
# ---------------------------------------------------------------------------
_corpus_cache: list[dict] | None = None


async def _load_corpus(force: bool = False) -> list[dict]:
    """Load indexed quotes from the SharePoint list."""
    global _corpus_cache
    if _corpus_cache is None or force:
        raw_items = await sp_client.get_all_list_items()
        _corpus_cache = []
        for item in raw_items:
            line_items_raw = item.get("Line_Items", "[]")
            try:
                line_items = json.loads(line_items_raw) if isinstance(line_items_raw, str) else line_items_raw
            except (json.JSONDecodeError, TypeError):
                line_items = []

            _corpus_cache.append({
                "quote_number": item.get("Title", ""),
                "account_number": item.get("Account_Number", ""),
                "customer_name": item.get("Customer_Name", ""),
                "project_name": item.get("Project_Name", ""),
                "quote_date": item.get("Quote_Date", ""),
                "grand_total": float(item.get("Grand_Total", 0) or 0),
                "line_items": line_items,
            })
        logger.info("Loaded %d indexed quotes from SharePoint", len(_corpus_cache))
    return _corpus_cache


# ---------------------------------------------------------------------------
# MCP Tools
# ---------------------------------------------------------------------------

@mcp.tool()
async def refresh_corpus() -> str:
    """Force-refresh the quote corpus cache from SharePoint.

    Call this after running the indexing script to pick up new quotes.

    Returns:
        Confirmation with the number of quotes loaded.
    """
    corpus = await _load_corpus(force=True)
    return f"Corpus refreshed. Loaded {len(corpus)} indexed quotes."


@mcp.tool()
async def generate_qa_report(
    file_name: str,
) -> str:
    """Extract a new quote PDF and generate a complete QA comparison report.

    This is the preferred single-call tool for reviewing a quote. It:
    1. Extracts the new quote from the PDF
    2. Compares pricing against the same customer's prior quotes
    3. Compares pricing against every other customer
    4. Identifies scope differences (missing / new items)

    All differences, percentages, and status flags are pre-computed.
    Just render the returned tables as-is.

    Args:
        file_name: The PDF file name in the SharePoint document library
            (e.g. "PRC QWAQ22999 CHRISTUS SOUTHERN NEW MEXICO.pdf").

    Returns:
        JSON object with:
        - quote_overview: summary of the new quote
        - same_customer_table: rows ready to render for same-customer comparison
        - cross_customer_table: rows ready to render for cross-customer comparison
        - other_customer_names: list of other customer names (use as column headers)
        - scope_differences: items missing from or new in this quote
    """
    # --- Step 1: Extract the new quote ---
    logger.info("generate_qa_report: downloading '%s'...", file_name)
    pdf_bytes = await sp_client.download_file(file_name)
    quote = doc_intel.extract_quote(pdf_bytes)

    new_line_items = quote.get("line_items", [])
    new_account = quote.get("account_number", "")
    new_pn_set = {item["part_number"] for item in new_line_items}

    # Build a lookup from part_number -> new quote line item
    new_by_pn = {item["part_number"]: item for item in new_line_items}

    # --- Step 2: Gather historical data ---
    corpus = await _load_corpus()

    same_customer_entries: dict[str, list] = {}  # pn -> [entries]
    other_customer_entries: dict[str, dict[str, list]] = {}  # cust -> pn -> [entries]
    same_customer_all_pns: set[str] = set()  # all part numbers ever sold to this customer

    for q in corpus:
        is_same = q["account_number"] == new_account
        for item in q.get("line_items", []):
            pn = item.get("part_number", "")
            entry = {
                "unit_price": item.get("unit_price", 0),
                "description": item.get("description", ""),
                "quote_number": q.get("quote_number", ""),
                "customer_name": q.get("customer_name", ""),
            }
            if is_same:
                same_customer_all_pns.add(pn)
                if pn in new_pn_set:
                    same_customer_entries.setdefault(pn, []).append(entry)
            else:
                if pn in new_pn_set:
                    cust = q.get("customer_name", "Unknown")
                    other_customer_entries.setdefault(cust, {}).setdefault(pn, []).append(entry)

    # --- Step 3: Build same-customer table rows ---
    same_customer_rows = []
    for item in new_line_items:
        pn = item["part_number"]
        new_price = item["unit_price"]
        desc = item["description"]
        entries = same_customer_entries.get(pn, [])

        if entries:
            prices = [e["unit_price"] for e in entries]
            avg_price = round(sum(prices) / len(prices), 2)
            num_quotes = len({e["quote_number"] for e in entries})
            diff = round(new_price - avg_price, 2)
            pct = round((diff / avg_price) * 100, 1) if avg_price else 0.0

            if abs(pct) <= 5:
                status = "✅ Match"
            elif pct > 5:
                status = "⚠ Above"
            else:
                status = "▼ Below"

            if diff > 0:
                diff_str = f"+${diff:.2f} (+{pct}%)"
            elif diff < 0:
                diff_str = f"-${abs(diff):.2f} ({pct}%)"
            else:
                diff_str = "$0.00 (0%)"

            same_customer_rows.append({
                "product": desc,
                "new_price": f"${new_price:.2f}",
                "customer_avg": f"${avg_price:.2f}",
                "num_prior_quotes": num_quotes,
                "difference": diff_str,
                "status": status,
            })
        else:
            same_customer_rows.append({
                "product": desc,
                "new_price": f"${new_price:.2f}",
                "customer_avg": "—",
                "num_prior_quotes": 0,
                "difference": "—",
                "status": "🆕 New",
            })

    # --- Step 4: Build cross-customer table rows ---
    other_names = sorted(other_customer_entries.keys())

    # Compute averages per other customer per part number
    other_avgs: dict[str, dict[str, float]] = {}  # cust -> pn -> avg
    for cust, pn_map in other_customer_entries.items():
        other_avgs[cust] = {}
        for pn, entries in pn_map.items():
            prices = [e["unit_price"] for e in entries]
            other_avgs[cust][pn] = round(sum(prices) / len(prices), 2)

    cross_customer_rows = []
    for item in new_line_items:
        pn = item["part_number"]
        new_price = item["unit_price"]
        desc = item["description"]

        row: dict = {
            "product": desc,
            "new_price": f"${new_price:.2f}",
        }

        # Add each other customer's avg
        cust_prices = {}
        for cust in other_names:
            avg = other_avgs.get(cust, {}).get(pn)
            if avg is not None:
                row[cust] = f"${avg:.2f}"
                cust_prices[cust] = avg
            else:
                row[cust] = "—"

        # Compute status
        if not cust_prices:
            row["status"] = "🆕 No comparison"
        elif len(cust_prices) == 1:
            cust_name = list(cust_prices.keys())[0]
            avg = list(cust_prices.values())[0]
            pct = ((new_price - avg) / avg) * 100 if avg else 0
            if abs(pct) <= 3:
                row["status"] = f"✅ In line with {cust_name}"
            elif pct > 3:
                row["status"] = f"⚠ Above {cust_name}"
            else:
                row["status"] = f"▼ Below {cust_name}"
        else:
            above = [c for c, a in cust_prices.items() if new_price > a * 1.03]
            below = [c for c, a in cust_prices.items() if new_price < a * 0.97]
            in_line = [c for c, a in cust_prices.items()
                       if a * 0.97 <= new_price <= a * 1.03]

            if len(above) == len(cust_prices):
                row["status"] = "⚠ Above all"
            elif len(below) == len(cust_prices):
                row["status"] = "▼ Below all"
            elif len(in_line) == len(cust_prices):
                row["status"] = "✅ In line"
            elif above and below:
                row["status"] = f"↕ Above {', '.join(above)}; below {', '.join(below)}"
            elif above:
                row["status"] = f"⚠ Above {', '.join(above)}"
            elif below:
                row["status"] = f"▼ Below {', '.join(below)}"
            else:
                row["status"] = "✅ In line"

        cross_customer_rows.append(row)

    # --- Step 5: Scope differences ---
    missing_from_new = []
    for pn in same_customer_all_pns:
        if pn not in new_pn_set:
            # Find a description from the corpus
            desc = pn
            for q in corpus:
                if q["account_number"] == new_account:
                    for li in q.get("line_items", []):
                        if li["part_number"] == pn:
                            desc = li["description"]
                            break
                    if desc != pn:
                        break
            missing_from_new.append(desc)

    new_items = []
    for pn in new_pn_set:
        if pn not in same_customer_all_pns:
            new_items.append(new_by_pn[pn]["description"])

    # Count prior quotes for header
    all_same_quote_nums = set()
    for entries in same_customer_entries.values():
        for e in entries:
            all_same_quote_nums.add(e["quote_number"])

    output = {
        "quote_overview": {
            "quote_number": quote.get("quote_number", ""),
            "customer_name": quote.get("customer_name", ""),
            "account_number": new_account,
            "project_name": quote.get("project_name", ""),
            "quote_date": quote.get("quote_date", ""),
            "grand_total": f"${quote.get('grand_total', 0):.2f}",
            "num_line_items": len(new_line_items),
        },
        "same_customer_table": {
            "num_prior_quotes": len(all_same_quote_nums),
            "rows": same_customer_rows,
        },
        "cross_customer_table": {
            "other_customer_names": other_names,
            "rows": cross_customer_rows,
        },
        "scope_differences": {
            "missing_from_new_quote": missing_from_new,
            "new_in_this_quote": new_items,
        },
    }

    return json.dumps(output, indent=2, default=str)


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    mcp.run(transport="streamable-http")
