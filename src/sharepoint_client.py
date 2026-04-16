"""SharePoint client — reads lists and document libraries via Microsoft Graph.

Auth strategy (checked in order):
1. MSAL_REFRESH_TOKEN env var — cached refresh token (works in containers)
2. DefaultAzureCredential — az CLI locally, managed identity on Azure
"""

import json
import logging
import os
from typing import Any

import httpx
import msal
from azure.identity import DefaultAzureCredential

logger = logging.getLogger(__name__)

GRAPH_BASE = "https://graph.microsoft.com/v1.0"
GRAPH_SCOPE = "https://graph.microsoft.com/.default"
GRAPH_SCOPES_RESOURCE = ["https://graph.microsoft.com/.default"]
AZ_CLI_APP_ID = "04b07795-8ddb-461a-bbee-02f9e1bf7b46"


class SharePointClient:
    """Authenticates and queries SharePoint lists and document libraries."""

    def __init__(
        self,
        sharepoint_host: str,
        site_path: str,
        list_name: str,
    ) -> None:
        self.sharepoint_host = sharepoint_host
        self.site_path = site_path
        self.list_name = list_name
        self._http = httpx.AsyncClient(timeout=60)

        # Choose auth strategy
        self._refresh_token = os.environ.get("MSAL_REFRESH_TOKEN")
        self._tenant_id = os.environ.get("AZURE_TENANT_ID", "")
        if self._refresh_token and self._tenant_id:
            self._msal_app = msal.PublicClientApplication(
                AZ_CLI_APP_ID,
                authority=f"https://login.microsoftonline.com/{self._tenant_id}",
            )
            self._auth_mode = "refresh_token"
            logger.info("Auth mode: MSAL refresh token (Azure CLI app)")
        else:
            self._credential = DefaultAzureCredential()
            self._auth_mode = "default"
            logger.info("Auth mode: DefaultAzureCredential")

    # ------------------------------------------------------------------
    # Auth
    # ------------------------------------------------------------------

    async def _get_token(self) -> str:
        if self._auth_mode == "refresh_token":
            result = self._msal_app.acquire_token_by_refresh_token(
                self._refresh_token, scopes=GRAPH_SCOPES_RESOURCE
            )
            if "access_token" not in result:
                raise RuntimeError(
                    f"Refresh token auth failed: {result.get('error_description', result)}"
                )
            if "refresh_token" in result:
                self._refresh_token = result["refresh_token"]
            return result["access_token"]
        else:
            token = self._credential.get_token(GRAPH_SCOPE)
            return token.token

    async def _headers(self) -> dict[str, str]:
        token = await self._get_token()
        return {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    # ------------------------------------------------------------------
    # Site / list resolution
    # ------------------------------------------------------------------

    async def _get_site_id(self) -> str:
        headers = await self._headers()
        url = f"{GRAPH_BASE}/sites/{self.sharepoint_host}:{self.site_path}"
        resp = await self._http.get(url, headers=headers)
        resp.raise_for_status()
        return resp.json()["id"]

    async def _get_list_id(self, site_id: str) -> str:
        headers = await self._headers()
        url = f"{GRAPH_BASE}/sites/{site_id}/lists"
        resp = await self._http.get(url, headers=headers)
        resp.raise_for_status()
        for lst in resp.json().get("value", []):
            if lst["displayName"].lower() == self.list_name.lower():
                return lst["id"]
        raise ValueError(f"List '{self.list_name}' not found on site {site_id}")

    # ------------------------------------------------------------------
    # List operations — read
    # ------------------------------------------------------------------

    async def get_all_list_items(self) -> list[dict[str, Any]]:
        """Fetch every item from the SharePoint list (raw fields)."""
        site_id = await self._get_site_id()
        list_id = await self._get_list_id(site_id)
        headers = await self._headers()

        items: list[dict[str, Any]] = []
        url: str | None = (
            f"{GRAPH_BASE}/sites/{site_id}/lists/{list_id}/items"
            "?expand=fields&$top=250"
        )
        while url:
            resp = await self._http.get(url, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            for item in data.get("value", []):
                raw = item.get("fields", {})
                raw["_item_id"] = item["id"]
                items.append(raw)
            url = data.get("@odata.nextLink")

        logger.info("Fetched %d items from list '%s'", len(items), self.list_name)
        return items

    # ------------------------------------------------------------------
    # List operations — write
    # ------------------------------------------------------------------

    async def create_list_item(self, fields: dict[str, Any]) -> dict:
        """Create a new item in the SharePoint list."""
        site_id = await self._get_site_id()
        list_id = await self._get_list_id(site_id)
        headers = await self._headers()
        headers["Content-Type"] = "application/json"

        url = f"{GRAPH_BASE}/sites/{site_id}/lists/{list_id}/items"
        body = {"fields": fields}
        resp = await self._http.post(url, headers=headers, json=body)
        resp.raise_for_status()
        logger.info("Created list item in '%s'", self.list_name)
        return resp.json()

    async def update_list_item(self, item_id: str, fields: dict[str, Any]) -> dict:
        """Update an existing list item's fields."""
        site_id = await self._get_site_id()
        list_id = await self._get_list_id(site_id)
        headers = await self._headers()
        headers["Content-Type"] = "application/json"

        url = f"{GRAPH_BASE}/sites/{site_id}/lists/{list_id}/items/{item_id}/fields"
        resp = await self._http.patch(url, headers=headers, json=fields)
        resp.raise_for_status()
        return resp.json()

    # ------------------------------------------------------------------
    # Document library operations
    # ------------------------------------------------------------------

    async def list_documents(self, folder_path: str = "") -> list[dict[str, str]]:
        """List files in the default document library (Shared Documents).
        Returns list of {name, id, webUrl, size}."""
        site_id = await self._get_site_id()
        headers = await self._headers()

        if folder_path:
            url = (
                f"{GRAPH_BASE}/sites/{site_id}/drive"
                f"/root:/{folder_path}:/children"
            )
        else:
            url = f"{GRAPH_BASE}/sites/{site_id}/drive/root/children"

        resp = await self._http.get(url, headers=headers)
        resp.raise_for_status()

        files = []
        for item in resp.json().get("value", []):
            if "file" in item:
                files.append({
                    "name": item["name"],
                    "id": item["id"],
                    "webUrl": item.get("webUrl", ""),
                    "size": item.get("size", 0),
                })
        return files

    async def download_file(self, file_name: str, folder_path: str = "") -> bytes:
        """Download a file from the document library by name."""
        site_id = await self._get_site_id()
        headers = await self._headers()

        if folder_path:
            path = f"{folder_path}/{file_name}"
        else:
            path = file_name

        url = f"{GRAPH_BASE}/sites/{site_id}/drive/root:/{path}:/content"
        resp = await self._http.get(url, headers=headers, follow_redirects=True)
        resp.raise_for_status()
        return resp.content

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    async def close(self) -> None:
        await self._http.aclose()
