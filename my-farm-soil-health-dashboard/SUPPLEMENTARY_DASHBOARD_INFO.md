# Supplementary Dashboard Info — Soil Health Intelligence Dashboard

## Project Overview

This dashboard is the final project deliverable for an agricultural data analytics course. It integrates four years of coursework (field boundary mapping, exploratory data analysis, satellite imagery processing, and soil data integration) into a single grower-level decision-support tool.

The analytical narrative is: **Soil drainage and water-holding capacity are the dominant drivers of vegetation performance differences across this Illinois farm, and this pattern is consistent across five growing seasons with different weather conditions.**

## Dataset Description

### Sources and Integration

| Layer | Primary Source | Spatial Scale | Temporal Scale | Files Used |
|-------|---------------|---------------|----------------|------------|
| **Field Boundaries** | OpenStreetMap / Overpass API | Field-level (10 fields) | Static (2024 extract) | `field_boundary.geojson` |
| **Soil** | USDA NRCS SSURGO | Map unit (mukey) | Static (most recent survey) | `ssurgo_summary.csv`, `ssurgo_full.csv` |
| **NDVI** | Sentinel-2 (ESA) + Landsat-8/9 (USGS) | 10m / 30m pixels | 2021–2025 growing seasons | `ndvi_year_*_composite.tif`, `ndvi_*_peak_95.tif` |
| **Weather** | NASA POWER reanalysis | Field centroid | Daily, 2021–2025 | `daily_weather.csv` |
| **Crops** | USDA NASS CDL | 30m pixels | Annual, 2021–2025 | `dekalb_demo_cdl_2021_2025_full_composition.csv` |

### Data Integration Process

1. **Field boundaries** were extracted from OpenStreetMap and verified as active farmland via CDL (>50% crop coverage).
2. **SSURGO soil data** was queried by field bounding box, yielding 247 horizon-level records across 16 map unit keys.
3. **Soil Health Score** (0–100) was computed per field by combining:
   - Drainage class (0–25 pts)
   - Organic matter % (0–25 pts)
   - Available water storage (0–25 pts)
   - pH balance (0–25 pts)
4. **NDVI composites** were read from year-specific GeoTIFFs and masked to field boundaries.
5. **Weather summaries** were computed from daily NASA POWER data (precipitation, temperature, GDD, heat stress days).
6. All layers were joined by `field_id` and `year` to produce the integrated dataset.

### Data Limitations

- **NDVI peak values** are derived from multi-year crop-specific peak TIFs, so year-to-year variation within the same crop is limited. The overall cross-field pattern (Houghton < Danabrook) is robust, but within-crop year-to-year deltas are approximate.
- **Weather data** is reanalysis (model-based) and may differ from on-station observations.
- **CDL accuracy** is ~85% for corn/soybeans; mixed fields with <70% dominant crop have higher uncertainty.
- **Soil data** is from the most recent SSURGO survey and may not reflect recent soil amendments or erosion.

## Dashboard Explanation

### How to Read the Dashboard

1. **KPI Banner**: Shows farm totals. If "Critical Alerts" > 0, scroll to the Alert Cards section first.
2. **Field Map**: Colored rectangles sized by acreage. Red = Critical, Orange = Warning, Green = Healthy.
3. **Soil Variability**: Bar charts showing how OM%, clay%, AWS, and pH differ across fields. Look for outliers.
4. **NDVI Correlation**: Scatter plot of Soil Health Score vs. Peak NDVI. The trend line shows the relationship. Points below the line are underperforming for their soil type.
5. **Weather Context**: Shows growing-season precipitation vs. GDD. If all low-NDVI fields cluster in one weather zone, weather might be the driver. If they're spread across weather conditions, soil is more likely.
6. **Alert Cards**: Prioritized by severity. Critical fields need agronomist attention. Warning fields need monitoring.

### Interactivity

- **Year Selector**: Toggle between individual years or view all 5 years. This shows whether soil-NDVI patterns persist across different weather regimes.
- **Crop Filter**: Focus on corn, soybeans, or wheat to remove crop-type confounding.
- **Alert Filter**: Show only Critical or Warning fields to prioritize farm visits.

## Analytical Interpretation

### Key Findings

1. **Two distinct soil groups exist**: 
   - **Well-drained Danabrook** (8 fields, scores 75–95)
   - **Very poorly drained Houghton** (2 fields, scores 70–75)

2. **Soil-NDVI correlation is negative for drainage**: Fields with very poor drainage have lower peak NDVI, even when organic matter is high (Houghton soils have 6–10% OM but still underperform).

