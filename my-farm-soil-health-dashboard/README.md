# Row Crop Intelligence Dashboard

A reusable skill that produces a grower-level **Row Crop Intelligence Dashboard** combining SSURGO soil data, satellite NDVI, NASA POWER weather, CDL crop records, and USDA county benchmarks into a single interactive offline HTML file.

## What It Does

This dashboard answers a critical farm management question: **How much revenue is each field leaving on the table relative to the county benchmark, and what soil constraints are driving the gap?**

Rather than a static report, it builds an interactive experience that:

1. Reads SSURGO soil summaries for every field in the farm
2. Pulls NDVI composites (Sentinel + Landsat) across 5 years (2021–2025)
3. Calculates a **Soil Health Score** from drainage, organic matter, water storage, and pH
4. Computes a **Composite Field Performance Score** (NDVI Performance × 0.40 + Soil Health × 0.30 + Drainage Score × 0.30)
5. Estimates field-level yield from NDVI using a **county-calibrated regression**
6. Multiplies estimated yield by USDA marketing-year prices to compute **field revenue** and **revenue gap vs. county**
7. Generates **field-level alerts** with agronomic recommendations
8. Produces a single HTML file that opens in any browser — no server required

## Dashboard Sections

### Always Visible (Primary Story)

| Section | What It Shows |
|---------|---------------|
| **KPI Banner** | Total fields, acreage, average composite score, critical alerts, total revenue gap |
| **Yield Bar Chart** (Observable Plot) | Estimated yield per field vs. county benchmark, toggleable by corn year (2021–2023) |
| **Financial Performance Bar Chart** (Observable Plot) | Revenue gap per field vs. DeKalb County, IL benchmark (red = underperforming, green = outperforming); total loss from underperforming fields |
| **Field Map** | Satellite imagery with field boundaries colored by composite score; click to filter. Three views: Soil Health, Crop Rotation (dominant crop by year), and Weather (precip / max temp / GDD / heat stress with extreme-weather alerts) |
| **Field Alert Cards** | Left column; severity-based cards (Critical/Warning/Healthy) with soil score and year yield gap; click to filter |

### When a Field Is Selected

Clicking a field opens a detail panel in the left column and a soil data panel below the map:

| Panel | What It Shows |
|-------|---------------|
| **Crop Rotation History (CDL)** | Year-by-year dominant crop, corn acres, % corn, estimated yield, county yield, yield gap, revenue gap |
| **Climate Context** | Growing-season precipitation, max temp, season GDD, and heat stress days for the selected corn year, with a normal/alert status per metric |
| **Why This Gap? / What's Working?** | Narrative linking measured soil properties to the field's yield gap |
| **Soil Data** | Drainage class, OM%, pH, AWS, clay, sand, CEC, erosion risk, NDVI performance, and per-property recommendations |

### Dropdown Section (Collapsed by Default)

| Section | What It Shows |
|---------|---------------|
| **Data Gaps & Methodology Notes** | Yield analysis scope, data sources, and how the dashboard creates value for the farmer (decision-support explanation) |

## The Analytical Story

**"Field Financial Performance vs. County Benchmark Reveals Persistent Soil-Driven Gaps"**

Across analyzed years on this 9,600-acre Illinois farm, the total potential revenue recovery — the amount left on the table by underperforming fields — is significant. Fields with very poorly drained Houghton soils (e.g., osm-1062497612, composite score 54) consistently show both low NDVI and high revenue gaps, while well-drained Danabrook fields often match or exceed county yields. The temporal consistency across multiple weather years points to persistent soil constraints rather than transient weather events.

### How We Isolate Soil Effects

1. **County-calibrated yield estimates**: NDVI is converted to yield using DeKalb County NASS survey yields as anchors. If a field's NDVI is 10% below the farm median for corn in 2022, its estimated yield is 10% below the county average.
2. **Financial translation**: Estimated yield × USDA Illinois marketing-year price × acres = revenue. County yield × same price × acres = benchmark revenue. The gap is the difference.
3. **Composite scoring**: The Composite Field Performance Score combines NDVI performance (40%), soil health (30%), and drainage score (30%) to rank fields holistically.
4. **Temporal replication**: The same soil-NDVI-revenue relationship appears across multiple weather years. A single-year pattern could be weather; a multi-year pattern is structural.

