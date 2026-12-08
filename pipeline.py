"""
pipeline.py - builds the dashboard dataset from the raw listings file.

Usage:
    python pipeline.py cars_clean.csv data.json

What it does:
  * cleans the raw listings (drops rows with a missing price or year,
    keeps prices inside a sane range)
  * computes the headline KPIs, the chart series and a compact row table
  * writes one JSON file the dashboard page reads at load time
The dashboard itself is static, so the same JSON can be rebuilt any time the
source file changes.
"""
import json
import sys

import pandas as pd

MIN_PRICE, MAX_PRICE = 50_000, 60_000_000
MIN_YEAR, MAX_YEAR = 1990, 2026


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df["km"] = pd.to_numeric(df["km"], errors="coerce").fillna(0)
    df = df.dropna(subset=["price", "year"])
    df = df[(df.price >= MIN_PRICE) & (df.price <= MAX_PRICE)]
    df = df[(df.year >= MIN_YEAR) & (df.year <= MAX_YEAR)]
    for col in ("brand", "model", "transmission", "fuel_type", "body_type", "governorate"):
        df[col] = df[col].astype(str).str.strip()
    df["governorate"] = df["governorate"].replace({"": "غير محدد"})
    return df.reset_index(drop=True)


def build(df: pd.DataFrame) -> dict:
    rows = [
        [r.brand, r.model, int(r.year), int(r.km), r.transmission, r.fuel_type,
         r.body_type, int(r.price), r.governorate]
        for r in df.itertuples()
    ]
    brands = (df.groupby("brand")
                .agg(count=("price", "size"), median=("price", "median"))
                .sort_values("count", ascending=False).head(12))
    govs = (df.groupby("governorate")
              .agg(count=("price", "size"), median=("price", "median"))
              .sort_values("count", ascending=False).head(10))
    by_year = df.groupby("year").agg(count=("price", "size"), median=("price", "median"))
    top_models = (df.groupby(["brand", "model"])
                    .agg(count=("price", "size"), median=("price", "median"))
                    .sort_values("count", ascending=False).head(15).reset_index())
    return {
        "meta": {"rows": int(len(df)), "source": "Used_Car_Egypt_ODC / cars_clean.csv",
                 "generated_by": "pipeline.py"},
        "rows_full": rows,
        "brands": [{"name": i, "count": int(v["count"]), "median": int(v["median"])}
                   for i, v in brands.iterrows()],
        "governorates": [{"name": i, "count": int(v["count"]), "median": int(v["median"])}
                         for i, v in govs.iterrows()],
        "years": [{"year": int(i), "count": int(v["count"]), "median": int(v["median"])}
                  for i, v in by_year.iterrows()],
        "models": [{"brand": r.brand, "model": r.model, "count": int(r.count),
                    "median": int(r.median)} for r in top_models.itertuples()],
    }


def compact(payload: dict) -> dict:
    """Dictionary-encode the row table so the page loads fast."""
    rows = payload.pop("rows_full")
    dicts = {
        "b": sorted({r[0] for r in rows}),
        "m": sorted({r[1] for r in rows}),
        "g": sorted({r[8] for r in rows}),
        "t": sorted({r[4] for r in rows}),
        "f": sorted({r[5] for r in rows}),
        "y": sorted({r[6] for r in rows}),
    }
    idx = {k: {v: i for i, v in enumerate(vals)} for k, vals in dicts.items()}
    payload["dict"] = dicts
    payload["rows"] = [
        [idx["b"][r[0]], idx["m"][r[1]], r[2], round(r[3] / 1000), idx["t"][r[4]],
         idx["f"][r[5]], idx["y"][r[6]], round(r[7] / 1000), idx["g"][r[8]]]
        for r in rows
    ]
    return payload


def main() -> None:
    src = sys.argv[1] if len(sys.argv) > 1 else "cars_clean.csv"
    out = sys.argv[2] if len(sys.argv) > 2 else "data.json"
    df = clean(pd.read_csv(src))
    payload = compact(build(df))
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"rows kept: {payload['meta']['rows']} -> {out}")


if __name__ == "__main__":
    main()
