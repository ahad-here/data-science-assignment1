"""
Analysis module for NYC congestion pricing audit using Dask
"""

import dask.dataframe as dd
import pandas as pd
import numpy as np
from datetime import datetime
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Any
import sys
import pickle

from config import *

# Setup logging
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


class CongestionAnalysis:
    """Main analysis class for congestion pricing audit using Dask"""
    
    def __init__(self):
        self.congestion_zone_ids = set(CONGESTION_ZONE_IDS)
        self.border_zone_ids = set(BORDER_ZONE_IDS)

    def load_processed_data(self, taxi_type: str, year: int, months: List[int] = None) -> dd.DataFrame:
     """Load processed data for specific months"""
     if months is None:
        months = list(range(1, 13))
    
     files = []
     for month in months:
        file_path = PROCESSED_DATA_DIR / f"{taxi_type}_{year}_{month:02d}.parquet"
        
        if file_path.exists():
            if file_path.is_file():
                files.append(str(file_path))
            elif file_path.is_dir():
                # If it's a directory (Dask format), look for parquet files inside
                parquet_files = list(file_path.glob("*.parquet"))
                if parquet_files:
                    # Use the first partition file
                    files.append(str(parquet_files[0]))
                else:
                    # Try _metadata file
                    metadata_file = file_path / "_metadata"
                    if metadata_file.exists():
                        files.append(str(file_path))
    
     if not files:
        logger.warning(f"No processed files for {taxi_type} {year}")
        return None
    
     # Read with Dask
     try:
        if len(files) == 1:
            # Try reading as single file first
            try:
                df = dd.read_parquet(files[0], engine='pyarrow')
            except:
                # If that fails, try reading as directory
                df = dd.read_parquet(str(PROCESSED_DATA_DIR / f"{taxi_type}_{year}*.parquet"), 
                                     engine='pyarrow')
        else:
            df = dd.read_parquet(files, engine='pyarrow')
        
        logger.debug(f"Loaded {len(files)} files for {taxi_type} {year}")
        return df
     except Exception as e:
        logger.error(f"Error loading {taxi_type} {year}: {e}")
        return None
    
    
    
    def load_combined_data(self, years: List[int] = None, taxi_types: List[str] = None) -> dd.DataFrame:
        """Load combined data for multiple years and taxi types"""
        if years is None:
            years = [COMPARISON_YEAR, ANALYSIS_YEAR]
        if taxi_types is None:
            taxi_types = ['yellow', 'green']
        
        dfs = []
        for taxi_type in taxi_types:
            for year in years:
                df = self.load_processed_data(taxi_type, year)
                if df is not None:
                    df['taxi_type'] = taxi_type
                    df['year'] = year
                    dfs.append(df)
        
        if not dfs:
            return None
        
        return dd.concat(dfs) if len(dfs) > 1 else dfs[0]
    
    def analyze_traffic_flow(self, year: int = ANALYSIS_YEAR) -> Dict:
        """
        Analyze traffic flow and revenue for a specific year
        
        Question 1: Did it work? (Traffic flow and revenue analysis)
        """
        logger.info(f"Analyzing traffic flow for {year}")
        
        results = {}
        
        for taxi_type in ['yellow', 'green']:
            df = self.load_processed_data(taxi_type, year)
            if df is None:
                logger.warning(f"No data for {taxi_type} {year}")
                continue
            
            # Filter for trips in congestion zone
            zone_trips = df[
                (df['pickup_loc'].isin(self.congestion_zone_ids)) |
                (df['dropoff_loc'].isin(self.congestion_zone_ids))
            ]
            
            # Monthly aggregation using Dask (Aggregation First Rule)
            monthly_stats = zone_trips.groupby(
                zone_trips['pickup_time'].dt.month
            ).agg({
                'total_amount': 'sum',
                'congestion_surcharge': 'sum',
                'trip_distance': 'mean',
                'speed_mph': 'mean',
                'pickup_time': 'count'
            }).compute()
            
            monthly_stats.columns = [
                'total_revenue', 'surcharge_revenue', 
                'avg_distance', 'avg_speed', 'trip_count'
            ]
            
            # Calculate totals
            total_trips = monthly_stats['trip_count'].sum()
            total_revenue = monthly_stats['total_revenue'].sum()
            total_surcharge = monthly_stats['surcharge_revenue'].sum()
            avg_speed = monthly_stats['avg_speed'].mean()
            
            results[taxi_type] = {
                'monthly_stats': monthly_stats,
                'total_trips': total_trips,
                'total_revenue': total_revenue,
                'total_surcharge': total_surcharge,
                'avg_speed': avg_speed,
                'avg_distance': monthly_stats['avg_distance'].mean()
            }
            
            logger.info(f"{taxi_type.capitalize()} {year}: "
                       f"{total_trips:,} trips, "
                       f"${total_surcharge:,.0f} surcharge, "
                       f"{avg_speed:.1f} MPH avg speed")
        
        return results
    
    def compare_trip_volumes(self) -> Dict:
        """
        Compare Q1 2024 vs Q1 2025 trip volumes entering the zone
        
        Yellow vs Green Decline analysis
        """
        logger.info("Comparing trip volumes (Q1 2024 vs 2025)")
        
        volumes = {}
        
        for year in [COMPARISON_YEAR, ANALYSIS_YEAR]:
            year_vol = 0
            
            for taxi_type in ['yellow', 'green']:
                df = self.load_processed_data(taxi_type, year, months=[1, 2, 3])
                if df is None:
                    continue
                
                # Trips ending in congestion zone
                zone_trips = df[df['dropoff_loc'].isin(self.congestion_zone_ids)]
                year_vol += zone_trips.shape[0].compute()
            
            volumes[year] = year_vol
        
        # Calculate percentage decline
        decline_pct = 0
        if volumes.get(COMPARISON_YEAR, 0) > 0:
            decline_pct = (
                (volumes[COMPARISON_YEAR] - volumes.get(ANALYSIS_YEAR, 0)) / 
                volumes[COMPARISON_YEAR] * 100
            )
        
        result = {
            'volumes': volumes,
            'decline_pct': decline_pct,
            'comparison': f"Q1 {COMPARISON_YEAR}: {volumes.get(COMPARISON_YEAR, 0):,} trips -> "
                         f"Q1 {ANALYSIS_YEAR}: {volumes.get(ANALYSIS_YEAR, 0):,} trips "
                         f"({decline_pct:+.1f}%)"
        }
        
        logger.info(result['comparison'])
        return result
    
    def analyze_border_effect(self) -> Dict:
        """
        Analyze border drop-off changes
        
        Hypothesis: Are passengers ending trips just outside the zone to avoid the toll?
        """
        logger.info("Analyzing border effect")
        
        border_data = {}
        
        for year in [COMPARISON_YEAR, ANALYSIS_YEAR]:
            df = self.load_combined_data(years=[year])
            if df is None:
                continue
            
            # Filter for drop-offs in border zones
            border_dropoffs = df[
                df['dropoff_loc'].isin(self.border_zone_ids)
            ]
            
            # Group by location and count
            if len(border_dropoffs) > 0:
                counts = border_dropoffs.groupby('dropoff_loc').size().compute()
                border_data[year] = counts
            
        if not border_data:
            return {}
        
        # Calculate percentage change
        combined = pd.concat(
            [border_data.get(COMPARISON_YEAR, pd.Series()), 
             border_data.get(ANALYSIS_YEAR, pd.Series())],
            axis=1, keys=['2024', '2025']
        ).fillna(0)
        
        combined['percent_change'] = (
            (combined['2025'] - combined['2024']) / 
            combined['2024'].replace(0, np.nan) * 100
        ).fillna(0)
        
        # Clean infinite values
        combined['percent_change'] = combined['percent_change'].replace(
            [np.inf, -np.inf], 0
        )
        
        result = {
            'raw_counts': combined[['2024', '2025']].to_dict(),
            'percent_changes': combined['percent_change'].to_dict(),
            'summary': f"Border zones: {len(combined)} locations analyzed"
        }
        
        logger.info(f"Border effect: {len(combined)} zones analyzed")
        return result
    
    def analyze_congestion_velocity(self) -> Dict:
        """
        Analyze speed heatmaps for Q1 2024 vs 2025
        
        Hypothesis: Did the toll actually speed up traffic?
        """
        logger.info("Analyzing congestion velocity")
        
        velocity_data = {}
        
        for year in [COMPARISON_YEAR, ANALYSIS_YEAR]:
            df = self.load_combined_data(years=[year], taxi_types=['yellow', 'green'])
            if df is None:
                continue
            
            # Filter Q1 months and trips inside zone
            df = df[
                (df['pickup_time'].dt.month <= 3) &
                (df['pickup_loc'].isin(self.congestion_zone_ids)) &
                (df['dropoff_loc'].isin(self.congestion_zone_ids))
            ]
            
            if len(df) == 0:
                continue
            
            # Extract hour and day of week
            df = df.assign(
                hour=df['pickup_time'].dt.hour,
                day=df['pickup_time'].dt.dayofweek  # 0=Monday, 6=Sunday
            )
            
            # Aggregate by hour and day
            heatmap_data = df.groupby(['hour', 'day']).agg({
                'speed_mph': 'mean'
            }).compute()
            
            velocity_data[year] = heatmap_data
            
            # Calculate overall average
            avg_speed = heatmap_data['speed_mph'].mean()
            logger.info(f"Q1 {year} average speed in zone: {avg_speed:.1f} MPH")
        
        return velocity_data
    
    def analyze_tip_crowding_out(self) -> pd.DataFrame:
        """
        Analyze tip percentage vs surcharge
        
        Question 2: Is it fair? (Impact on driver tips)
        Hypothesis: Higher tolls reduce the disposable income passengers leave for drivers
        """
        logger.info("Analyzing tip crowding out effect")
        
        df = self.load_processed_data('yellow', ANALYSIS_YEAR)
        if df is None:
            df = self.load_processed_data('green', ANALYSIS_YEAR)
        
        if df is None:
            return pd.DataFrame()
        
        # Calculate tip percentage
        # Handle zero fare cases
        df['tip_pct'] = (
            df['tip_amount'] / 
            df['fare'].where(df['fare'] > 0.1, 0.1) * 100
        )
        df['tip_pct'] = df['tip_pct'].clip(0, 100)  # Reasonable bounds
        
        # Monthly aggregation
        monthly = df.groupby(
            df['pickup_time'].dt.month
        ).agg({
            'congestion_surcharge': 'mean',
            'tip_pct': 'mean',
            'total_amount': 'mean',
            'pickup_time': 'count'
        }).compute()
        
        monthly.columns = [
            'avg_surcharge', 'avg_tip_pct', 
            'avg_total_amount', 'trip_count'
        ]
        
        # Calculate correlation
        correlation = monthly['avg_surcharge'].corr(monthly['avg_tip_pct'])
        logger.info(f"Tip vs Surcharge correlation: {correlation:.3f}")
        
        return monthly
    
    def analyze_surcharge_compliance(self) -> Tuple[float, pd.DataFrame]:
     """
     Analyze surcharge compliance and leakage
    
     Question 3: Is it watertight? (Leakage detection)
     """
     logger.info("Analyzing surcharge compliance")
    
     df = self.load_combined_data(years=[ANALYSIS_YEAR])
     if df is None:
        return 0.0, pd.DataFrame()
    
     # Filter for trips after toll implementation
     df = df[df['pickup_time'] >= f'{ANALYSIS_YEAR}-01-05']
    
     # Identify leakage: trips starting outside, ending inside zone
     leakage_trips = df[
        (~df['pickup_loc'].isin(self.congestion_zone_ids)) &
        (df['dropoff_loc'].isin(self.congestion_zone_ids))
     ]
    
     if len(leakage_trips) == 0:
        return 1.0, pd.DataFrame()  # 100% compliance
    
     # FIX: Use proper Dask aggregation instead of lambda
     # Calculate missing surcharges more efficiently
     leakage_trips['missing_surcharge'] = leakage_trips['congestion_surcharge'] == 0
    
     # Aggregate by pickup location
     agg = leakage_trips.groupby('pickup_loc').agg({
        'pickup_time': 'count',
        'missing_surcharge': 'sum'  # Sum of True values = count of missing
     }).compute()
    
     agg.columns = ['total_trips', 'missing_surcharge']
     agg['missing_rate'] = agg['missing_surcharge'] / agg['total_trips']
    
     # Calculate overall compliance rate
     total_trips = agg['total_trips'].sum()
     total_missing = agg['missing_surcharge'].sum()
     compliance_rate = 1 - (total_missing / total_trips) if total_trips > 0 else 1.0
    
     # Get top 3 pickup locations with highest missing rates
     top_leakage = agg.nlargest(3, 'missing_rate')
    
     logger.info(f"Compliance rate: {compliance_rate:.2%}")
     logger.info(f"Top leakage locations: {len(top_leakage)}")
    
     return compliance_rate, top_leakage
    
    def analyze_ghost_trips(self) -> pd.DataFrame:
        """
        Analyze ghost trips from audit logs
        
        Question 3: Is it watertight? (Ghost trip detection)
        """
        logger.info("Analyzing ghost trips")
        
        audit_file = AUDIT_LOG_DIR / "combined_audit.parquet"
        if not audit_file.exists():
            logger.warning("No audit logs found")
            return pd.DataFrame()
        
        try:
            audit_df = dd.read_parquet(audit_file)
            
            # Group by VendorID and ghost type
            vendor_stats = audit_df.groupby(['VendorID', 'ghost_type']).size().compute()
            vendor_stats = vendor_stats.reset_index(name='count')
            
            # Get top 5 suspicious vendors
            top_vendors = vendor_stats.groupby('VendorID')['count'].sum().nlargest(5)
            
            result = top_vendors.reset_index()
            result.columns = ['VendorID', 'ghost_count']
            
            logger.info(f"Found {len(result)} suspicious vendors")
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing ghost trips: {e}")
            return pd.DataFrame()
    
    def calculate_zone_speeds(self) -> Dict:
        """Calculate average speeds by taxi zone"""
        logger.info("Calculating zone speeds")
        
        df = self.load_combined_data(years=[ANALYSIS_YEAR])
        if df is None:
            return {}
        
        # Filter for trips inside congestion zone
        zone_trips = df[
            (df['pickup_loc'].isin(self.congestion_zone_ids)) &
            (df['dropoff_loc'].isin(self.congestion_zone_ids))
        ]
        
        if len(zone_trips) == 0:
            return {}
        
        # Calculate average speed by pickup location
        zone_speeds = zone_trips.groupby('pickup_loc').agg({
            'speed_mph': 'mean',
            'trip_distance': 'mean',
            'trip_duration_min': 'mean',
            'pickup_time': 'count'
        }).compute()
        
        zone_speeds.columns = ['avg_speed', 'avg_distance', 'avg_duration', 'trip_count']
        
        return zone_speeds.to_dict()
    
    def aggregate_all(self) -> Dict[str, Any]:
        """
        Run all analyses and aggregate results
        """
        logger.info("=" * 60)
        logger.info("RUNNING ALL ANALYSES")
        logger.info("=" * 60)
        
        results = {}
        
        # Traffic flow analysis
        results['traffic_flow_2024'] = self.analyze_traffic_flow(COMPARISON_YEAR)
        results['traffic_flow_2025'] = self.analyze_traffic_flow(ANALYSIS_YEAR)
        
        # Volume comparison
        results['volume_comparison'] = self.compare_trip_volumes()
        
        # Border effect
        results['border_effect'] = self.analyze_border_effect()
        
        # Velocity analysis
        results['velocity_data'] = self.analyze_congestion_velocity()
        
        # Tip analysis
        results['tip_analysis'] = self.analyze_tip_crowding_out()
        
        # Compliance analysis
        compliance_rate, top_leakage = self.analyze_surcharge_compliance()
        results['compliance_rate'] = compliance_rate
        results['top_leakage'] = top_leakage
        
        # Ghost trip analysis
        results['suspicious_vendors'] = self.analyze_ghost_trips()
        
        # Zone speeds
        results['zone_speeds'] = self.calculate_zone_speeds()
        
        # Calculate key metrics
        results['summary_metrics'] = self._calculate_summary_metrics(results)
        
        # Save results
        self._save_results(results)
        
        logger.info("\n" + "=" * 60)
        logger.info("ANALYSIS COMPLETE")
        logger.info("=" * 60)
        
        return results
    
    def _calculate_summary_metrics(self, results: Dict) -> Dict:
        """Calculate summary metrics from analysis results"""
        metrics = {}
        
        # Traffic metrics
        flow_2025 = results.get('traffic_flow_2025', {})
        yellow_2025 = flow_2025.get('yellow', {})
        green_2025 = flow_2025.get('green', {})
        
        # Total surcharge revenue
        total_surcharge = (
            yellow_2025.get('total_surcharge', 0) + 
            green_2025.get('total_surcharge', 0)
        )
        metrics['total_surcharge_revenue'] = total_surcharge
        
        # Volume change
        vol_comp = results.get('volume_comparison', {})
        metrics['volume_decline_pct'] = vol_comp.get('decline_pct', 0)
        
        # Compliance
        metrics['compliance_rate'] = results.get('compliance_rate', 1.0)
        
        # Speed change
        velocity = results.get('velocity_data', {})
        if COMPARISON_YEAR in velocity and ANALYSIS_YEAR in velocity:
            speed_2024 = velocity[COMPARISON_YEAR]['speed_mph'].mean()
            speed_2025 = velocity[ANALYSIS_YEAR]['speed_mph'].mean()
            metrics['speed_change_pct'] = (
                (speed_2025 - speed_2024) / speed_2024 * 100
                if speed_2024 > 0 else 0
            )
        
        return metrics
    
    def _save_results(self, results: Dict):
     """Save analysis results to disk"""
     # Save as pickle
     with open(AGGREGATED_DATA_DIR / "analysis_results.pkl", 'wb') as f:
        pickle.dump(results, f)
    
     # Save as JSON for readability
     import json
    
     def convert_to_serializable(obj):
        if isinstance(obj, (pd.DataFrame, pd.Series)):
            return obj.astype(str).to_dict()  # Convert to string first
        elif isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.astype(str).tolist()  # Convert to string
        elif isinstance(obj, dict):
            return {str(k): convert_to_serializable(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [convert_to_serializable(item) for item in obj]
        elif pd.isna(obj):
            return None
        else:
            return str(obj)  # Convert everything else to string
    
     try:
        serializable_results = convert_to_serializable(results)
        
        with open(AGGREGATED_DATA_DIR / "analysis_results.json", 'w') as f:
            json.dump(serializable_results, f, indent=2, default=str)
        
        logger.info(f"Results saved to {AGGREGATED_DATA_DIR}")
     except Exception as e:
        logger.warning(f"Could not save JSON results: {e}")
        # Still save pickle even if JSON fails


if __name__ == "__main__":
    analysis = CongestionAnalysis()
    results = analysis.aggregate_all()