### What the Alerts Mean

- **Critical (Red)**: Field has underperformed for 3+ consecutive years. Soil constraints (very poor drainage, low water storage, high clay) are the likely primary driver. Recommendation: consult an agronomist to discuss drainage and water management options.
- **Warning (Yellow)**: Field is performing below average. Soil is manageable but not optimal. Recommendation: discuss cover crops, compaction testing, or targeted amendments with your agronomist.
- **Healthy (Green)**: Field is meeting or exceeding expectations. Current practices are working.

## Prerequisites

```bash
pip install pandas numpy geopandas
```

Requires `DATA_PIPELINE_DATA_ROOT` pointing to a completed runtime data tree with:
- Field boundaries (`.../fields/<id>/boundary/field_boundary.geojson`)
- SSURGO soil summaries (`.../fields/<id>/soil/ssurgo_summary.csv` and `.../soil/ssurgo_full.csv`)
- NDVI yearly summaries (`.../fields/<id>/derived/summaries/ndvi_yearly_summary.json`)
- Daily weather (`.../fields/<id>/weather/daily_weather.csv`)
- Farm-level derived tables (`.../farms/<farm>/derived/tables/`)

### USDA Data

The dashboard uses the USDA NASS Quick Stats API for county yields and state marketing-year prices. Set your API key as an environment variable:

```bash
export USDA_QUICKSTATS_KEY=your-api-key-here
```

A fetch script is provided to download benchmarks:

```bash
python scripts/fetch_usda_benchmarks.py
```

This saves `usda_dekalb_county_benchmarks.json` to the farm's derived tables directory. The key is **never hardcoded** in source files per project policy.

## How to Run

```bash
export DATA_PIPELINE_DATA_ROOT=/path/to/my-farm-advisor-runtime
export USDA_QUICKSTATS_KEY=your-api-key-here

# (Optional) Fetch/update USDA benchmarks
python scripts/fetch_usda_benchmarks.py

# Generate dashboard
python scripts/generate_soil_health_dashboard.py \
  --grower-slug il-dekalb-grower \
  --farm-slug dekalb-demo-farm
```

### Optional Arguments

| Argument | Default | Description |
|----------|---------|-------------|
| `--output-dir` | auto | Override output directory |
| `--year` | all | Focus on a single year instead of 2021–2025 |
| `--crop-filter` | all | Filter to a specific crop (Corn, Soybeans, Winter Wheat) |

## Output Location

The dashboard is written to:

```
${DATA_PIPELINE_DATA_ROOT}/data-pipeline/growers/<grower>/farms/<farm>/derived/dashboards/
├── soil_health_dashboard.html      (main interactive dashboard)
├── soil_health_data.json           (embedded data snapshot)
└── README.md                       (grower-facing guide)
```

Open `soil_health_dashboard.html` in Chrome, Firefox, Safari, or Edge. No internet connection is required after the first load (Observable Plot is bundled or cached via CDN).

## Dataset Description

### Integrated Agricultural Dataset

| Layer | Source | Files Used | Metrics |
|-------|--------|------------|---------|
| **Field Boundaries** | OpenStreetMap | `field_boundary.geojson` | Area (acres), centroid lat/lon |
| **Soil** | SSURGO (NRCS) | `ssurgo_summary.csv`, `ssurgo_full.csv` | OM%, pH, AWS, clay%, sand%, CEC, drainage class, dominant soil series |
| **NDVI** | Sentinel-2 + Landsat | `ndvi_yearly_summary.json`, `derived/features/` | Peak NDVI, mean NDVI, scene counts, crop-specific composites |
| **Weather** | NASA POWER | `daily_weather.csv` | Precipitation, temperature, GDD, heat stress days |
| **Crops** | CDL (NASS) | `dekalb_demo_cdl_2021_2025_full_composition.csv` | Dominant crop per field-year, crop diversity |
| **Benchmark Yields** | USDA NASS Quick Stats | `usda_dekalb_county_benchmarks.json` | County yield (bu/acre) for corn and soybeans |
| **Benchmark Prices** | USDA NASS Quick Stats | `usda_dekalb_county_benchmarks.json` | Illinois state marketing-year price ($/bu) |

### Data Cleaning

