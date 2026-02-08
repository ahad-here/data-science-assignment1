"""
Weather data collection for rain elasticity analysis
"""

import requests
import pandas as pd
import dask.dataframe as dd
from datetime import datetime, timedelta
import logging
from pathlib import Path
import numpy as np
from typing import Dict, Optional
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


class WeatherData:
    """Collect and process weather data for elasticity analysis"""
    
    def __init__(self):
        self.weather_dir = PROCESSED_DATA_DIR / "weather"
        self.weather_dir.mkdir(parents=True, exist_ok=True)
    
    def fetch_weather_data(self, year: int) -> Optional[pd.DataFrame]:
        """
        Fetch daily precipitation data from OpenMeteo API
        
        Args:
            year: Year to fetch data for
            
        Returns:
            DataFrame with date and precipitation columns
        """
        cache_file = self.weather_dir / f"weather_{year}.parquet"
        
        # Check cache first
        if cache_file.exists():
            logger.info(f"Loading cached weather data for {year}")
            try:
                return pd.read_parquet(cache_file)
            except Exception as e:
                logger.warning(f"Error loading cache: {e}")
        
        logger.info(f"Fetching weather data for {year}")
        
        params = {
            "latitude": CENTRAL_PARK_COORDS["latitude"],
            "longitude": CENTRAL_PARK_COORDS["longitude"],
            "start_date": f"{year}-01-01",
            "end_date": f"{year}-12-31",
            "daily": "precipitation_sum",
            "timezone": "America/New_York",
            "models": "best_match"
        }
        
        try:
            response = requests.get(
                OPEN_METEO_URL,
                params=params,
                timeout=30,
                headers={'User-Agent': 'NYC-Congestion-Audit/1.0'}
            )
            response.raise_for_status()
            
            data = response.json()
            
            if 'daily' not in data:
                logger.error(f"No daily data in API response for {year}")
                return None
            
            # Create DataFrame
            weather_df = pd.DataFrame({
                'date': pd.to_datetime(data['daily']['time']),
                'precipitation_mm': data['daily']['precipitation_sum']
            })
            
            # Handle missing values
            weather_df['precipitation_mm'] = weather_df['precipitation_mm'].fillna(0)
            
            # Save to cache
            weather_df.to_parquet(cache_file, compression='snappy')
            
            logger.info(f"Fetched {len(weather_df)} days of weather data for {year}")
            return weather_df
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching weather data for {year}: {e}")
            
            # Try to load backup if available
            if cache_file.exists():
                logger.info("Loading from backup cache")
                return pd.read_parquet(cache_file)
            
            return None
        
        except Exception as e:
            logger.error(f"Unexpected error fetching weather: {e}")
            return None
    
    def get_daily_trip_counts(self, year: int) -> Optional[pd.DataFrame]:
        """
        Get daily trip counts for a given year
        
        Uses Dask for big data aggregation
        """
        logger.info(f"Calculating daily trip counts for {year}")
        
        # Find all processed files for the year
        files = []
        for taxi_type in ['yellow', 'green']:
            pattern = f"{taxi_type}_{year}_*.parquet"
            for file in PROCESSED_DATA_DIR.glob(pattern):
                files.append(str(file))
        
        if not files:
            logger.warning(f"No processed data found for {year}")
            return None
        
        try:
            # Read with Dask
            df = dd.read_parquet(files, engine='pyarrow')
            
            # Extract date and count
            df['date'] = df['pickup_time'].dt.date
            
            # Group by date and count trips
            daily_counts = df.groupby('date').size().compute()
            daily_counts = daily_counts.reset_index(name='trip_count')
            
            # Convert date column
            daily_counts['date'] = pd.to_datetime(daily_counts['date'])
            
            # Fill missing dates with 0
            date_range = pd.date_range(
                start=f'{year}-01-01',
                end=f'{year}-12-31',
                freq='D'
            )
            full_dates = pd.DataFrame({'date': date_range})
            
            daily_counts = pd.merge(
                full_dates,
                daily_counts,
                on='date',
                how='left'
            ).fillna({'trip_count': 0})
            
            logger.info(f"Calculated daily counts for {len(daily_counts)} days")
            return daily_counts
            
        except Exception as e:
            logger.error(f"Error calculating daily trip counts: {e}")
            return None
    
    def calculate_rain_elasticity(self, year: int) -> Optional[Dict]:
        """
        Calculate rain elasticity of demand
        
        Elasticity = (% change in trips) / (% change in precipitation)
        
        Returns:
            Dictionary with elasticity metrics
        """
        logger.info(f"Calculating rain elasticity for {year}")
        
        # Get weather data
        weather_df = self.fetch_weather_data(year)
        if weather_df is None or len(weather_df) == 0:
            logger.error(f"No weather data for {year}")
            return None
        
        # Get trip counts
        trips_df = self.get_daily_trip_counts(year)
        if trips_df is None or len(trips_df) == 0:
            logger.error(f"No trip data for {year}")
            return None
        
        # Merge datasets
        combined = pd.merge(
            trips_df,
            weather_df,
            on='date',
            how='inner'
        )
        
        if len(combined) == 0:
            logger.error("No overlapping data between weather and trips")
            return None
        
        # Log transformation for elasticity calculation
        # Add small constant to avoid log(0)
        combined['log_trips'] = np.log(combined['trip_count'] + 1)
        combined['log_precip'] = np.log(combined['precipitation_mm'] + 1)
        
        # Calculate correlation
        correlation = combined['trip_count'].corr(combined['precipitation_mm'])
        
        # Simple linear regression for elasticity
        from scipy import stats
        slope, intercept, r_value, p_value, std_err = stats.linregress(
            combined['precipitation_mm'],
            combined['trip_count']
        )
        
        # Calculate elasticity at mean values
        mean_trips = combined['trip_count'].mean()
        mean_precip = combined['precipitation_mm'].mean()
        
        if mean_precip > 0 and mean_trips > 0:
            # Arc elasticity formula
            elasticity = (slope * mean_precip) / mean_trips
        else:
            elasticity = 0
        
        # Determine elasticity type
        abs_elasticity = abs(elasticity)
        if abs_elasticity > 1.5:
            elasticity_type = "Highly Elastic"
        elif abs_elasticity > 1.0:
            elasticity_type = "Elastic"
        elif abs_elasticity > 0.5:
            elasticity_type = "Moderately Elastic"
        elif abs_elasticity > 0.2:
            elasticity_type = "Slightly Elastic"
        else:
            elasticity_type = "Inelastic"
        
        # Find wettest month
        combined['month'] = combined['date'].dt.month
        monthly_precip = combined.groupby('month')['precipitation_mm'].sum()
        wettest_month = monthly_precip.idxmax()
        wettest_month_name = datetime(2000, wettest_month, 1).strftime('%B')
        
        # Filter data for wettest month
        wettest_data = combined[combined['month'] == wettest_month].copy()
        
        # Prepare results
        results = {
            'year': year,
            'elasticity': float(elasticity),
            'elasticity_type': elasticity_type,
            'correlation': float(correlation),
            'r_squared': float(r_value ** 2),
            'p_value': float(p_value),
            'slope': float(slope),
            'mean_trips': float(mean_trips),
            'mean_precip': float(mean_precip),
            'wettest_month': wettest_month,
            'wettest_month_name': wettest_month_name,
            'wettest_month_data': wettest_data,
            'combined_data': combined,
            'sample_size': len(combined)
        }
        
        # Save results
        result_file = self.weather_dir / f"rain_elasticity_{year}.pkl"
        with open(result_file, 'wb') as f:
            pickle.dump(results, f)
        
        logger.info(f"Rain elasticity for {year}: {elasticity:.3f} ({elasticity_type})")
        logger.info(f"Correlation: {correlation:.3f}, R²: {r_value**2:.3f}")
        logger.info(f"Wettest month: {wettest_month_name}")
        
        return results
    
    def analyze_weather_impact(self) -> Dict[int, Dict]:
        """
        Analyze weather impact for both comparison and analysis years
        
        Returns:
            Dictionary with results for each year
        """
        logger.info("Analyzing weather impact")
        
        results = {}
        
        for year in [COMPARISON_YEAR, ANALYSIS_YEAR]:
            year_results = self.calculate_rain_elasticity(year)
            results[year] = year_results
        
        # Compare years
        if ANALYSIS_YEAR in results and COMPARISON_YEAR in results:
            elas_2024 = results[COMPARISON_YEAR].get('elasticity', 0)
            elas_2025 = results[ANALYSIS_YEAR].get('elasticity', 0)
            change = elas_2025 - elas_2024
            
            logger.info(f"\nElasticity comparison:")
            logger.info(f"  {COMPARISON_YEAR}: {elas_2024:.3f}")
            logger.info(f"  {ANALYSIS_YEAR}: {elas_2025:.3f}")
            logger.info(f"  Change: {change:+.3f}")
            
            results['comparison'] = {
                'elasticity_change': change,
                'interpretation': self._interpret_elasticity_change(change)
            }
        
        return results
    
    def _interpret_elasticity_change(self, change: float) -> str:
        """Interpret the change in elasticity"""
        abs_change = abs(change)
        
        if abs_change < 0.1:
            return "No significant change in rain sensitivity"
        elif change > 0:
            if abs_change > 0.3:
                return "Trips became more sensitive to rain in 2025"
            else:
                return "Slight increase in rain sensitivity"
        else:
            if abs_change > 0.3:
                return "Trips became less sensitive to rain in 2025"
            else:
                return "Slight decrease in rain sensitivity"
    
    def generate_weather_summary(self) -> pd.DataFrame:
        """Generate summary of weather analysis"""
        summary_data = []
        
        for year in [COMPARISON_YEAR, ANALYSIS_YEAR]:
            result_file = self.weather_dir / f"rain_elasticity_{year}.pkl"
            
            if result_file.exists():
                with open(result_file, 'rb') as f:
                    results = pickle.load(f)
                
                summary_data.append({
                    'year': year,
                    'elasticity': results.get('elasticity', 0),
                    'elasticity_type': results.get('elasticity_type', 'Unknown'),
                    'correlation': results.get('correlation', 0),
                    'r_squared': results.get('r_squared', 0),
                    'wettest_month': results.get('wettest_month_name', 'Unknown'),
                    'mean_precip_mm': results.get('mean_precip', 0),
                    'mean_daily_trips': results.get('mean_trips', 0),
                    'sample_size': results.get('sample_size', 0)
                })
        
        if summary_data:
            return pd.DataFrame(summary_data)
        else:
            return pd.DataFrame()


if __name__ == "__main__":
    weather = WeatherData()
    results = weather.analyze_weather_impact()
    
    # Print summary
    summary = weather.generate_weather_summary()
    if not summary.empty:
        print("\nWeather Analysis Summary:")
        print(summary.to_string(index=False))