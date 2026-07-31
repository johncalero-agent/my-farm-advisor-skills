---
name: my-farm-soil-health-dashboard
version: 1.0.0
author: Farm Advisor
---

# Skill: my-farm-soil-health-dashboard

## When to Use This Skill

Generate an interactive, grower-level Soil Health Intelligence Dashboard that integrates SSURGO soil data, Sentinel/Landsat NDVI, NASA POWER weather, and CDL crop records into a single offline HTML file.

Use this skill when:
- A grower needs to understand which fields have soil-related constraints
- You want to correlate soil variability with vegetation performance
- You need to produce an actionable, field-prioritized report with alerts
- The deliverable must open offline in any modern browser

## Prerequisites

- Completed farm pipeline with field boundaries, SSURGO soil, weather, and satellite data
- `DATA_PIPELINE_DATA_ROOT` environment variable set
- Python 3.10+ with pandas, numpy

## Quick Start

```bash
export DATA_PIPELINE_DATA_ROOT=/path/to/my-farm-advisor-runtime
python scripts/generate_soil_health_dashboard.py \
  --grower-slug il-dekalb-grower \
  --farm-slug dekalb-demo-farm
```

Output: `${DATA_PIPELINE_DATA_ROOT}/data-pipeline/growers/<grower>/farms/<farm>/derived/dashboards/soil_health_dashboard.html`

## Dashboard Story

**Soil Drainage and Water-Holding Capacity Drive Vegetation Performance**

The dashboard tests whether fields with poorly drained soils and low available water storage show consistently lower NDVI across multiple growing seasons, after controlling for crop type and weather.

## Key Features

- **KPI Banner**: Total fields, acreage, average soil health score, dominant soil types
- **Geospatial Map**: Field boundaries colored by soil health score or drainage class
- **Soil Variability Charts**: OM%, AWS, Clay%, pH distributions across fields
- **NDVI Correlation**: Soil Health Score vs. Peak/Mean NDVI (crop-normalized)
- **Weather Context**: Annual precipitation and GDD to rule out weather confounding
- **Field Alert Cards**: Severity-based alerts with agronomic recommendations
- **Year Selector**: 2021–2025 interactivity to show temporal consistency

## Navigation

- Start: `README.md`
- Local instructions: `AGENTS.md`
- Generation script: `scripts/generate_soil_health_dashboard.py`
- HTML template: `templates/dashboard_template.html`