- All fields verified as active farmland via CDL (>50% crop coverage)
- Weather completeness >90% for all fields; gaps <3 days are interpolated
- NDVI scenes filtered to cloud cover <20% where QA bands are available
- Soil summaries aggregated from horizon-level SSURGO data by area-weighted averaging
- Wheat excluded from financial analysis (no yield/price benchmarks); corn (2021–2023) and soybeans (2022, 2024) included
- NDVI-to-yield confidence: ±15–20 bu/acre for corn; ±4–6 bu/acre for soybeans

## AI Usage Documentation

This project used AI assistance in the following ways:

1. **Code architecture and scaffolding**: AI helped design the dashboard structure, skill layout, and generation script workflow.
2. **Data integration logic**: AI suggested how to merge SSURGO, NDVI, weather, CDL, and USDA tables, and how to handle missing data.
3. **Financial modeling**: AI proposed the county-calibrated NDVI-to-yield regression and revenue-gap calculation.
4. **Visualization design**: AI proposed the Observable Plot layout, color schemes, dropdown section organization, and interactivity patterns.
5. **Statistical design**: AI consulted experimental-design and statistical-analysis skills to validate the approach (controlling for crop/weather, avoiding pseudoreplication).
6. **Agronomic messaging**: AI drafted alert messages and recommendations, which were then reviewed and adjusted for accuracy.

**Important**: All outputs were verified against the actual data. The soil series names, NDVI values, weather statistics, acreages, and USDA benchmarks were all cross-checked. The causal interpretation was deliberately framed as observational ("associated with" / "likely driver") rather than experimental proof.

## Repository Organization

```
my-farm-soil-health-dashboard/
├── SKILL.md                          # Skill routing entrypoint
├── README.md                         # This file
├── AGENTS.md                         # Local agent instructions
├── INDEX.md                          # Navigation index
├── PROVENANCE.md                     # Data sources and dependencies
├── SUPPLEMENTARY_DASHBOARD_INFO.md   # Additional dashboard documentation
├── scripts/
│   ├── generate_soil_health_dashboard.py   # Main generation script
│   └── fetch_usda_benchmarks.py            # USDA data fetcher
├── templates/
│   └── dashboard_template.html       # Observable Plot HTML template
└── examples/
    └── (generated dashboards go here)
```

## Interpretation Guide for Reviewers

### Patterns Observed

- **Financial variability is substantial**: Estimated revenue gaps range from -$100k (outperforming) to +$140k (underperforming) across fields. Total potential recovery across all underperforming fields is approximately $240k.
- **Soil variability drives the gap**: Organic matter ranges from 2.9% to 10.1%; available water storage from 3.1" to 7.3". Two distinct drainage groups exist (well-drained Danabrook vs. very poorly drained Houghton).
- **Temporal consistency**: The soil-NDVI-revenue relationship persists across multiple weather years. This is the strongest evidence that soil — not weather — is the persistent driver.
- **Crop control matters**: When corn-dominant years are analyzed separately, the Houghton-Danabrook gap remains. Wheat is excluded from financial analysis.

### Fields at Risk

- **osm-1062497612** (Houghton, 226 acres): Very poorly drained, lowest AWS (3.1"), composite score 54, consistently below-average NDVI and high revenue gap.
- **osm-1062497609** (Danabrook/Houghton mix, ~1,000 acres): Composite score 85 but significant revenue gap ($140k) — suggests management or micro-site issues beyond soil class alone.

### Fields Outperforming

- **osm-984977162** (Danabrook, ~2,000 acres): Composite score 88, revenue gap -$101k (outperforming county average by a wide margin).
- **osm-1157777856** (Danabrook, ~1,500 acres): Composite score 92, revenue gap -$57k.

### Recommended Actions

1. **Consult an agronomist** for the two Houghton fields to discuss:
   - Tile drainage feasibility and cost/benefit
   - Controlled traffic farming to reduce compaction
   - Cover crops to improve soil structure
2. **Investigate osm-1062497609**: Despite moderate soil scores, this field shows a large revenue gap. Consider a targeted soil test, compaction probe, or drainage assessment.
3. **Monitor the outperforming Danabrook fields** for continued performance; they are the baseline for the farm.
4. **Re-run this dashboard annually** to track whether management interventions improve both NDVI and revenue on problem fields.

## License

MIT — Part of the My Farm Advisor skill catalog.
