#!/usr/bin/env python3
"""Fetch USDA Quick Stats data for DeKalb County, IL (yields) and Illinois state (prices).

Commodities: Corn (2021-2023), Soybeans (2022, 2024)
Data: County yield (bu/acre) and state marketing-year price ($/bu)
"""
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

API_KEY = os.environ.get("USDA_QUICKSTATS_KEY")
if not API_KEY:
    raise RuntimeError("USDA_QUICKSTATS_KEY environment variable is required. Set it before running this script.")
BASE_URL = "https://quickstats.nass.usda.gov/api/api_GET/"

OUT_DIR = Path("/home/coder/my-farm-advisor-runtime/data-pipeline/growers/il-dekalb-grower/farms/dekalb-demo-farm/derived/tables")
OUT_DIR.mkdir(parents=True, exist_ok=True)

def fetch(params: dict) -> list[dict]:
    url = BASE_URL + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=60) as resp:
            data = json.loads(resp.read().decode())
        return data.get("data", [])
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        print(f"  HTTP {e.code}: {body[:200]}")
        return []

def fetch_county_yield(commodity: str, year: int) -> float | None:
    rows = fetch({
        "key": API_KEY,
        "commodity_desc": commodity,
        "statisticcat_desc": "YIELD",
        "unit_desc": "BU / ACRE",
        "year": year,
        "agg_level_desc": "COUNTY",
        "state_fips_code": "17",
        "county_ansi": "037",
        "format": "JSON",
    })
    for r in rows:
        val = r.get("Value")
        if val and val != "(D)":
            try:
                return float(val)
            except ValueError:
                continue
    return None

def fetch_state_price(commodity: str, year: int) -> float | None:
    rows = fetch({
        "key": API_KEY,
        "commodity_desc": commodity,
        "statisticcat_desc": "PRICE RECEIVED",
        "unit_desc": "$ / BU",
        "year": year,
        "agg_level_desc": "STATE",
        "state_alpha": "IL",
        "reference_period_desc": "MARKETING YEAR",
        "format": "JSON",
    })
    for r in rows:
        val = r.get("Value")
        if val and val != "(D)":
            try:
                return float(val)
            except ValueError:
                continue
    return None

def main():
    results = []
    
    # Corn yields 2021-2023
    for year in [2021, 2022, 2023]:
        val = fetch_county_yield("CORN", year)
        print(f"Corn yield {year}: {val}")
        if val:
            results.append({"commodity": "Corn", "year": year, "statistic": "Yield", "unit": "BU / ACRE", "value": val})
    
    # Soybean yields 2022, 2024
    for year in [2022, 2024]:
        val = fetch_county_yield("SOYBEANS", year)
        print(f"Soybean yield {year}: {val}")
        if val:
            results.append({"commodity": "Soybeans", "year": year, "statistic": "Yield", "unit": "BU / ACRE", "value": val})
    
    # Corn prices 2021-2023 (state marketing year)
    for year in [2021, 2022, 2023]:
        val = fetch_state_price("CORN", year)
        print(f"Corn price {year}: {val}")
        if val:
            results.append({"commodity": "Corn", "year": year, "statistic": "Price Received", "unit": "$ / BU", "value": val})
    
    # Soybean prices 2022, 2024
    for year in [2022, 2024]:
        val = fetch_state_price("SOYBEANS", year)
        print(f"Soybean price {year}: {val}")
        if val:
            results.append({"commodity": "Soybeans", "year": year, "statistic": "Price Received", "unit": "$ / BU", "value": val})
    
    out_path = OUT_DIR / "usda_dekalb_county_benchmarks.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved {len(results)} records to {out_path}")

if __name__ == "__main__":
    main()
