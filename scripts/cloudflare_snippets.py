from __future__ import annotations

import os
import re
import unicodedata
from collections.abc import Mapping, Sequence
from typing import Any

import pandas as pd
import requests

API_BASE = "https://api.cloudflare.com/client/v4"
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def _validate_identifier(name: str, kind: str = "identifier") -> str:
    if not _IDENT_RE.match(name):
        raise ValueError(f"Invalid SQL {kind}: {name!r}")
    return name


def dataframe_to_d1_records(
    df: pd.DataFrame,
    *,
    normalize_form: str | None = "NFC",
    exclude_normalize_cols: set[str] | None = None,
) -> list[dict[str, Any]]:
    """
    Convert a DataFrame into D1-ready dicts with UTF-8 Unicode strings and SQL NULLs.

    - Converts pandas NA/NaN/NaT to None.
    - Decodes any bytes/bytearray values as UTF-8 str.
    - Optionally applies Unicode normalization (default 'NFC') to string columns.
    """
    if df.empty:
        return []

    excluded = exclude_normalize_cols or set()
    cleaned = df.astype(object).where(pd.notna(df), None)
    records = cleaned.to_dict(orient="records")

    normalized_records: list[dict[str, Any]] = []
    for row in records:
        out_row: dict[str, Any] = {}
        for key, val in row.items():
            col = _validate_identifier(str(key), "column name")
            if isinstance(val, (bytes, bytearray)):
                val = val.decode("utf-8")
            if isinstance(val, str) and normalize_form and col not in excluded:
                val = unicodedata.normalize(normalize_form, val)
            out_row[col] = val
        normalized_records.append(out_row)

    return normalized_records


class CloudflareD1Client:
    def __init__(
        self,
        account_id: str | None = None,
        api_token: str | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.account_id = account_id or os.environ["CF_ACCOUNT_ID"]
        token = api_token or os.environ["CF_API_TOKEN"]
        self.timeout = timeout
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    def create_database(self, name: str) -> dict[str, Any]:
        """Create a D1 database by name and return its metadata (includes 'uuid')."""
        url = f"{API_BASE}/accounts/{self.account_id}/d1/database"
        resp = requests.post(url, headers=self.headers, json={"name": name}, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        if not data.get("success"):
            raise RuntimeError(f"Failed to create D1 database {name!r}: {data.get('errors')}")
        return data["result"]

    def execute(
        self,
        database_id: str,
        sql: str,
        params: Sequence[Any] | None = None,
    ) -> dict[str, Any]:
        """Execute a single parameterized SQL statement against D1."""
        url = f"{API_BASE}/accounts/{self.account_id}/d1/database/{database_id}/query"
        payload: dict[str, Any] = {"sql": sql}
        if params is not None:
            payload["params"] = list(params)
        resp = requests.post(url, headers=self.headers, json=payload, timeout=self.timeout)
        resp.raise_for_status()
        data = resp.json()
        if not data.get("success"):
            raise RuntimeError(f"D1 query error: {data.get('errors')}")
        return data

    def create_table(
        self,
        database_id: str,
        table_name: str,
        columns: Mapping[str, str],
        *,
        if_not_exists: bool = True,
        table_constraints: Sequence[str] = (),
    ) -> dict[str, Any]:
        """Create a table from {column_name: sql_definition}."""
        table = _validate_identifier(table_name, "table name")
        if not columns:
            raise ValueError("columns must not be empty")

        defs = [
            f'"{_validate_identifier(col, "column name")}" {spec.strip()}'
            for col, spec in columns.items()
        ]
        defs.extend(c.strip() for c in table_constraints)
        exists_sql = "IF NOT EXISTS " if if_not_exists else ""
        sql = f'CREATE TABLE {exists_sql}"{table}" ({", ".join(defs)});'
        return self.execute(database_id, sql)

    def insert_rows(
        self,
        database_id: str,
        table_name: str,
        rows: Sequence[Mapping[str, Any]] | pd.DataFrame,
        *,
        on_conflict: str | None = None,
        batch_size: int = 50,
        normalize_form: str | None = "NFC",
        exclude_normalize_cols: set[str] | None = None,
    ) -> int:
        """
        Insert rows (list of dicts or DataFrame) in multi-row parameterized batches.

        Note: Keep batch_size conservative enough to stay comfortably within D1's
        bound-parameter and SQL payload limits per request