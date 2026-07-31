#!/usr/bin/env python3
"""Verify financial calculations from the dashboard generation against raw data."""

import json
import os
import sys
from pathlib import Path

DATA_ROOT = Path(os.environ.get("DATA_PIPELINE_DATA_ROOT", "/home/coder/my-farm-advisor-runtime"))
JSON_PATH = DATA_ROOT / "data-pipeline" / "growers" / "il-dekalb-grower" / "farms" / "dekalb-demo-farm" / "derived" / "dashboards" / "soil_health_data.json"
USDA_PATH = DATA_ROOT / "data-pipeline" / "growers" / "il-dekalb-grower" / "farms" / "dekalb-demo-farm" / "derived" / "tables" / "usda_dekalb_county_benchmarks.json"

with open(JSON_PATH) as f:
    data = json.load(f)
with open(USDA_PATH) as f:
    benchmarks = json.load(f)

bench_dict = {}
for b in benchmarks:
    bench_dict[(b["commodity"], b["year"], b["statistic"])] = b["value"]

print("=" * 72)
print("FINANCIAL VERIFICATION REPORT")
print("=" * 72)

errors = 0
warnings = 0

for field in data["fields"]:
    fid = field["field_id"][-4:]
    for ny in field["ndvi_years"]:
        if ny.get("revenue_gap") is None:
            continue
        
        crop = ny["crop"]
        year = ny["year"]
        peak = ny["peak_ndvi"]
        
        county_yield = bench_dict.get((crop, year, "Yield"))
        price = bench_dict.get((crop, year, "Price Received"))
        
        if county_yield is None or price is None:
            print(f"  WARN: Field ...{fid} {year} {crop}: Missing USDA benchmark")
            warnings += 1
            continue
        
        est_yield = ny["estimated_yield"]
        rev = ny["revenue"]
        bench_rev = ny["benchmark_revenue"]
        gap = ny["revenue_gap"]
        
        expected_gap = rev - bench_rev if rev is not None and bench_rev is not None else None
        expected_rev = est_yield * price * field["area_acres"] if est_yield else None
        expected_bench = county_yield * price * field["area_acres"]
        
        ok = True
        if expected_gap is not None and abs(gap - expected_gap) > 1:
            print(f"  ERROR: Field ...{fid} {year} {crop}: gap mismatch")
            print(f"    Reported gap: ${gap:,.0f}, Expected: ${expected_gap:,.0f}")
            errors += 1
            ok = False
        if expected_rev is not None and abs(rev - round(expected_rev, 0)) > 1:
            print(f"  ERROR: Field ...{fid} {year} {crop}: revenue mismatch")
            errors += 1
            ok = False
        if round(expected_bench, 0) != bench_rev:
            print(f"  ERROR: Field ...{fid} {year} {crop}: benchmark revenue mismatch")
            errors += 1
            ok = False
        
        if ok:
            print(f"  OK: ...{fid} {year} {crop}: gap=${gap:+,.0f} (rev=${rev:,.0f} - bench=${bench_rev:,.0f})")

print()
print(f"  Fields with financial data: {sum(1 for f in data['fields'] for ny in f['ndvi_years'] if ny.get('revenue_gap') is not None)}")
print(f"  Total Revenue Gap: ${data['total_revenue_gap']:,.0f}")
print(f"  Total Potential Recovery: ${data['total_potential_recovery']:,.0f}")
print()
print(f"  ERRORS: {errors}")
print(f"  WARNINGS: {warnings}")
print(f"  {'PASS' if errors == 0 else 'FAIL'}")
print("=" * 72)
