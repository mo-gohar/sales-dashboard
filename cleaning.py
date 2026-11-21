"""
Load and clean sales exports (Excel/CSV) into one standard table.

Handles different column names per file, text prices like "1,250.00 EGP",
inconsistent product/region spelling, duplicates and missing values.
Used by app.py - kept separate so it can be tested or reused on its own.
"""

from __future__ import annotations

import io
import re
from pathlib import Path

import pandas as pd

COLUMN_ALIASES: dict[str, list[str]] = {
    "order_id": ["orderid", "orderno", "ordernumber", "invoice", "invoiceno", "id"],
    "date":     ["date", "orderdate", "invoicedate", "saledate", "transactiondate"],
    "customer": ["customer", "customerid", "client", "clientid", "customername"],
    "product":  ["product", "productname", "item", "itemname", "sku", "description"],
    "region":   ["region", "branch", "city", "location", "store", "area"],
    "channel":  ["channel", "saleschannel", "source"],
    "qty":      ["qty", "quantity", "units", "unitssold", "pcs"],
    "price":    ["price", "unitprice", "priceperunit", "rate", "sellingprice"],
}
REQUIRED = ["date", "product", "qty", "price"]
ALIAS_LOOKUP = {a: c for c, aliases in COLUMN_ALIASES.items() for a in aliases}


def read_any(source, name: str | None = None) -> pd.DataFrame:
    """Read a path or a file-like object (e.g. a Streamlit upload)."""
    name = name or getattr(source, "name", str(source))
    if name.lower().endswith(".csv"):
        return pd.read_csv(source)
    data = source.read() if hasattr(source, "read") else Path(source).read_bytes()
    return pd.read_excel(io.BytesIO(data))


def standardize(raw: pd.DataFrame, file_name: str) -> pd.DataFrame | None:
    """Rename columns to the standard names. Returns None if required columns are missing."""
    mapping = {}
    for col in raw.columns:
        canon = ALIAS_LOOKUP.get(re.sub(r"[^a-z0-9]", "", str(col).lower()))
        if canon and canon not in mapping.values():
            mapping[col] = canon
    if any(c not in mapping.values() for c in REQUIRED):
        return None
    df = raw.rename(columns=mapping)[list(mapping.values())].copy()
    for col in COLUMN_ALIASES:
        if col not in df.columns:
            df[col] = pd.NA
    df["source_file"] = file_name
    return df


def _unify(series: pd.Series) -> pd.Series:
    """'  wireless mouse', 'WIRELESS MOUSE' -> most common spelling, e.g. 'Wireless Mouse'."""
    s = series.astype("string").str.strip().str.replace(r"\s+", " ", regex=True)
    key = s.str.casefold()
    canonical = s.groupby(key).agg(lambda x: x.value_counts().idxmax())
    return key.map(canonical).fillna("Unknown")


def _number(series: pd.Series) -> pd.Series:
    """'1,250.00 EGP' -> 1250.0"""
    numeric = pd.to_numeric(series, errors="coerce")
    text = series.astype("string")
    fix = numeric.isna() & text.notna()
    numeric[fix] = pd.to_numeric(text[fix].str.replace(r"[^0-9.\-]", "", regex=True), errors="coerce")
    return numeric.astype("float64")


def clean(frames: list[pd.DataFrame]) -> tuple[pd.DataFrame, dict[str, int]]:
    df = pd.concat(frames, ignore_index=True)
    stats = {"rows_in": len(df)}
    for col in ("customer", "product", "region", "channel"):
        df[col] = _unify(df[col])
    df["qty"] = _number(df["qty"])
    df["price"] = _number(df["price"])
    df["date"] = pd.to_datetime(df["date"], errors="coerce", format="mixed")

    subset = [c for c in df.columns if c != "source_file"]
    before = len(df)
    df = df.drop_duplicates(subset=subset)
    stats["duplicates"] = before - len(df)

    missing_price = df["price"].isna()
    df["price"] = df["price"].fillna(df.groupby("product")["price"].transform("median"))
    stats["prices_filled"] = int(missing_price.sum())

    unusable = df["date"].isna() | df["qty"].isna() | df["price"].isna() | (df["qty"] <= 0)
    stats["excluded"] = int(unusable.sum())
    df = df[~unusable].copy()

    df["revenue"] = df["qty"] * df["price"]
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
    if df["order_id"].isna().all():
        df["order_id"] = range(1, len(df) + 1)
    stats["rows_out"] = len(df)
    return df.sort_values("date").reset_index(drop=True), stats


def load_folder(folder: Path) -> tuple[pd.DataFrame, dict[str, int]]:
    files = sorted(p for p in folder.iterdir() if p.suffix.lower() in {".xlsx", ".xls", ".csv"})
    frames = [f for f in (standardize(read_any(p), p.name) for p in files if not p.name.startswith("~$"))
              if f is not None]
    if not frames:
        raise ValueError("None of the files has the columns needed (date, product, quantity, price).")
    return clean(frames)
