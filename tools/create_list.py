"""Create the 'indexed_quotes' SharePoint list with the required columns.

Run once before indexing:
    python -m tools.create_list
"""

import asyncio
import logging
import os
import sys

from dotenv import load_dotenv

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.sharepoint_client import SharePointClient, GRAPH_BASE

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

def _require_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


SP_HOST = _require_env("SHAREPOINT_HOST")
SP_SITE_PATH = _require_env("SHAREPOINT_SITE_PATH")
LIST_NAME = _require_env("SHAREPOINT_LIST_NAME")

# Columns to add (Title is built-in, used for Quote_Number)
COLUMNS = [
    {"name": "Account_Number", "text": {"maxLength": 50}},
    {"name": "Customer_Name", "text": {"maxLength": 255}},
    {"name": "Project_Name", "text": {"maxLength": 255}},
    {"name": "Quote_Date", "text": {"maxLength": 20}},
    {"name": "Grand_Total", "text": {"maxLength": 20}},
    {"name": "Line_Items", "text": {"maxLength": 0, "allowMultipleLines": True}},
    {"name": "Source_File", "text": {"maxLength": 255}},
]


async def main():
    sp = SharePointClient(
        sharepoint_host=SP_HOST,
        site_path=SP_SITE_PATH,
        list_name=LIST_NAME,
    )

    try:
        site_id = await sp._get_site_id()
        headers = await sp._headers()
        headers["Content-Type"] = "application/json"

        # 1. Create the list
        logger.info("Creating list '%s'...", LIST_NAME)
        create_url = f"{GRAPH_BASE}/sites/{site_id}/lists"
        body = {
            "displayName": LIST_NAME,
            "list": {"template": "genericList"},
        }
        resp = await sp._http.post(create_url, headers=headers, json=body)
        if resp.status_code == 201:
            list_id = resp.json()["id"]
            logger.info("  Created list (id: %s)", list_id)
        elif resp.status_code == 409 or "nameAlreadyExists" in resp.text:
            logger.info("  List already exists, getting ID...")
            list_id = await sp._get_list_id(site_id)
        else:
            logger.error("  Failed to create list: %s %s", resp.status_code, resp.text[:300])
            return

        # 2. Add columns
        for col in COLUMNS:
            col_name = col["name"]
            logger.info("  Adding column '%s'...", col_name)
            col_url = f"{GRAPH_BASE}/sites/{site_id}/lists/{list_id}/columns"

            # Use multiline text for Line_Items (large JSON), single-line for others
            if col_name == "Line_Items":
                col_body = {
                    "name": col_name,
                    "text": {"allowMultipleLines": True, "maxLength": 0},
                }
            else:
                col_body = {
                    "name": col_name,
                    "text": col.get("text", {}),
                }

            resp = await sp._http.post(col_url, headers=headers, json=col_body)
            if resp.status_code == 201:
                logger.info("    Added")
            elif "nameAlreadyExists" in resp.text or resp.status_code == 409:
                logger.info("    Already exists, skipping")
            else:
                logger.warning("    Failed: %s %s", resp.status_code, resp.text[:200])

        logger.info("")
        logger.info("Done! List '%s' is ready.", LIST_NAME)
        logger.info("Title column = Quote_Number (built-in)")
        logger.info("Now run: python -m tools.index_quotes")

    finally:
        await sp.close()


if __name__ == "__main__":
    asyncio.run(main())
