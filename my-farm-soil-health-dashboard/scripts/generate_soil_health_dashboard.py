#!/usr/bin/env python3
"""Generate a grower-level Soil Health Intelligence Dashboard.

Integrates SSURGO soil, Sentinel/Landsat NDVI, NASA POWER weather, and CDL crops
into a single interactive offline HTML dashboard with field alerts and agronomic
recommendations.

Usage:
    python generate_soil_health_dashboard.py \
        --grower-slug il-dekalb-grower \
        --farm-slug dekalb-demo-farm

Output:
    .../derived/dashboards/soil_health_dashboard.html
"""

from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
_DATA_ROOT = Path(os.environ.get("DATA_PIPELINE_DATA_ROOT", "/tmp/my-farm-advisor-runtime"))
_RUNTIME_BASE = _DATA_ROOT / "data-pipeline"
_GROWERS_ROOT = _RUNTIME_BASE / "growers"

SKILL_DIR = Path(__file__).resolve().parent.parent


def _farm_dir(grower: str, farm: str) -> Path:
    return _GROWERS_ROOT / grower / "farms" / farm


def _fields_dir(grower: str, farm: str) -> Path:
    return _farm_dir(grower, farm) / "fields"


def _field_dir(grower: str, farm: str, field: str) -> Path:
    return _fields_dir(grower, farm) / field


def _field_boundary_path(grower: str, farm: str, field: str) -> Path:
    return _field_dir(grower, farm, field) / "boundary" / "field_boundary.geojson"


def _field_soil_summary_path(grower: str, farm: str, field: str) -> Path:
    return _field_dir(grower, farm, field) / "soil" / "ssurgo_summary.csv"


def _field_soil_full_path(grower: str, farm: str, field: str) -> Path:
    return _field_dir(grower, farm, field) / "soil" / "ssurgo_full.csv"


def _field_ndvi_summary_path(grower: str, farm: str, field: str) -> Path:
    return _field_dir(grower, farm, field) / "derived" / "summaries" / "ndvi_yearly_summary.json"


def _field_ndvi_card_path(grower: str, farm: str, field: str) -> Path:
    return _field_dir(grower, farm, field) / "derived" / "summaries" / "ndvi_card_summary.json"


def _field_weather_path(grower: str, farm: str, field: str) -> Path:
    return _field_dir(grower, farm, field) / "weather" / "daily_weather.csv"


def _farm_tables_dir(grower: str, farm: str) -> Path:
    return _farm_dir(grower, farm) / "derived" / "tables"


def _output_dir(grower: str, farm: str) -> Path:
    return _farm_dir(grower, farm) / "derived" / "dashboards"


# ---------------------------------------------------------------------------
# Soil Health Score (Option B)
# ---------------------------------------------------------------------------
DRAINAGE_SCORES = {
    "Well drained": 25,
    "Moderately well drained": 20,
    "Somewhat poorly drained": 15,
    "Poorly drained": 10,
    "Very poorly drained": 5,
}


def _drainage_points(drainage_class: str) -> int:
    return DRAINAGE_SCORES.get(drainage_class, 15)


def _om_points(om_pct: float) -> int:
    if om_pct >= 5.0:
        return 25
    if om_pct >= 3.0:
        return 20
    if om_pct >= 2.0:
        return 15
    return 10


def _aws_points(aws_inches: float) -> int:
    if aws_inches >= 6.0:
        return 25
    if aws_inches >= 4.0:
        return 20
    if aws_inches >= 3.0:
        return 15
    return 10


def _ph_points(ph: float) -> int:
    if 6.0 <= ph <= 7.0:
        return 25
    if 5.5 <= ph < 6.0 or 7.0 < ph <= 7.5:
        return 20
    return 10


