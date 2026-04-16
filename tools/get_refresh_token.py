"""One-time script: get a refresh token via device code flow.

Run this locally, sign in, then set the printed refresh token as the
MSAL_REFRESH_TOKEN environment variable on your Container App.
"""

import msal
import os
from dotenv import load_dotenv

load_dotenv()

TENANT_ID = os.environ["AZURE_TENANT_ID"]
CLIENT_ID = os.environ["AZURE_CLIENT_ID"]
SCOPES = ["https://graph.microsoft.com/Sites.Read.All"]

app = msal.PublicClientApplication(
    CLIENT_ID,
    authority=f"https://login.microsoftonline.com/{TENANT_ID}",
)

flow = app.initiate_device_flow(scopes=SCOPES)
print(flow["message"])

result = app.acquire_token_by_device_flow(flow)
if "access_token" in result:
    print("\n✅ Success! Here is your refresh token:\n")
    print(result.get("refresh_token", "NO REFRESH TOKEN"))
    print("\nSet this as MSAL_REFRESH_TOKEN on your Container App.")
else:
    print(f"\n❌ Error: {result.get('error_description', result)}")
