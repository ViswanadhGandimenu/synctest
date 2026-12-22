# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {}
# META }

# CELL ********************

# Welcome to your new notebook
# Type here in the cell editor to add code!


# ==========================================================
# DIAGNOSTIC: FABRIC WORKSPACE GIT CONNECTION
# Read-only checks
# ==========================================================

import requests
import notebookutils
import json

WORKSPACE_ID = notebookutils.runtime.context["currentWorkspaceId"]

API = "https://api.fabric.microsoft.com/v1"
HEADERS = {
    "Authorization": f"Bearer {notebookutils.credentials.getToken('pbi')}"
}

# 1. Get workspace Git connection details
print("\n========== WORKSPACE GIT CONNECTION ==========")

connection_url = (
    f"{API}/workspaces/{WORKSPACE_ID}/git/connection"
)

response = requests.get(connection_url, headers=HEADERS)
response.raise_for_status()

connection_details = response.json()

print(json.dumps(connection_details, indent=4))


# 2. Get current caller's Git credentials
print("\n========== MY GIT CREDENTIALS ==========")

credentials_url = (
    f"{API}/workspaces/{WORKSPACE_ID}/git/myGitCredentials"
)

response = requests.get(credentials_url, headers=HEADERS)
response.raise_for_status()

credentials_details = response.json()

print(json.dumps(credentials_details, indent=4))


# 3. Print workspace identity
print("\n========== WORKSPACE DETAILS ==========")

print("Workspace ID:", WORKSPACE_ID)
print(
    "Git Connection State:",
    connection_details.get("gitConnectionState")
)
print(
    "Git Provider:",
    (connection_details.get("gitProviderDetails") or {}).get(
        "gitProviderType"
    )
)
print(
    "Repository:",
    (connection_details.get("gitProviderDetails") or {}).get(
        "repositoryName"
    )
)
print(
    "Branch:",
    (connection_details.get("gitProviderDetails") or {}).get(
        "branchName"
    )
)
print(
    "Directory:",
    (connection_details.get("gitProviderDetails") or {}).get(
        "directoryName"
    )
)

print("\nDiagnostics completed.")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# Disconnect the current Fabric workspace from Git

import requests
import notebookutils

WORKSPACE_ID = notebookutils.runtime.context["currentWorkspaceId"]

API = "https://api.fabric.microsoft.com/v1"
HEADERS = {
    "Authorization": f"Bearer {notebookutils.credentials.getToken('pbi')}"
}

url = f"{API}/workspaces/{WORKSPACE_ID}/git/disconnect"

response = requests.post(url, headers=HEADERS)

if response.status_code == 200:
    print("Successfully disconnected workspace from Git.")
elif response.status_code == 202:
    print("Disconnect operation accepted. Check operation status.")
elif response.status_code == 400 and "WorkspaceNotConnectedToGit" in response.text:
    print("Workspace is already disconnected.")
else:
    raise Exception(f"Disconnect failed: {response.status_code} - {response.text}")

# Verify disconnection
check = requests.get(
    f"{API}/workspaces/{WORKSPACE_ID}/git/connection",
    headers=HEADERS
)

check.raise_for_status()
state = check.json()["gitConnectionState"]

print("Current Git state:", state)

if state == "NotConnected":
    print("Ready to connect to the test3 branch.")
else:
    print("Workspace is not yet disconnected. Do not run the connection script.")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

import time, requests, notebookutils

WORKSPACE_ID      = notebookutils.runtime.context["currentWorkspaceId"]
ITEMS_TO_COMMIT   = ["WH_Gold", "Notebook_1"]  # individual item display names
FOLDERS_TO_COMMIT = ["ETL"]               # folder names or paths; commits everything inside (including subfolders)
COMMENT           = "Selective commit with folders"

owner = "viswanadhgandimenu"
repo  = "synctest"

# --- Git repo details (used only if the workspace is not connected yet) ---
GIT_PROVIDER = {
    "gitProviderType": "GitHub",
    "ownerName": owner,
    "repositoryName": repo,
    "branchName": "test3",
    "directoryName": "/fabric"          # folder in the repo; "/" = repo root
}
GIT_CONNECTION_ID = "3f42dbd8-e554-4f2e-9c2a-235738ab32fc"

API = "https://api.fabric.microsoft.com/v1"
HEADERS = {"Authorization": f"Bearer {notebookutils.credentials.getToken('pbi')}"}
WS = f"{API}/workspaces/{WORKSPACE_ID}/git"

def wait(resp):
    # Handles long-running operations (202 -> poll until done)
    if resp.status_code == 202:
        url = resp.headers["Location"]
        while True:
            retry_after = int(resp.headers.get("Retry-After", 5))
            time.sleep(retry_after)
            poll_resp = requests.get(url, headers=HEADERS)
            if not poll_resp.ok:
                raise Exception(f"Polling failed ({poll_resp.status_code}): {poll_resp.text}")
            op = poll_resp.json()
            if op["status"] == "Succeeded":
                r = requests.get(url + "/result", headers=HEADERS)
                return r.json() if r.ok and r.content else None
            if op["status"] in ("Failed", "Cancelled"):
                raise Exception(op)
            resp = poll_resp
    if not resp.ok:
        raise Exception(f"{resp.status_code}: {resp.text}")
    return resp.json() if resp.content else None