def compute_soil_health_score(row: pd.Series) -> dict[str, Any]:
    """Compute Soil Health Score (0-100) from SSURGO summary row."""
    drainage = row.get("drainage_class", "Moderately well drained")
    om = float(row.get("avg_om_pct", 0))
    aws = float(row.get("total_aws_inches", 0))
    ph = float(row.get("avg_ph", 7.0))

    d_pts = _drainage_points(drainage)
    om_pts = _om_points(om)
    aws_pts = _aws_points(aws)
    ph_pts = _ph_points(ph)

    total = d_pts + om_pts + aws_pts + ph_pts

    return {
        "soil_health_score": total,
        "drainage_points": d_pts,
        "om_points": om_pts,
        "aws_points": aws_pts,
        "ph_points": ph_pts,
        "drainage_class": drainage,
        "avg_om_pct": om,
        "total_aws_inches": aws,
        "avg_ph": ph,
        "dominant_soil": row.get("dominant_soil", "Unknown"),
        "avg_clay_pct": float(row.get("avg_clay_pct", 0)),
        "avg_sand_pct": float(row.get("avg_sand_pct", 0)),
        "avg_cec": float(row.get("avg_cec", 0)),
        "erosion_risk": row.get("erosion_risk", "unknown"),
    }


# ---------------------------------------------------------------------------
# NDVI loading
# ---------------------------------------------------------------------------
def _read_ndvi_from_tif(tif_path: Path, boundary_path: Path) -> float | None:
    """Read mean NDVI from a GeoTIFF within a field boundary."""
    if not tif_path.exists():
        return None
    try:
        import rasterio
        from rasterio.mask import mask
        import geopandas as gpd
        import numpy as np

        gdf = gpd.read_file(boundary_path)
        with rasterio.open(tif_path) as src:
            gdf_proj = gdf.to_crs(src.crs)
            clipped, _ = mask(src, gdf_proj.geometry, crop=True, filled=False)
        array = np.ma.filled(clipped[0], np.nan).astype(float)
        valid = array[np.isfinite(array)]
        if valid.size > 0:
            return float(np.nanmean(valid))
    except Exception as e:
        print(f"    WARNING: Could not read NDVI from {tif_path}: {e}")
    return None


def load_ndvi_for_field(grower: str, farm: str, field: str) -> list[dict[str, Any]]:
    """Load yearly NDVI summaries for a field from actual composite TIFs."""
    path = _field_ndvi_summary_path(grower, farm, field)
    if not path.exists():
        return []

    with open(path) as f:
        data = json.load(f)

    # Also try to read from card summary as fallback
    card_path = _field_ndvi_card_path(grower, farm, field)
    card_baselines = {}
    if card_path.exists():
        with open(card_path) as cf:
            cards = json.load(cf)
        for card_key, card_data in cards.get("cards", {}).items():
            if "mean_ndvi" in card_data:
                card_baselines[card_key] = card_data["mean_ndvi"]

    boundary_path = _field_boundary_path(grower, farm, field)
    results = []
    for year_data in data.get("years", []):
        year = year_data.get("year")
        crop = year_data.get("crop_name", "Unknown")

        # Try to read from year-specific composite TIF
        tif_path = _field_dir(grower, farm, field) / "derived" / "features" / f"ndvi_year_{year}_composite.tif"
        mean_ndvi = _read_ndvi_from_tif(tif_path, boundary_path)

        # Fallback to card summary if TIF read fails
        if mean_ndvi is None:
            if crop == "Corn":
                mean_ndvi = card_baselines.get("corn")
            elif crop == "Soybeans":
                mean_ndvi = card_baselines.get("soybean")
            elif crop == "Winter Wheat":
                mean_ndvi = 0.35

        # Peak NDVI: try crop-specific peak TIF, fallback to card
        peak_ndvi = None
        if crop == "Corn":
            peak_tif = _field_dir(grower, farm, field) / "derived" / "features" / "ndvi_corn_peak_95.tif"
            peak_ndvi = _read_ndvi_from_tif(peak_tif, boundary_path)
            if peak_ndvi is None:
                peak_ndvi = card_baselines.get("corn_peak_95")
        elif crop == "Soybeans":
            peak_tif = _field_dir(grower, farm, field) / "derived" / "features" / "ndvi_soybean_peak_95.tif"
            peak_ndvi = _read_ndvi_from_tif(peak_tif, boundary_path)
            if peak_ndvi is None:
                peak_ndvi = card_baselines.get("soybean_peak_95")
        elif crop == "Winter Wheat":
            peak_ndvi = mean_ndvi  # Use mean as proxy for wheat

        # Always try to read corn peak NDVI if corn was planted
        corn_peak_ndvi = None
        corn_peak_tif = _field_dir(grower, farm, field) / "derived" / "features" / "ndvi_corn_peak_95.tif"
        corn_peak_ndvi = _read_ndvi_from_tif(corn_peak_tif, boundary_path)
        if corn_peak_ndvi is None:
            corn_peak_ndvi = card_baselines.get("corn_peak_95")

        results.append({
            "field_id": field,
            "year": year,
            "crop": crop,
            "scene_count": year_data.get("scene_count", 0),
            "peak_ndvi": peak_ndvi,
            "corn_peak_ndvi": corn_peak_ndvi,
            "mean_ndvi": mean_ndvi,
        })
    return results


