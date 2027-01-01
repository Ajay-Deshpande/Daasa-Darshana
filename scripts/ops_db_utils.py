from __future__ import annotations

def setup_song_index_db():
    """
    """
    import os
    import requests
    from dotenv import load_dotenv

    load_dotenv()
    
    OWNER = os.environ.get("GIT_USERNAME")
    REPO = os.environ.get("GIT_WORK_REPO")
    WORKFLOW_FILE = os.environ.get("GIT_WORKFLOW_FILE")
    TOKEN = os.environ.get("GIT_PAT_TOKEN")

    url = f"https://api.github.com/repos/{OWNER}/{REPO}/actions/workflows/{WORKFLOW_FILE}/dispatches"
    
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {TOKEN}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    payload = {
        "ref": "master",
        "inputs": {"source": 'madhwafestivals, dasasahitya'}
    }

    resp = requests.post(url, headers=headers, json=payload, timeout=15)
    resp.raise_for_status()
    print("Triggered workflow (HTTP 204).")


import os
from scripts.song_utils import normalize_text
from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd
import requests

API_BASE = f"https://api.cloudflare.com/client/v4/accounts/{os.environ.get('CLOUDFLARE_ACCOUNT_ID')}"

def _headers() -> dict[str, str]:
    return {
        "Authorization": f"Bearer {os.environ.get('CLOUDFLARE_DB_TOKEN')}",
        "Content-Type": "application/json",
    }

def query_d1(db_id: str, sql: str, params: Sequence[Any] | None = None) -> dict[str, Any]:
    """ Run a parameterized SQL statement on D1.
        Assumed Environment variables:
            CLOUDFLARE_ACCOUNT_ID: Cloudflare account identifier.
            CLOUDFLARE_DB_TOKEN: Cloudflare API token with D1 read/write permissions.
    """
    url = f"{API_BASE}/d1/database/{db_id}/query"
    payload: dict[str, Any] = {"sql": sql}
    if params is not None:
        payload["params"] = list(params)
    resp = requests.post(url, headers=_headers(), json=payload, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        raise RuntimeError(f"D1 error: {data.get('errors')}")
    return data


def get_or_create_database(name: str) -> str:
    """Return existing D1 database UUID by name, or create it."""
    url = f"{API_BASE}/d1/database"
    headers = _headers()

    resp = requests.get(url, headers=headers, params={"name": name}, timeout=30)
    resp.raise_for_status()
    for db in resp.json().get("result") or []:
        if db.get("name") == name:
            return db["uuid"]

    resp = requests.post(url, headers=headers, json={"name": name}, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        raise RuntimeError(f"D1 create DB error: {data.get('errors')}")
    return data["result"]["uuid"]

def insert_records(db_id: str, table: str, data: pd.DataFrame | Sequence[Mapping[str, Any]], batch_size = 50) -> int:
    """Convert DataFrame/dicts to records, normalize text, and batch-insert into D1."""
    if isinstance(data, pd.DataFrame):
        if data.empty:
            return 0
        records = data.astype(object).where(pd.notna(data), None).to_dict(orient="records")
    else:
        records = [dict(r) for r in data]

    if not records:
        return 0

    cols = list(dict.fromkeys(k for row in records for k in row))
    quoted_cols = ", ".join(f'"{c}"' for c in cols)
    n_cols = len(cols)
    inserted = 0

    for i in range(0, len(records), batch_size):
        chunk = records[i : i + batch_size]
        placeholders_list: list[str] = []
        params: list[Any] = []

        for r_idx, row in enumerate(chunk):
            base = r_idx * n_cols
            placeholders_list.append("(" + ", ".join(f"?{base + j + 1}" for j in range(n_cols)) + ")")
            for c in cols:
                val = row.get(c)
                if val is None or (isinstance(val, float) and pd.isna(val)):
                    params.append(None)
                elif isinstance(val, (bytes, bytearray)):
                    params.append(normalize_text(val.decode("utf-8")))
                elif isinstance(val, str):
                    params.append(normalize_text(val))
                else:
                    params.append(val)

        sql = f'INSERT INTO "{table}" ({quoted_cols}) VALUES {", ".join(placeholders_list)};'
        query_d1(db_id, sql, params)
        inserted += len(chunk)
    return inserted