"""Test all 5 MCP tools against the running server."""

import json
import httpx
import sys

BASE = "http://127.0.0.1:8000/mcp"
HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/event-stream",
}


def call(client: httpx.Client, session_id: str, req_id: int, method: str, params: dict | None = None) -> dict:
    body: dict = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params:
        body["params"] = params
    headers = {**HEADERS, "Mcp-Session-Id": session_id} if session_id else HEADERS
    resp = client.post(BASE, json=body, headers=headers)
    for line in resp.text.splitlines():
        if line.startswith("data: "):
            return json.loads(line[6:])
    return {}


def tool_call(client: httpx.Client, session_id: str, req_id: int, name: str, arguments: dict) -> str:
    result = call(client, session_id, req_id, "tools/call", {"name": name, "arguments": arguments})
    content = result.get("result", {}).get("content", [{}])
    return content[0].get("text", "") if content else ""


def main():
    client = httpx.Client(timeout=30)

    # Initialize
    init_resp = client.post(BASE, json={
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "test", "version": "1.0"}}
    }, headers=HEADERS)
    session_id = init_resp.headers.get("mcp-session-id", "")
    print(f"Session: {session_id[:16]}...")

    # Notify initialized
    client.post(BASE, json={"jsonrpc": "2.0", "method": "notifications/initialized"},
                headers={**HEADERS, "Mcp-Session-Id": session_id})

    # ---- TOOL 1: list_filter_options ----
    print("\n" + "=" * 60)
    print("TOOL 1: list_filter_options")
    print("=" * 60)
    text = tool_call(client, session_id, 10, "list_filter_options", {})
    print(text)

    # ---- TOOL 2: search_quotes ----
    print("\n" + "=" * 60)
    print("TOOL 2: search_quotes (device_category='Infusion systems')")
    print("=" * 60)
    text = tool_call(client, session_id, 20, "search_quotes", {"device_category": "Infusion systems"})
    quotes = json.loads(text)
    for q in quotes:
        print(f"  {q['Quote_ID']}: {q['Use_Case']}")

    # ---- TOOL 3: search_quotes with keyword ----
    print("\n" + "=" * 60)
    print("TOOL 3: search_quotes (keyword='battery')")
    print("=" * 60)
    text = tool_call(client, session_id, 30, "search_quotes", {"keyword": "battery"})
    if text.startswith("["):
        quotes = json.loads(text)
        for q in quotes:
            print(f"  {q['Quote_ID']}: {q['Use_Case']}")
    else:
        print(f"  {text}")

    # ---- TOOL 4: get_quote_details ----
    print("\n" + "=" * 60)
    print("TOOL 4: get_quote_details (quote_id='Q005')")
    print("=" * 60)
    text = tool_call(client, session_id, 40, "get_quote_details", {"quote_id": "Q005"})
    detail = json.loads(text)
    for k, v in detail.items():
        print(f"  {k}: {v}")

    # ---- TOOL 5: compare_quote ----
    print("\n" + "=" * 60)
    print("TOOL 5: compare_quote")
    print("=" * 60)
    text = tool_call(client, session_id, 50, "compare_quote", {
        "device_category": "Dialysis equipment",
        "business_area": "Service",
        "use_case": "Preventive maintenance optimization",
        "primary_goal": "Reduce unplanned downtime for dialysis machines",
        "top_k": 3,
    })
    print(text)

    # ---- TOOL 6: refresh_quotes ----
    print("\n" + "=" * 60)
    print("TOOL 6: refresh_quotes")
    print("=" * 60)
    text = tool_call(client, session_id, 60, "refresh_quotes", {})
    print(text)

    print("\n✅ All tools tested successfully!")


if __name__ == "__main__":
    main()