# ---------------------------------------------------------------------------
# Weather loading
# ---------------------------------------------------------------------------
def load_weather_summary(grower: str, farm: str, field: str, year: int) -> dict[str, Any]:
    """Compute annual weather summary for a field-year."""
    path = _field_weather_path(grower, farm, field)
    if not path.exists():
        return {}

    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])
    df = df[df["date"].dt.year == year].copy()

    if df.empty:
        return {}

    # Convert to Fahrenheit and inches
    df["tmax_f"] = df["T2M_MAX"] * 9 / 5 + 32
    df["tmin_f"] = df["T2M_MIN"] * 9 / 5 + 32
    df["tmean_f"] = df["T2M"] * 9 / 5 + 32
    df["precip_in"] = df["PRECTOTCORR"] / 25.4

    # GDD (base 50, cap 86)
    df["gdd"] = df[["tmax_f", "tmin_f"]].mean(axis=1).clip(50, 86) - 50
    df["gdd"] = df["gdd"].clip(lower=0)

    # Growing season: DOY 90-320
    df["doy"] = df["date"].dt.dayofyear
    growing = df[(df["doy"] >= 90) & (df["doy"] <= 320)]

    return {
        "total_precip_in": float(df["precip_in"].sum()),
        "growing_season_precip_in": float(growing["precip_in"].sum()) if not growing.empty else 0,
        "avg_temp_f": float(df["tmean_f"].mean()),
        "max_temp_f": float(df["tmax_f"].max()),
        "heat_stress_days": int((df["tmax_f"] > 95).sum()),
        "season_gdd": float(growing["gdd"].sum()) if not growing.empty else 0,
        "n_days": len(df),
    }


# ---------------------------------------------------------------------------
# USDA Benchmarks
# ---------------------------------------------------------------------------
def load_usda_benchmarks(grower: str, farm: str) -> dict[str, Any]:
    """Load USDA county yield and price benchmarks."""
    path = _farm_tables_dir(grower, farm) / "usda_dekalb_county_benchmarks.json"
    if not path.exists():
        return {}
    with open(path) as f:
        rows = json.load(f)
    out: dict[str, Any] = {}
    for r in rows:
        key = (r["commodity"], r["year"], r["statistic"])
        out[key] = r["value"]
    return out


# ---------------------------------------------------------------------------
# Drainage Score (inverse of penalty; higher = better)
# ---------------------------------------------------------------------------
DRAINAGE_SCORE_MAP = {
    "Well drained": 100,
    "Moderately well drained": 80,
    "Somewhat poorly drained": 50,
    "Poorly drained": 25,
    "Very poorly drained": 0,
}


def compute_drainage_score(drainage_class: str) -> int:
    return DRAINAGE_SCORE_MAP.get(drainage_class, 50)


