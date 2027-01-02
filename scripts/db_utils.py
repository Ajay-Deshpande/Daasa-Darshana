from __future__ import annotations

import os
from scripts.song_utils import normalize_text
from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd
import requests

API_BASE = f"https://api.cloudflare.com/client/v4/accounts/{os.environ.get('CLOUDFLARE_ACCOUNT_ID')}"

def _headers() -> dict[str, str]:
    """
    Build the authorization and content-type headers for Cloudflare D1.

    Requires `CLOUDFLARE_DB_TOKEN` to be configured.

    Returns:
        Headers for Cloudflare API requests.
    """
    return {
        "Authorization": f"Bearer {os.environ.get('CLOUDFLARE_DB_TOKEN')}",
        "Content-Type": "application/json",
    }

def query_d1(db_id: str, sql: str, params: Sequence[Any] | None = None) -> dict[str, Any]:
    """
    Execute a parameterized SQL statement against a Cloudflare D1 database.

    Requires `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_DB_TOKEN`. The account ID
    is incorporated into `API_BASE` when this module is imported.

    Args:
        db_id: Cloudflare D1 database UUID.
        sql: SQL statement to execute.
        params: Optional positional values bound to the SQL statement.

    Returns:
        The decoded Cloudflare API response.

    Raises:
        requests.RequestException: If the request fails or returns an unsuccessful HTTP status.
        RuntimeError: If Cloudflare reports an unsuccessful D1 operation.
        ValueError: If the response body cannot be decoded as JSON.
    """
    url = f"{API_BASE}/d1/database/{db_id}/query"
    payload: dict[str, Any] = {"sql": sql}
    if params is not None:
        payload["params"] = list(params)
    resp = requests.post(url, headers=_headers(), json=payload, timeout=30)
    try:
        resp.raise_for_status()
    except Exception as e:
        print(resp.text)
        raise e
    data = resp.json()
    if not data.get("success"):
        raise RuntimeError(f"D1 error: {data.get('errors')}")
    return data


def get_or_create_database(name: str) -> str:
    """
    Return a D1 database UUID by name, creating the database if needed.

    Requires `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_DB_TOKEN`. The account ID
    is incorporated into `API_BASE` when this module is imported.

    Args:
        name: Name of the D1 database to find or create.

    Returns:
        The database UUID.

    Raises:
        Exception: If a request fails or returns an unsuccessful HTTP status.
    """
    url = f"{API_BASE}/d1/database"
    headers = _headers()
    resp = requests.get(url, headers=headers, params={"name": name}, timeout=30)
    try:
        resp.raise_for_status()
    except Exception as e:
        print(resp.text)
        raise e
    for db in resp.json().get("result") or []:
        if db.get("name") == name:
            return db["uuid"]

    resp = requests.post(url, headers=headers, json={"name": name}, timeout=30)
    try:
        resp.raise_for_status()
    except Exception as e:
        print(resp.text)
        raise e
    data = resp.json()
    if not data.get("success"):
        raise RuntimeError(f"D1 create DB error: {data.get('errors')}")
    return data["result"]["uuid"]

def insert_records(db_id: str, table: str, data: pd.DataFrame | Sequence[Mapping[str, Any]], batch_size: int | None = None) -> int:
    """
    Normalize and insert records into a D1 table in batches.

    DataFrame nulls are converted to None. String values and UTF-8 byte values
    are normalized before insertion. Batch sizes are capped at 16; None or 0
    uses the default size of 16.

    Args:
        db_id: Cloudflare D1 database UUID.
        table: Destination table name.
        data: Records supplied as a DataFrame or a sequence of mappings.
        batch_size: Requested number of records per batch.

    Returns:
        The number of records submitted successfully. Empty input returns 0.

    """
    if isinstance(data, pd.DataFrame):
        if data.empty:
            return 0
        records = data.astype(object).where(pd.notna(data), None).to_dict(orient="records")
    else:
        records = [dict(r) for r in data]

    if not records:
        return 0
    batch_size = min(100 // 6, batch_size if batch_size else 100 // 6)
    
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
