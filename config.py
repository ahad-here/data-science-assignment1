"""
Configuration for NYC Congestion Pricing Audit
"""

import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"
AGGREGATED_DATA_DIR = DATA_DIR / "aggregated"
AUDIT_LOG_DIR = DATA_DIR / "audit_logs"
OUTPUT_DIR = BASE_DIR / "outputs"
PLOTS_DIR = OUTPUT_DIR / "plots"
REPORT_DIR = OUTPUT_DIR / "report"

# Create directories
for dir_path in [RAW_DATA_DIR, PROCESSED_DATA_DIR, AGGREGATED_DATA_DIR, 
                 AUDIT_LOG_DIR, OUTPUT_DIR, PLOTS_DIR, REPORT_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)

# Data URLs
TLC_BASE_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data/"
YELLOW_PATTERN = "yellow_tripdata_{year}-{month:02d}.parquet"
GREEN_PATTERN = "green_tripdata_{year}-{month:02d}.parquet"
TAXI_ZONES_URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zones.zip"

# Weather API
OPEN_METEO_URL = "https://archive-api.open-meteo.com/v1/archive"
CENTRAL_PARK_COORDS = {"latitude": 40.7789, "longitude": -73.9692}

# Analysis Years
ANALYSIS_YEAR = 2025
COMPARISON_YEAR = 2024
IMPUTATION_WEIGHTS = {"2023": 0.3, "2024": 0.7}

# Ghost Trip Detection Thresholds
MAX_SPEED_MPH = 65  # > 65 MPH = impossible physics
MIN_TRIP_TIME_MIN = 1  # < 1 minute
MAX_FARE_SHORT_TRIP = 20  # > $20 for < 1 minute = teleporter
ZERO_DISTANCE_THRESHOLD = 0.01  # miles
MIN_FARE_ZERO_DISTANCE = 0.01  # > $0 for 0 distance = stationary ride

# Congestion Zone (Manhattan south of 60th St)
CONGESTION_ZONE_IDS = [
    4, 12, 13, 24, 41, 42, 43, 45, 48, 50, 68, 74, 75, 79, 87, 88, 90, 100,
    107, 113, 114, 116, 125, 137, 140, 141, 142, 143, 144, 148, 151, 152,
    158, 161, 162, 163, 164, 166, 170, 186, 194, 202, 209, 211, 224, 229,
    230, 231, 232, 233, 234, 236, 237, 238, 239, 243, 244, 246, 249, 261,
    262, 263
]

# Border Zones (just north of 60th St)
BORDER_ZONE_IDS = [116, 152, 166, 194, 202, 243, 244]

# Unified Schema
UNIFIED_SCHEMA = [
    "pickup_time",
    "dropoff_time",
    "pickup_loc",
    "dropoff_loc",
    "trip_distance",
    "fare",
    "total_amount",
    "congestion_surcharge",
    "tip_amount",  # For fairness analysis
    "VendorID"     # For fraud detection
]

# Column mappings for schema unification
COLUMN_MAPPINGS = {
    "yellow": {
        "pickup_time": "tpep_pickup_datetime",
        "dropoff_time": "tpep_dropoff_datetime",
        "pickup_loc": "PULocationID",
        "dropoff_loc": "DOLocationID",
        "trip_distance": "trip_distance",
        "fare": "fare_amount",
        "total_amount": "total_amount",
        "congestion_surcharge": "congestion_surcharge",
        "tip_amount": "tip_amount",
        "VendorID": "VendorID"
    },
    "green": {
        "pickup_time": "lpep_pickup_datetime",
        "dropoff_time": "lpep_dropoff_datetime",
        "pickup_loc": "PULocationID",
        "dropoff_loc": "DOLocationID",
        "trip_distance": "trip_distance",
        "fare": "fare_amount",
        "total_amount": "total_amount",
        "congestion_surcharge": "congestion_surcharge",
        "tip_amount": "tip_amount",
        "VendorID": "VendorID"
    }
}

# Logging
LOG_LEVEL = "INFO"
LOG_FILE = BASE_DIR / "audit_pipeline.log"

# Streamlit
STREAMLIT_PORT = 8501
STREAMLIT_HOST = "0.0.0.0"