# ---------------------------------------------------------------------------
# Financial metrics
# ---------------------------------------------------------------------------
def compute_financial_metrics(
    records: list[dict[str, Any]],
    benchmarks: dict,
) -> None:
    """Add estimated yield, revenue, and revenue gap to each field-year."""
    # Group field-years by crop and year to compute median NDVI for calibration
    crop_year_ndvi: dict[tuple[str, int], list[float]] = {}
    for r in records:
        for ny in r["ndvi_years"]:
            if ny.get("peak_ndvi") is not None and ny["crop"] not in ("Winter Wheat", "Unknown"):
                key = (ny["crop"], ny["year"])
                crop_year_ndvi.setdefault(key, []).append(ny["peak_ndvi"])

    crop_year_median_ndvi = {
        k: float(np.median(v)) for k, v in crop_year_ndvi.items() if v
    }

    for r in records:
        for ny in r["ndvi_years"]:
            crop = ny["crop"]
            year = ny["year"]
            peak = ny.get("peak_ndvi")

            # Corn-specific yield if corn was planted but is not the dominant crop
            # Compute BEFORE dominant crop yield so it runs even when dominant crop data is missing
            corn_acres = ny.get("corn_acres", 0)
            if corn_acres > 0 and crop != "Corn":
                corn_peak = ny.get("corn_peak_ndvi")
                if corn_peak is not None and corn_peak > 0:
                    corn_county_yield = benchmarks.get(("Corn", year, "Yield"))
                    corn_price = benchmarks.get(("Corn", year, "Price Received"))
                    if corn_county_yield is not None and corn_price is not None:
                        corn_median = crop_year_median_ndvi.get(("Corn", year), corn_peak)
                        if corn_median and corn_median > 0:
                            corn_est = corn_county_yield * (corn_peak / corn_median)
                        else:
                            corn_est = corn_county_yield
                        corn_est = max(50, min(corn_est, 320))
                        ny["corn_estimated_yield"] = round(corn_est, 1)
                        ny["corn_county_yield"] = corn_county_yield
                        ny["corn_price"] = corn_price
                        ny["corn_revenue"] = round(corn_est * corn_price * corn_acres, 0)
                        ny["corn_benchmark_revenue"] = round(corn_county_yield * corn_price * corn_acres, 0)
                        ny["corn_revenue_gap"] = round(ny["corn_revenue"] - ny["corn_benchmark_revenue"], 0)

            # Skip wheat and missing NDVI
            if crop == "Winter Wheat" or peak is None:
                ny["estimated_yield"] = None
                ny["revenue"] = None
                ny["benchmark_revenue"] = None
                ny["revenue_gap"] = None
                continue

            # County benchmark yield and price
            county_yield = benchmarks.get((crop, year, "Yield"))
            price = benchmarks.get((crop, year, "Price Received"))

            if county_yield is None or price is None:
                ny["estimated_yield"] = None
                ny["revenue"] = None
                ny["benchmark_revenue"] = None
                ny["revenue_gap"] = None
                continue

            # County-calibrated yield estimate
            median_ndvi = crop_year_median_ndvi.get((crop, year), peak)
            if median_ndvi and median_ndvi > 0:
                estimated_yield = county_yield * (peak / median_ndvi)
            else:
                estimated_yield = county_yield

            # Clamp to realistic bounds
            if crop == "Corn":
                estimated_yield = max(50, min(estimated_yield, 320))
            elif crop == "Soybeans":
                estimated_yield = max(20, min(estimated_yield, 100))

            acres = r["area_acres"]
            # Round yield first so stored values are internally consistent
            ny["estimated_yield"] = round(estimated_yield, 1)
            revenue = ny["estimated_yield"] * price * acres
            benchmark_revenue = county_yield * price * acres
            revenue_gap = revenue - benchmark_revenue

            ny["revenue"] = round(revenue, 0)
            ny["benchmark_revenue"] = round(benchmark_revenue, 0)
            ny["revenue_gap"] = round(revenue_gap, 0)
            ny["county_yield"] = county_yield
            ny["price"] = price

    # Compute field-level aggregated financials (only for years with data)
    for r in records:
        fin_years = [ny for ny in r["ndvi_years"] if ny.get("revenue_gap") is not None]
        if fin_years:
            r["avg_revenue_gap"] = round(float(np.mean([ny["revenue_gap"] for ny in fin_years])), 0)
            r["total_revenue_gap"] = round(float(np.sum([ny["revenue_gap"] for ny in fin_years])), 0)
            r["avg_estimated_yield"] = round(float(np.mean([ny["estimated_yield"] for ny in fin_years])), 1)
            r["financial_years_count"] = len(fin_years)
        else:
            r["avg_revenue_gap"] = 0
            r["total_revenue_gap"] = 0
            r["avg_estimated_yield"] = None
            r["financial_years_count"] = 0