def get_all(url):
    """Handles pagination for Fabric list APIs."""
    results = []
    token = None
    while True:
        params = {"continuationToken": token} if token else None
        data = wait(requests.get(url, headers=HEADERS, params=params))
        results.extend(data.get("value", []))
        token = data.get("continuationToken")
        if not token:
            return results

def get_target_item_ids_in_folders(workspace_id, target_folders):
    """Returns a set of logicalIds/objectIds for all items inside the target folders (recursively)."""
    if not target_folders:
        return set()

    folders = get_all(f"{API}/workspaces/{workspace_id}/folders")
    folder_by_id = {f["id"]: f for f in folders}

    # Build full path for every folder, e.g. "01_Bronze/Sales"
    def full_path(fid):
        parts = []
        curr = fid
        while curr and curr in folder_by_id:
            parts.append(folder_by_id[curr]["displayName"])
            curr = folder_by_id[curr].get("parentFolderId")
        return "/".join(reversed(parts))

    wanted_norm = {f.strip("/").lower() for f in target_folders}

    # Match by exact folder name OR full path, then include all descendant subfolders
    matched_folder_ids = set()
    for fid, f in folder_by_id.items():
        fp = full_path(fid).lower()
        name = f["displayName"].lower()
        if fp in wanted_norm or name in wanted_norm:
            matched_folder_ids.add(fid)

    # Expand to include nested subfolders
    changed = True
    while changed:
        changed = False
        for fid, f in folder_by_id.items():
            if f.get("parentFolderId") in matched_folder_ids and fid not in matched_folder_ids:
                matched_folder_ids.add(fid)
                changed = True

    if not matched_folder_ids:
        print(f"Warning: No folders matched {target_folders}")
        return set()

    # Find all workspace items inside those folders
    items = get_all(f"{API}/workspaces/{workspace_id}/items")
    return {
        item["id"].lower()
        for item in items
        if item.get("folderId") in matched_folder_ids
    }

# 1. Connect (only if not connected)
state = wait(requests.get(f"{WS}/connection", headers=HEADERS))["gitConnectionState"]
print("Git state:", state)

if state == "NotConnected":
    body = {"gitProviderDetails": GIT_PROVIDER}
    if GIT_CONNECTION_ID:
        body["myGitCredentials"] = {"source": "ConfiguredConnection", "connectionId": GIT_CONNECTION_ID}
    wait(requests.post(f"{WS}/connect", headers=HEADERS, json=body))
    print("Connected")
    state = "Connected"

# 2. Initialize (only first time)
if state == "Connected":
    init = wait(requests.post(f"{WS}/initializeConnection", headers=HEADERS,
                              json={"initializationStrategy": "PreferWorkspace"}))
    print("Initialized, required action:", init["requiredAction"])
    if init["requiredAction"] == "UpdateFromGit":
        raise Exception("Branch already has content. Review it before committing - stopping here.")

# 3. Git status
status = wait(requests.get(f"{WS}/status", headers=HEADERS))
changes = status.get("changes", [])

print("\nUncommitted items:")
for c in changes:
    if c.get("workspaceChange"):
        m = c["itemMetadata"]
        print(f"  {c['workspaceChange']:9} {m['itemType']:15} {m['displayName']}")

# 4. Selective commit (by item name OR folder)
wanted_names = {n.lower() for n in ITEMS_TO_COMMIT}
wanted_folder_item_ids = get_target_item_ids_in_folders(WORKSPACE_ID, FOLDERS_TO_COMMIT)

to_commit = []
for c in changes:
    if not c.get("workspaceChange") or c.get("conflictType") == "Conflict":
        continue
    m = c["itemMetadata"]
    ident = m["itemIdentifier"]
    obj_id = (ident.get("objectId") or "").lower()

    if m["displayName"].lower() in wanted_names or obj_id in wanted_folder_item_ids:
        to_commit.append(ident)

if not ITEMS_TO_COMMIT and not FOLDERS_TO_COMMIT:
    print("\nList-only mode (both ITEMS_TO_COMMIT and FOLDERS_TO_COMMIT are empty).")
elif to_commit:
    body = {"mode": "Selective", "comment": COMMENT, "items": to_commit}
    if status.get("workspaceHead"):            # empty on a brand-new branch
        body["workspaceHead"] = status["workspaceHead"]
    print(f"\nCommitting {len(to_commit)} item(s)...")
    wait(requests.post(f"{WS}/commitToGit", headers=HEADERS, json=body))
    print("Done")
else:
    print("\nNothing matched ITEMS_TO_COMMIT or FOLDERS_TO_COMMIT.")
 

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