3. **Temporal consistency supports soil causation**: 
   - osm-1062497612 (Houghton): Below-median NDVI in all 5 years
   - osm-746833241 (Houghton): Below-median NDVI in all 5 years
   - Weather varied (2022 was wet, 2023 was dry-normal), yet the same fields stayed low.

4. **Available water storage is the limiting factor**: Houghton fields have AWS of 3.1" and 4.8", while Danabrook fields range from 3.3" to 7.3". The very low AWS on osm-1062497612 (3.1") combined with poor drainage creates a waterlogging + drought stress paradox.

### Statistical Notes

This is an **observational study**, not a controlled experiment. We can say:
- "Fields with Houghton soils are consistently associated with lower NDVI"
- "The 5-year temporal consistency makes weather an unlikely primary cause"

We cannot say:
- "Houghton soil causes low NDVI" (confounders like management history, compaction, or microclimate could contribute)

The recommended next step is a **field visit with an agronomist** to validate the satellite findings with ground-truth observations.

## AI Usage Documentation

### How AI Was Used

1. **Architecture design**: AI proposed the skill structure, file layout, and dashboard component hierarchy based on the course project requirements.
2. **Data integration**: AI suggested how to join SSURGO horizon data with field boundaries, NDVI composites, and weather CSVs. The actual join logic was written and verified by the student.
3. **Soil Health Score formula**: AI proposed the 4-factor scoring rubric (drainage, OM, AWS, pH). The weights were adjusted based on agronomic literature and data inspection.
4. **Visualization layout**: AI designed the Observable Plot HTML template structure, color scheme, and interactivity patterns. The template was hand-coded and tested.
5. **Alert messaging**: AI drafted the alert logic and grower-facing messages. These were reviewed for accuracy and tone.
6. **Statistical validation**: AI used the experimental-design and statistical-analysis skills to check for pseudoreplication risks and confounding variables. The student verified all outputs against actual data.

### What Was Verified Manually

- All soil series names (Danabrook, Houghton, etc.) were cross-checked against SSURGO output
- All acreages were verified from GeoJSON properties
- All NDVI values were spot-checked against TIF files
- All weather summaries were verified against raw CSVs
- Alert thresholds were tuned by inspecting the actual data distribution

### Field Verification Case Study: Uncle Chuck's Airport (IS80)

During dashboard development, a data quality concern arose for field `osm-1062497610`. FAA records indicated an active private airport (IS80 — Uncle Chuck's Airport) at coordinates 41.9178°N, -88.7893°W, nearly identical to the field's centroid (41.9189°N, -88.7936°W). The 1,140-acre OpenStreetMap boundary for this field raised the possibility that non-farm land (runway, hangars, turf) was being included in the agricultural analysis, which would contaminate both NDVI and soil health metrics.

**Investigation steps:**
1. FAA Airport-Data.com confirmed IS80 as an operational private airport with a 2,300 ft turf runway
2. The field's OSM tags showed `landuse=farmland` and `crop=soy;maize`, suggesting the OSM mapper considered it agricultural
3. A phone call to the township (DeKalb, IL) confirmed the airstrip is historical and the land is now fully planted to corn
4. Satellite evidence supported this: CDL data showed <1% Grass/Pasture coverage annually (2021–2025), and NDVI performance (z-score +0.06) was average for well-drained Danabrook fields on the farm
5. The field was retained in the dashboard with a note in its map popup documenting the historical use

**Lesson learned:** No single data source is sufficient for agricultural verification. Combining satellite imagery (CDL, NDVI), public records (FAA, OSM), and ground-truth verification (local township contact) is necessary to resolve data quality issues. The dashboard now includes this note to inform the grower and maintain transparency.

### Limitations AI Could Not Solve

- AI cannot download or process raw satellite imagery; it only scripted the rasterio-based extraction.
- AI cannot perform a true causal experiment; the causation framing is intentionally cautious ("associated with" / "most likely driver").
- AI cannot replace an agronomist's field visit; the dashboard is a prioritization tool, not a diagnosis.

## Reproducibility

To regenerate this dashboard:

```bash
export DATA_PIPELINE_DATA_ROOT=/path/to/my-farm-advisor-runtime
python scripts/generate_soil_health_dashboard.py \
  --grower-slug il-dekalb-grower \
  --farm-slug dekalb-demo-farm
```

The script is deterministic: same input data always produces the same output (no random sampling).
