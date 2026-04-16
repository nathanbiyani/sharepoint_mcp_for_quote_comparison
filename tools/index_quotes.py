"""Index quote PDFs from SharePoint document library into a SharePoint list.

For each PDF in the document library:
  1. Download the PDF via Graph API
  2. Extract structured data via Azure Document Intelligence
  3. Upsert a row in the 'indexed_quotes' SharePoint list

Run once after uploading new PDFs, or periodically to keep the index current.

Usage:
    python -m tools.index_quotes
"""

import asyncio
import json
import logging
import os
import sys

from dotenv import load_dotenv

# Add project root to path so we can import from src/
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.sharepoint_client import SharePointClient
from src.document_intelligence import DocumentIntelligenceClient

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


SP_HOST = _require_env("SHAREPOINT_HOST")
SP_SITE_PATH = _require_env("SHAREPOINT_SITE_PATH")
SP_LIST_NAME = _require_env("SHAREPOINT_LIST_NAME")
DOC_INTEL_ENDPOINT = _require_env("CONTENT_UNDERSTANDING_ENDPOINT")


async def main():
    sp = SharePointClient(
        sharepoint_host=SP_HOST,
        site_path=SP_SITE_PATH,
        list_name=SP_LIST_NAME,
    )
    di = DocumentIntelligenceClient(endpoint=DOC_INTEL_ENDPOINT)

    try:
        # 1. List PDFs in the document library
        logger.info("Listing PDFs in SharePoint document library...")
        files = await sp.list_documents()
        pdf_files = [f for f in files if f["name"].lower().endswith(".pdf")]
        logger.info("Found %d PDF files", len(pdf_files))

        if not pdf_files:
            logger.warning("No PDFs found in the document library.")
            return

        # 2. Get existing indexed quotes to avoid re-processing
        logger.info("Checking existing indexed quotes...")
        existing_items = await sp.get_all_list_items()
        existing_quotes = {
            item.get("Title", ""): item.get("_item_id")
            for item in existing_items
        }
        logger.info("Found %d already-indexed quotes", len(existing_quotes))

        # 3. Process each PDF
        indexed = 0
        skipped = 0
        failed = 0

        for f in pdf_files:
            file_name = f["name"]

            # Try to extract quote number from filename (PRC QWAQ##### ...)
            parts = file_name.split()
            possible_qnum = parts[1] if len(parts) > 1 else ""

            if possible_qnum in existing_quotes:
                logger.info("  SKIP: %s (already indexed)", file_name)
                skipped += 1
                continue

            logger.info("  Processing: %s ...", file_name)
            try:
                # Download
                pdf_bytes = await sp.download_file(file_name)
                logger.info("    Downloaded %d bytes", len(pdf_bytes))

                # Extract via Document Intelligence
                quote = di.extract_quote(pdf_bytes)
                logger.info(
                    "    Extracted: %s / %s / %d items / $%.2f",
                    quote["quote_number"],
                    quote["customer_name"],
                    len(quote["line_items"]),
                    quote["grand_total"],
                )

                # Build SharePoint list fields
                fields = {
                    "Title": quote["quote_number"],
                    "Account_Number": quote["account_number"],
                    "Customer_Name": quote["customer_name"],
                    "Project_Name": quote["project_name"],
                    "Quote_Date": quote["quote_date"],
                    "Grand_Total": str(quote["grand_total"]),
                    "Line_Items": json.dumps(quote["line_items"]),
                    "Source_File": file_name,
                }

                # Check if this quote_number already exists (by content, not filename)
                if quote["quote_number"] in existing_quotes:
                    item_id = existing_quotes[quote["quote_number"]]
                    await sp.update_list_item(item_id, fields)
                    logger.info("    Updated existing list item")
                else:
                    await sp.create_list_item(fields)
                    logger.info("    Created new list item")

                indexed += 1

            except Exception as e:
                logger.error("    FAILED: %s — %s", file_name, e)
                failed += 1

        # Summary
        logger.info("")
        logger.info("=" * 50)
        logger.info("Indexing complete:")
        logger.info("  Indexed:  %d", indexed)
        logger.info("  Skipped:  %d (already indexed)", skipped)
        logger.info("  Failed:   %d", failed)
        logger.info("  Total:    %d PDFs", len(pdf_files))

    finally:
        await sp.close()
        di.close()


if __name__ == "__main__":
    asyncio.run(main())