# ---------------------------------------------------------------------------
# Composite Field Performance Score
# ---------------------------------------------------------------------------
def compute_composite_scores(records: list[dict[str, Any]]) -> None:
    """Compute composite score: NDVI×0.40 + Soil Health×0.30 + Drainage×0.30."""
    # Compute NDVI percentile for each field (across all years, peak NDVI)
    all_peaks = []
    for r in records:
        for ny in r["ndvi_years"]:
            if ny.get("peak_ndvi") is not None:
                all_peaks.append(ny["peak_ndvi"])
    peak_min = float(np.min(all_peaks)) if all_peaks else 0.2
    peak_max = float(np.max(all_peaks)) if all_peaks else 0.9
    peak_range = max(peak_max - peak_min, 0.01)

    for r in records:
        peaks = [ny["peak_ndvi"] for ny in r["ndvi_years"] if ny.get("peak_ndvi") is not None]
        avg_peak = float(np.mean(peaks)) if peaks else peak_min
        ndvi_performance = 100 * (avg_peak - peak_min) / peak_range
        ndvi_performance = max(0, min(100, ndvi_performance))

        soil_health = r.get("soil_health_score", 50)
        drainage_score = compute_drainage_score(r.get("drainage_class", ""))

        composite = (
            ndvi_performance * 0.40 +
            soil_health * 0.30 +
            drainage_score * 0.30
        )
        r["composite_score"] = round(composite, 1)
        r["ndvi_performance"] = round(ndvi_performance, 1)
        r["drainage_score"] = drainage_score


# ---------------------------------------------------------------------------
# Alert generation
# ---------------------------------------------------------------------------
def generate_field_alert(field_data: dict[str, Any]) -> dict[str, Any]:
    """Generate alert level and recommendation based on yield gap."""
    est_yield = field_data.get("estimated_yield")
    county_yield = field_data.get("county_yield")

    if est_yield is not None and county_yield is not None:
        gap = est_yield - county_yield
        if gap < -10:
            return {
                "level": "critical",
                "icon": "🔴",
                "title": "Well Below Benchmark",
                "message": f"Field {field_data['field_id']}: Est. Yield {est_yield} bu/ac vs County {county_yield} bu/ac ({gap:.1f} bu/ac below benchmark).",
                "recommendation": "Schedule agronomist visit to investigate yield-limiting factors. Consider soil sampling and compaction testing.",
            }
        elif gap < -5:
            return {
                "level": "warning",
                "icon": "🟡",
                "title": "Below Benchmark",
                "message": f"Field {field_data['field_id']}: Est. Yield {est_yield} bu/ac vs County {county_yield} bu/ac ({gap:.1f} bu/ac below benchmark).",
                "recommendation": "Review management practices and consider targeted soil amendments.",
            }
        else:
            return {
                "level": "healthy",
                "icon": "🟢",
                "title": "At or Above Benchmark",
                "message": f"Field {field_data['field_id']}: Est. Yield {est_yield} bu/ac vs County {county_yield} bu/ac ({gap:.1f} bu/ac).",
                "recommendation": "Continue current management practices.",
            }
    else:
        return {
            "level": "no-data",
            "icon": "⬜",
            "title": "No Yield Data",
            "message": f"Field {field_data['field_id']}: No yield benchmark data available.",
            "recommendation": "N/A",
        }


