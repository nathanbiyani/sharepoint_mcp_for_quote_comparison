"""Azure Document Intelligence client for extracting structured data from quote PDFs.

Uses the prebuilt-layout model to get text, tables, and key-value pairs.
Auth: MSAL refresh token if available, otherwise DefaultAzureCredential.
"""

import json
import logging
import os
import re
import time
from typing import Any

import httpx
import msal
from azure.identity import DefaultAzureCredential

logger = logging.getLogger(__name__)

_DOC_INTEL_SCOPE = "https://cognitiveservices.azure.com/.default"
_MSAL_DOC_INTEL_SCOPES = ["https://cognitiveservices.azure.com/.default"]
_AZ_CLI_APP_ID = "04b07795-8ddb-461a-bbee-02f9e1bf7b46"


class DocumentIntelligenceClient:
    """Extracts structured quote data from PDF bytes via Azure Document Intelligence."""

    def __init__(self, endpoint: str) -> None:
        self.endpoint = endpoint.rstrip("/")
        self._http = httpx.Client(timeout=120)

        # Use same auth strategy as SharePoint client
        self._refresh_token = os.environ.get("MSAL_REFRESH_TOKEN")
        self._tenant_id = os.environ.get("AZURE_TENANT_ID", "")
        if self._refresh_token and self._tenant_id:
            self._msal_app = msal.PublicClientApplication(
                _AZ_CLI_APP_ID,
                authority=f"https://login.microsoftonline.com/{self._tenant_id}",
            )
            self._auth_mode = "refresh_token"
            logger.info("DocIntel auth: MSAL refresh token")
        else:
            self._credential = DefaultAzureCredential()
            self._auth_mode = "default"
            logger.info("DocIntel auth: DefaultAzureCredential")

    def _get_token(self) -> str:
        if self._auth_mode == "refresh_token":
            result = self._msal_app.acquire_token_by_refresh_token(
                self._refresh_token, scopes=_MSAL_DOC_INTEL_SCOPES
            )
            if "access_token" not in result:
                raise RuntimeError(
                    f"DocIntel refresh token auth failed: {result.get('error_description', result)}"
                )
            if "refresh_token" in result:
                self._refresh_token = result["refresh_token"]
            return result["access_token"]
        else:
            return self._credential.get_token(_DOC_INTEL_SCOPE).token

    # ------------------------------------------------------------------
    # Raw Document Intelligence call
    # ------------------------------------------------------------------

    def analyze_pdf(self, pdf_bytes: bytes) -> dict[str, Any]:
        """Submit a PDF to Document Intelligence and return the analyzeResult."""
        token = self._get_token()
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/pdf",
        }
        url = (
            f"{self.endpoint}/documentintelligence/documentModels/"
            "prebuilt-layout:analyze?api-version=2024-11-30"
        )
        resp = self._http.post(url, headers=headers, content=pdf_bytes)
        if resp.status_code != 202:
            raise RuntimeError(
                f"Document Intelligence returned {resp.status_code}: {resp.text[:500]}"
            )

        operation_url = resp.headers.get("Operation-Location", "")
        poll_headers = {"Authorization": f"Bearer {token}"}

        for _ in range(60):
            time.sleep(3)
            poll = self._http.get(operation_url, headers=poll_headers)
            result = poll.json()
            status = result.get("status", "unknown")
            if status == "succeeded":
                return result.get("result", result).get(
                    "analyzeResult", result.get("analyzeResult", {})
                )
            if status == "failed":
                raise RuntimeError(f"Document Intelligence analysis failed: {result}")

        raise TimeoutError("Document Intelligence polling timed out")

    # ------------------------------------------------------------------
    # Parse into structured quote data
    # ------------------------------------------------------------------

    def extract_quote(self, pdf_bytes: bytes) -> dict[str, Any]:
        """Extract a structured quote dict from PDF bytes.

        Returns:
            {
                "quote_number": str,
                "account_number": str,
                "customer_name": str,
                "project_name": str,
                "quote_date": str,
                "grand_total": float,
                "line_items": [{part_number, description, qty, unit_price, extended}, ...],
            }
        """
        ar = self.analyze_pdf(pdf_bytes)
        content = ar.get("content", "")
        tables = ar.get("tables", [])

        quote = {
            "quote_number": "",
            "account_number": "",
            "customer_name": "",
            "project_name": "",
            "quote_date": "",
            "expiration_date": "",
            "grand_total": 0.0,
            "line_items": [],
        }

        # --- Extract metadata from key-value tables (first few tables) ---
        for table in tables:
            cols = table.get("columnCount", 0)
            if cols != 2:
                continue
            cells = table.get("cells", [])
            grid = {}
            for cell in cells:
                grid[(cell["rowIndex"], cell["columnIndex"])] = cell.get("content", "").strip()

            for r in range(table.get("rowCount", 0)):
                key = grid.get((r, 0), "").lower().rstrip(":")
                val = grid.get((r, 1), "")
                if "quote number" in key:
                    quote["quote_number"] = val
                elif "account number" in key:
                    quote["account_number"] = val
                elif "jde number" in key and not quote["account_number"]:
                    quote["account_number"] = val
                elif "quote date" in key:
                    quote["quote_date"] = val
                elif "expiration" in key:
                    quote["expiration_date"] = val
                elif "prepared by" in key:
                    quote["prepared_by"] = val
                elif "quote grand total" in key:
                    quote["grand_total"] = _parse_currency(val)
                elif "total tax" in key:
                    quote["total_tax"] = _parse_currency(val)

        # --- Extract project name from content ---
        lines = content.split("\n")
        for i, line in enumerate(lines):
            if "project name" in line.lower():
                # Next non-empty line is usually the project name
                for j in range(i + 1, min(i + 3, len(lines))):
                    candidate = lines[j].strip()
                    if candidate and "hillrom" not in candidate.lower():
                        quote["project_name"] = candidate
                        break
                break

        # --- Extract customer name from Sold To blocks ---
        _extract_customer_name(content, quote)

        # --- Extract line items from 5-column tables ---
        for table in tables:
            cols = table.get("columnCount", 0)
            if cols < 4:
                continue

            cells = table.get("cells", [])
            grid = {}
            for cell in cells:
                grid[(cell["rowIndex"], cell["columnIndex"])] = cell.get("content", "").strip()

            rows = table.get("rowCount", 0)
            # Check if header row has Qty/Part/Description/Unit/Extended
            header_text = " ".join(
                grid.get((0, c), "").lower() for c in range(cols)
            )
            if "qty" not in header_text or "part" not in header_text:
                continue

            for r in range(1, rows):
                qty_str = grid.get((r, 0), "").strip()
                part = grid.get((r, 1), "").strip()
                desc = grid.get((r, 2), "").strip()
                unit_str = grid.get((r, 3), "").strip()
                ext_str = grid.get((r, cols - 1), "").strip()

                # Skip group headers, subtotal rows, empty rows
                if not qty_str or not part or part.lower() == "group":
                    continue
                if "subtotal" in desc.lower():
                    continue

                qty = _parse_int(qty_str)
                unit_price = _parse_currency(unit_str)
                extended = _parse_currency(ext_str)

                if qty > 0 and part:
                    # Clean part numbers that may have OCR artifacts
                    clean_part = re.sub(r'[^A-Za-z0-9\-]', '', part)
                    quote["line_items"].append({
                        "part_number": clean_part or part,
                        "description": desc,
                        "qty": qty,
                        "unit_price": unit_price,
                        "extended": extended,
                    })

        # If grand_total wasn't found in a table, try regex on content
        if quote["grand_total"] == 0.0:
            m = re.search(r'Quote Grand Total\s*\$?([\d,]+\.?\d*)', content)
            if m:
                quote["grand_total"] = _parse_currency(m.group(1))

        logger.info(
            "Extracted quote %s: %d line items, grand total $%.2f",
            quote["quote_number"], len(quote["line_items"]), quote["grand_total"],
        )
        return quote

    def close(self) -> None:
        self._http.close()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_currency(s: str) -> float:
    """Parse '$1,234.56' or '1234.56' to float."""
    if not s:
        return 0.0
    cleaned = re.sub(r'[^\d.]', '', s)
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def _parse_int(s: str) -> int:
    """Parse '69' or '69.0' to int."""
    try:
        return int(float(s))
    except (ValueError, TypeError):
        return 0


def _extract_customer_name(content: str, quote: dict) -> None:
    """Pull customer name from 'Sold To:' block in the content."""
    lines = content.split("\n")
    for i, line in enumerate(lines):
        if "sold to" in line.lower():
            # Grab the next few non-empty lines as address block
            addr_lines = []
            for j in range(i + 1, min(i + 6, len(lines))):
                txt = lines[j].strip()
                if not txt or "quote number" in txt.lower():
                    break
                addr_lines.append(txt)
            # First line that looks like a name (all caps, no numbers usually)
            for al in addr_lines:
                # Skip "FKA" lines, grab the actual hospital name
                if al.upper().startswith("FKA "):
                    continue
                if len(al) > 5:
                    quote["customer_name"] = al
                    break
            break
