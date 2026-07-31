---
name: my-farm-soil-health-dashboard
version: 1.0.0
---

# PROVENANCE

## Source

- **SSURGO soil data**: USDA NRCS Soil Survey Geographic Database, extracted via pipeline scripts in `my-farm-advisor/data-pipeline`
- **NDVI satellite data**: Sentinel-2 and Landsat-8/9, processed through the canonical pipeline
- **Weather data**: NASA POWER reanalysis, downloaded via `my-farm-advisor/weather/nasa-power-weather` workflow
- **CDL crop data**: USDA NASS Cropland Data Layer
- **Field boundaries**: OpenStreetMap / Overpass API

## Creation

This skill was created as the final project deliverable for an agricultural data analytics course. It builds on Assignments 1–3 (field boundaries, EDA, and field-season dashboard) and extends them into a grower-level soil intelligence product.

## Dependencies

- `my-farm-advisor` (umbrella skill) for data pipeline conventions
- `my-farm-field-season-dashboard` (Assignment 3) for NDVI/weather integration patterns
- Python 3.10+, pandas, numpy
- Observable Plot (JavaScript, loaded via CDN)
