"""Quick verification: compare SharePoint indexed line items against PDF source."""
import asyncio, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from dotenv import load_dotenv
load_dotenv()
from src.sharepoint_client import SharePointClient

async def compare():
    sp = SharePointClient(
        sharepoint_host=os.environ['SHAREPOINT_HOST'],
        site_path=os.environ['SHAREPOINT_SITE_PATH'],
        list_name='indexed_quotes',
    )
    items = await sp.get_all_list_items()

    check_quotes = ["QWAQ22453", "QWAQ22601", "QWAQ22715"]

    for qnum in check_quotes:
        row = next((i for i in items if i.get("Title") == qnum), None)
        if not row:
            print(f"\n{qnum}: NOT FOUND")
            continue

        li_raw = row.get("Line_Items", "[]")
        try:
            li = json.loads(li_raw) if isinstance(li_raw, str) else li_raw
        except:
            li = []

        print(f"\n{'='*90}")
        print(f"QUOTE: {qnum}  |  {row.get('Customer_Name')}  |  Acct: {row.get('Account_Number')}")
        print(f"Grand Total: ${row.get('Grand_Total')}  |  Line Items: {len(li)}")
        print(f"{'='*90}")
        print(f"{'Qty':>4s}  {'Part Number':<18s}  {'Description':<40s}  {'Unit':>10s}  {'Extended':>12s}")
        print(f"{'─'*4}  {'─'*18}  {'─'*40}  {'─'*10}  {'─'*12}")
        for it in li:
            print(f"{it.get('qty',0):4d}  {it.get('part_number',''):<18s}  {it.get('description','')[:40]:<40s}  ${it.get('unit_price',0):>9.2f}  ${it.get('extended',0):>11.2f}")

    await sp.close()

if __name__ == "__main__":
    asyncio.run(compare())