# ---------------------------------------------------------------------------
# Main integration
# ---------------------------------------------------------------------------
def integrate_data(grower: str, farm: str, focus_year: int | None = None) -> dict[str, Any]:
    """Load and integrate all data sources for the dashboard."""
    fields_dir = _fields_dir(grower, farm)
    if not fields_dir.exists():
        raise FileNotFoundError(f"Fields directory not found: {fields_dir}")

    field_slugs = sorted([d.name for d in fields_dir.iterdir() if d.is_dir() and d.name.startswith("osm-")])

    records = []
    for field in field_slugs:
        # Soil
        soil_path = _field_soil_summary_path(grower, farm, field)
        if not soil_path.exists():
            print(f"  WARNING: No soil data for {field}, skipping")
            continue

        soil_df = pd.read_csv(soil_path)
        if soil_df.empty:
            continue
        soil_row = soil_df.iloc[0]
        soil_metrics = compute_soil_health_score(soil_row)

        # Boundary area + geometry
        boundary_path = _field_boundary_path(grower, farm, field)
        area_acres = 0
        boundary_geojson = None
        if boundary_path.exists():
            with open(boundary_path) as f:
                boundary = json.load(f)
            area_acres = boundary["features"][0]["properties"].get("area_acres", 0)
            # Extract polygon geometry for the map
            boundary_geojson = {
                "type": "Feature",
                "properties": {
                    "field_id": field,
                    "area_acres": area_acres,
                },
                "geometry": boundary["features"][0]["geometry"],
            }

        # NDVI by year
        ndvi_years = load_ndvi_for_field(grower, farm, field)

        # Filter to focus year BEFORE financial/composite computation
        if focus_year is not None:
            ndvi_years = [ny for ny in ndvi_years if ny["year"] == focus_year]

        # Weather by year
        for ny in ndvi_years:
            ny.update(load_weather_summary(grower, farm, field, ny["year"]))

        records.append({
            "field_id": field,
            "area_acres": area_acres,
            "boundary": boundary_geojson,
            **soil_metrics,
            "ndvi_years": ndvi_years,
        })

    # Inject CDL crop composition data (dominant crop, corn acres per year)
    farm_code = farm.replace("-farm", "").replace("-", "_")
    cdl_csv_path = _farm_tables_dir(grower, farm) / f"{farm_code}_cdl_2021_2025_full_composition.csv"
    if cdl_csv_path.exists():
        cdl_df = pd.read_csv(cdl_csv_path)
        for r in records:
            field_cdl = cdl_df[cdl_df["field_id"] == r["field_id"]]
            for ny in r["ndvi_years"]:
                year_cdl = field_cdl[field_cdl["year"] == ny["year"]]
                if not year_cdl.empty:
                    dominant = year_cdl.loc[year_cdl["pct"].idxmax()]
                    ny["dominant_crop"] = dominant["crop_name"]
                    corn_row = year_cdl[year_cdl["crop_name"] == "Corn"]
                    if not corn_row.empty:
                        ny["corn_acres"] = round(corn_row.iloc[0]["pixel_count"] * 0.222, 1)
                    else:
                        ny["corn_acres"] = 0
                else:
                    ny["dominant_crop"] = ny.get("crop", "Unknown")
                    ny["corn_acres"] = 0

    # Compute farm-wide NDVI stats for z-scores
    all_peak_ndvi = []
    all_mean_ndvi = []
    for r in records:
        for ny in r["ndvi_years"]:
            if ny.get("peak_ndvi") is not None:
                all_peak_ndvi.append(ny["peak_ndvi"])
            if ny.get("mean_ndvi") is not None:
                all_mean_ndvi.append(ny["mean_ndvi"])

    peak_median = np.median(all_peak_ndvi) if all_peak_ndvi else 0.5
    mean_median = np.median(all_mean_ndvi) if all_mean_ndvi else 0.4
    peak_std = np.std(all_peak_ndvi) if all_peak_ndvi else 0.1
    mean_std = np.std(all_mean_ndvi) if all_mean_ndvi else 0.1

    # Enrich records with z-scores and years below median
    for r in records:
        peaks = [ny["peak_ndvi"] for ny in r["ndvi_years"] if ny.get("peak_ndvi") is not None]
        means = [ny["mean_ndvi"] for ny in r["ndvi_years"] if ny.get("mean_ndvi") is not None]

        r["avg_peak_ndvi"] = float(np.mean(peaks)) if peaks else None
        r["avg_mean_ndvi"] = float(np.mean(means)) if means else None
        r["peak_ndvi_zscore"] = float((r["avg_peak_ndvi"] - peak_median) / peak_std) if peaks and peak_std > 0 else 0
        r["mean_ndvi_zscore"] = float((r["avg_mean_ndvi"] - mean_median) / mean_std) if means and mean_std > 0 else 0
        r["years_below_median"] = sum(1 for p in peaks if p < peak_median)
        r["years_above_median"] = sum(1 for p in peaks if p >= peak_median)

    # Load USDA benchmarks and compute financial + composite metrics
    benchmarks = load_usda_benchmarks(grower, farm)
    compute_financial_metrics(records, benchmarks)
    compute_composite_scores(records)

    # Set field-level yield data from the latest corn year
    for r in records:
        corn_years = [ny for ny in r["ndvi_years"] if ny.get("crop") == "Corn" and ny.get("estimated_yield") is not None]
        if corn_years:
            latest = corn_years[-1]
            r["estimated_yield"] = latest["estimated_yield"]
            r["county_yield"] = latest["county_yield"]
            r["yield_gap"] = round(r["estimated_yield"] - r["county_yield"], 1)
            r["analysis_year"] = latest["year"]
            r["analysis_crop"] = "Corn"
        else:
            r["estimated_yield"] = None
            r["county_yield"] = None
            r["yield_gap"] = None
            r["analysis_year"] = None
            r["analysis_crop"] = None

    # Generate alert based on yield data
    for r in records:
        r["alert"] = generate_field_alert(r)

    # Farm summary
    total_acres = sum(r["area_acres"] for r in records)
    avg_score = float(np.mean([r["soil_health_score"] for r in records])) if records else 0
    avg_composite = float(np.mean([r["composite_score"] for r in records])) if records else 0
    yield_gaps = [r.get("yield_gap") for r in records if r.get("yield_gap") is not None]
    fields_below_benchmark = sum(1 for g in yield_gaps if g < 0)
    avg_yield_gap = round(float(np.mean(yield_gaps)), 1) if yield_gaps else 0

    # Build farm-level GeoJSON FeatureCollection for the map
    farm_geojson = {
        "type": "FeatureCollection",
        "features": [r["boundary"] for r in records if r.get("boundary")],
    }

    return {
        "grower": grower,
        "farm": farm,
        "total_fields": len(records),
        "total_acres": round(total_acres, 1),
        "avg_soil_health_score": round(avg_score, 1),
        "avg_composite_score": round(avg_composite, 1),
        "fields_below_benchmark": fields_below_benchmark,
        "avg_yield_gap": avg_yield_gap,
        "fields": records,
        "median_peak_ndvi": float(peak_median),
        "median_mean_ndvi": float(mean_median),
        "farm_geojson": farm_geojson,
    }


