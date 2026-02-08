# NYC Congestion Pricing Audit - Technical Report
**Generated:** February 08, 2026

## Methodology
### Data Sources
- **Taxi Data:** NYC TLC Trip Record Data (Yellow and Green Taxis)
- **Weather Data:** OpenMeteo Historical Weather API
- **Geospatial Data:** NYC Taxi Zones Shapefile

### Analysis Framework
1. **ETL Pipeline:** Automated data ingestion, schema unification, and ghost trip detection
2. **Aggregation:** All analyses performed using Dask for big data processing
3. **Visualization:** Matplotlib, Seaborn, Folium for spatial and temporal analysis
4. **Statistical Analysis:** Correlation, regression, elasticity calculations

## Detailed Results
### Key Performance Indicators
| Metric | Value |
|--------|-------|
| Total Surcharge Revenue | $81,124,509 |
| Volume Decline Pct | -1533.5% |
| Compliance Rate | 87.8% |
| Speed Change Pct | -57.0% |

### Data Quality Assessment
- **Ghost Trips Detected:** 20,109,110
- **Top Suspicious Vendors:**
  - Vendor 2: 14,239,270 trips
  - Vendor 1: 4,736,000 trips
  - Vendor 7: 1,109,960 trips
  - Vendor 6: 23,880 trips

## Technical Appendix
### Processing Pipeline
```python
# Main pipeline steps:
1. scraper.py - Automated data download
2. etl.py - Schema unification and cleaning
3. analysis.py - Statistical analysis with Dask
4. weather_api.py - Weather data integration
5. visualization.py - Chart and map generation
6. audit_report.py - Report generation
```

### Data Schema
Unified schema includes:
- Temporal: pickup_time, dropoff_time
- Spatial: pickup_loc, dropoff_loc
- Financial: fare, total_amount, congestion_surcharge, tip_amount
- Metrics: trip_distance, speed_mph, trip_duration_min
- Metadata: VendorID, taxi_type, year
