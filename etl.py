"""
ETL pipeline for NYC taxi data using Dask
"""

import dask.dataframe as dd
from dask.diagnostics import ProgressBar
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import logging
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq
from typing import Optional, Tuple, Dict, List
import sys
import gc
import shutil
import os

from config import *

# Setup logging WITHOUT Unicode symbols
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(str(LOG_FILE), encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class TLCETL:
    """ETL pipeline for TLC data using Dask"""
    
    def __init__(self):
        self.audit_logs = []
    
    def load_raw_data(self, taxi_type: str, year: int, month: int) -> Optional[dd.DataFrame]:
        """Load raw parquet file using Dask"""
        filename = f"{taxi_type}_tripdata_{year}-{month:02d}.parquet"
        filepath = RAW_DATA_DIR / taxi_type / filename
        
        if not filepath.exists():
            logger.warning(f"File not found: {filepath}")
            return None
        
        try:
            df = dd.read_parquet(filepath, engine='pyarrow')
            logger.info(f"Loaded {filename} with {len(df.columns)} columns")
            return df
        except Exception as e:
            logger.error(f"Error loading {filename}: {e}")
            return None
    
    def unify_schema(self, df: dd.DataFrame, taxi_type: str) -> dd.DataFrame:
        """Unify schema according to UNIFIED_SCHEMA"""
        if df is None:
            return None
        
        mapping = COLUMN_MAPPINGS[taxi_type]
        
        rename_dict = {}
        for unified_col, raw_col in mapping.items():
            if raw_col in df.columns:
                rename_dict[raw_col] = unified_col
        
        df = df.rename(columns=rename_dict)
        
        for col in UNIFIED_SCHEMA:
            if col not in df.columns:
                if 'time' in col:
                    df[col] = pd.NaT
                elif col in ['pickup_loc', 'dropoff_loc', 'VendorID']:
                    df[col] = 0
                else:
                    df[col] = 0.0
        
        df['pickup_time'] = dd.to_datetime(df['pickup_time'])
        df['dropoff_time'] = dd.to_datetime(df['dropoff_time'])
        df['pickup_loc'] = df['pickup_loc'].fillna(0).astype('int32')
        df['dropoff_loc'] = df['dropoff_loc'].fillna(0).astype('int32')
        df['VendorID'] = df['VendorID'].fillna(0).astype('int32')
        
        return df[UNIFIED_SCHEMA]
    
    def calculate_trip_metrics(self, df: dd.DataFrame) -> dd.DataFrame:
        """Calculate trip metrics (speed, duration)"""
        # Trip duration in minutes
        df['trip_duration_min'] = (
            (df['dropoff_time'] - df['pickup_time']).dt.total_seconds() / 60
        )
        
        # Handle invalid durations
        df['trip_duration_min'] = df['trip_duration_min'].clip(lower=0)
        
        # Speed in MPH (miles per hour)
        # Avoid division by zero
        df['speed_mph'] = df['trip_distance'] / (df['trip_duration_min'] / 60 + 1e-6)
        
        # Clean speed values
        df['speed_mph'] = df['speed_mph'].where(
            (df['trip_duration_min'] > 0.1) & (df['trip_distance'] > 0.01),
            0
        )
        df['speed_mph'] = df['speed_mph'].clip(0, 100)  # Cap at 100 MPH
        
        return df
    
    def detect_ghost_trips(self, df: dd.DataFrame) -> Tuple[dd.DataFrame, dd.DataFrame]:
        """
        Detect suspicious/ghost trips
        
        Returns:
            Tuple of (clean_df, ghost_df)
        """
        # Create boolean masks for different ghost trip types
        impossible_physics = df['speed_mph'] > MAX_SPEED_MPH
        
        teleporter = (
            (df['trip_duration_min'] < MIN_TRIP_TIME_MIN) & 
            (df['fare'] > MAX_FARE_SHORT_TRIP)
        )
        
        stationary_ride = (
            (df['trip_distance'] < ZERO_DISTANCE_THRESHOLD) & 
            (df['fare'] > MIN_FARE_ZERO_DISTANCE)
        )
        
        # Combine all conditions
        is_ghost = impossible_physics | teleporter | stationary_ride
        
        # Add ghost type for auditing
        df['ghost_type'] = 'clean'
        df['ghost_type'] = df['ghost_type'].where(~impossible_physics, 'impossible_physics')
        df['ghost_type'] = df['ghost_type'].where(~teleporter, 'teleporter')
        df['ghost_type'] = df['ghost_type'].where(~stationary_ride, 'stationary_ride')
        
        # Split data
        clean_df = df[~is_ghost].drop(columns=['ghost_type'])
        ghost_df = df[is_ghost]
        
        # Log audit info
        ghost_count = ghost_df.shape[0].compute() if len(ghost_df) > 0 else 0
        if ghost_count > 0:
            logger.info(f"Detected {ghost_count} ghost trips")
        
        return clean_df, ghost_df
    
    def save_as_single_file(self, df, output_path):
        """Save DataFrame as a single parquet file (not directory)"""
        try:
            # Create temp file
            temp_path = output_path.with_suffix('.tmp.parquet')
            
            # Save as single file using pandas
            df_computed = df.compute() if hasattr(df, 'compute') else df
            df_computed.to_parquet(
                temp_path,
                engine='pyarrow',
                compression='snappy',
                index=False
            )
            
            # Replace original file with temp file
            if output_path.exists():
                # If it's a directory, remove it
                if output_path.is_dir():
                    shutil.rmtree(output_path, ignore_errors=True)
                else:
                    # If it's a file, remove it
                    try:
                        output_path.unlink()
                    except:
                        pass
            
            # Move temp to final location
            temp_path.rename(output_path)
            
            return True
        except Exception as e:
            logger.error(f"Error saving file {output_path}: {e}")
            # Clean up temp file
            if 'temp_path' in locals() and temp_path.exists():
                temp_path.unlink()
            return False
    
    def process_month(self, taxi_type: str, year: int, month: int) -> bool:
        """Process a single month of data"""
        output_file = PROCESSED_DATA_DIR / f"{taxi_type}_{year}_{month:02d}.parquet"
        
        # Check if already processed (handle both file and directory)
        if output_file.exists():
            if output_file.is_file() and output_file.stat().st_size > 1024:
                logger.debug(f"Skipping {taxi_type} {year}-{month:02d} - already processed")
                return True
            elif output_file.is_dir():
                # Check for _metadata file
                metadata_file = output_file / "_metadata"
                if metadata_file.exists():
                    logger.debug(f"Skipping {taxi_type} {year}-{month:02d} - directory exists")
                    return True
        
        logger.info(f"Processing {taxi_type} {year}-{month:02d}...")
        
        df = self.load_raw_data(taxi_type, year, month)
        if df is None:
            logger.warning(f"No data for {taxi_type} {year}-{month:02d}")
            return False
        
        df = self.unify_schema(df, taxi_type)
        df = self.calculate_trip_metrics(df)
        clean_df, ghost_df = self.detect_ghost_trips(df)
        
        # Save processed data as SINGLE file
        success = self.save_as_single_file(clean_df, output_file)
        
        if not success:
            return False
        
        # Save audit log
        if len(ghost_df) > 0:
            logger.debug(f"Saving audit log: {len(ghost_df)} ghost trips")
            audit_file = AUDIT_LOG_DIR / f"{taxi_type}_{year}_{month:02d}_audit.parquet"
            self.save_as_single_file(ghost_df, audit_file)
        
        logger.info(f"SUCCESS - Processed {taxi_type} {year}-{month:02d}")
        return True
    
    def impute_december(self, taxi_type: str) -> Optional[dd.DataFrame]:
        """
        Impute missing December 2025 data using weighted average
        of December 2023 (30%) and December 2024 (70%)
        """
        logger.info(f"Imputing December 2025 for {taxi_type}")
        
        # Load December 2023 and 2024 data
        dec_2023 = self.load_raw_data(taxi_type, 2023, 12)
        dec_2024 = self.load_raw_data(taxi_type, 2024, 12)
        
        if dec_2023 is None or dec_2024 is None:
            logger.error("Missing data for imputation")
            return None
        
        # Process both months
        dec_2023 = self.unify_schema(dec_2023, taxi_type)
        dec_2024 = self.unify_schema(dec_2024, taxi_type)
        dec_2023 = self.calculate_trip_metrics(dec_2023)
        dec_2024 = self.calculate_trip_metrics(dec_2024)
        
        # Compute monthly aggregates for weighting
        agg_2023 = dec_2023[['trip_distance', 'fare', 'total_amount', 'congestion_surcharge']].mean().compute()
        agg_2024 = dec_2024[['trip_distance', 'fare', 'total_amount', 'congestion_surcharge']].mean().compute()
        
        # Weighted average
        weighted_agg = {}
        for col in agg_2023.index:
            weighted_agg[col] = (
                IMPUTATION_WEIGHTS["2023"] * agg_2023[col] + 
                IMPUTATION_WEIGHTS["2024"] * agg_2024[col]
            )
        
        # Use 2024 data as base and adjust
        imputed_df = dec_2024.copy()
        
        for col, target_mean in weighted_agg.items():
            if col in imputed_df.columns and agg_2024[col] != 0:
                scaling_factor = target_mean / agg_2024[col]
                imputed_df[col] = imputed_df[col] * scaling_factor
        
        # Shift dates to 2025
        imputed_df['pickup_time'] = imputed_df['pickup_time'] + pd.DateOffset(years=1)
        imputed_df['dropoff_time'] = imputed_df['dropoff_time'] + pd.DateOffset(years=1)
        
        # Recalculate metrics
        imputed_df = self.calculate_trip_metrics(imputed_df)
        
        logger.info(f"Imputed December 2025 for {taxi_type}")
        return imputed_df
    
    def process_year(self, taxi_type: str, year: int, missing_dec: bool = False) -> bool:
        """Process all months for a given year"""
        success = True
        
        for month in range(1, 13):
            if year == 2025 and month == 12 and missing_dec:
                # Impute December 2025 if missing
                imputed_df = self.impute_december(taxi_type)
                if imputed_df is not None:
                    output_file = PROCESSED_DATA_DIR / f"{taxi_type}_{year}_12.parquet"
                    
                    try:
                        # Clean imputed data (no ghost detection needed for imputed)
                        imputed_df_clean, _ = self.detect_ghost_trips(imputed_df)
                        
                        # Save as single file
                        self.save_as_single_file(imputed_df_clean, output_file)
                        logger.info(f"SUCCESS - Imputed December {year} for {taxi_type}")
                    except Exception as e:
                        logger.error(f"Failed to save imputed data: {e}")
                        success = False
                else:
                    logger.error(f"Failed to impute December {year} for {taxi_type}")
                    success = False
            else:
                success &= self.process_month(taxi_type, year, month)
        
        return success
    
    def combine_audit_logs(self):
        """Combine all audit logs into a single file"""
        audit_files = list(AUDIT_LOG_DIR.glob("*_audit.parquet"))
        
        if not audit_files:
            logger.info("No audit logs to combine")
            return
        
        logger.info(f"Combining {len(audit_files)} audit logs...")
        
        try:
            dfs = []
            for file in audit_files:
                try:
                    df = pd.read_parquet(file)
                    dfs.append(df)
                except Exception as e:
                    logger.warning(f"Could not read {file}: {e}")
            
            if dfs:
                combined = pd.concat(dfs, ignore_index=True)
                combined_file = AUDIT_LOG_DIR / "combined_audit.parquet"
                
                # Remove existing file if it exists
                if combined_file.exists():
                    combined_file.unlink()
                
                combined.to_parquet(
                    combined_file,
                    engine='pyarrow',
                    compression='snappy',
                    index=False
                )
                logger.info(f"Combined audit logs: {len(combined)} rows")
        
        except Exception as e:
            logger.error(f"Error combining audit logs: {e}")
    
    def process_all(self, missing_dec: Dict[str, bool]):
        """Process data for all taxi types and years"""
        logger.info("=" * 60)
        logger.info("STARTING ETL PROCESSING")
        logger.info("=" * 60)
        
        overall_success = True
        
        for taxi_type in ['yellow', 'green']:
            logger.info(f"\nProcessing {taxi_type.upper()} taxi data...")
            
            for year in [2024, 2025]:
                logger.info(f"\nYear {year}:")
                
                missing = missing_dec.get(taxi_type, False) if year == 2025 else False
                success = self.process_year(taxi_type, year, missing)
                
                if not success:
                    logger.warning(f"Some issues processing {taxi_type} {year}")
                    overall_success = False
        
        # Combine audit logs
        self.combine_audit_logs()
        
        logger.info("\n" + "=" * 60)
        logger.info("ETL PROCESSING COMPLETE")
        logger.info("=" * 60)
        
        return overall_success


if __name__ == "__main__":
    # For standalone testing
    from scraper import scrape_all_data
    _, missing_dec = scrape_all_data()
    
    etl = TLCETL()
    etl.process_all(missing_dec)