# ---------------------------------------------------------------------------
# HTML generation
# ---------------------------------------------------------------------------
def render_dashboard(data: dict[str, Any], output_path: Path) -> None:
    """Render the integrated data into an Observable Plot HTML dashboard."""
    template_path = SKILL_DIR / "templates" / "dashboard_template.html"
    if not template_path.exists():
        raise FileNotFoundError(f"Template not found: {template_path}")

    with open(template_path) as f:
        template = f.read()

    # Embed data as JSON
    data_json = json.dumps(data, indent=2, default=str)
    html = template.replace("{{DASHBOARD_DATA}}", data_json)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w") as f:
        f.write(html)

    print(f"Dashboard saved: {output_path}")



# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grower-slug", required=True)
    parser.add_argument("--farm-slug", required=True)
    parser.add_argument("--data-root", default=os.environ.get("DATA_PIPELINE_DATA_ROOT"))
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--year", type=int, default=None, help="Focus on single year (default: all)")
    parser.add_argument("--crop-filter", default=None, help="Filter to crop (Corn, Soybeans, Winter Wheat)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    global _DATA_ROOT, _RUNTIME_BASE, _GROWERS_ROOT
    if args.data_root:
        _DATA_ROOT = Path(args.data_root)
        _RUNTIME_BASE = _DATA_ROOT / "data-pipeline"
        _GROWERS_ROOT = _RUNTIME_BASE / "growers"

    grower, farm = args.grower_slug, args.farm_slug

    print(f"Integrating data for {grower} / {farm}...")
    data = integrate_data(grower, farm, focus_year=args.year)

    if args.crop_filter:
        for f in data["fields"]:
            f["ndvi_years"] = [ny for ny in f["ndvi_years"] if ny["crop"] == args.crop_filter]
        data["fields"] = [f for f in data["fields"] if f["ndvi_years"]]

    data["total_fields"] = len(data["fields"])

    if args.output_dir:
        out_dir = Path(args.output_dir)
    else:
        out_dir = _output_dir(grower, farm)

    out_path = out_dir / "soil_health_dashboard.html"
    render_dashboard(data, out_path)

    # Also save raw JSON for debugging
    json_path = out_dir / "soil_health_data.json"
    with open(json_path, "w") as f:
        json.dump(data, f, indent=2, default=str)
    print(f"Raw data saved: {json_path}")

    print(f"\nDashboard complete: {out_path}")
    print(f"Open this file in any modern browser to view the interactive dashboard.")


if __name__ == "__main__":
    main()
