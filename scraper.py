"""
Automated scraper for TLC trip data
"""

import requests
import pandas as pd
from pathlib import Path
import time
import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from tqdm import tqdm
import sys
from typing import Dict, List, Tuple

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


class TLCScraper:
    """Scrape TLC trip record data"""
    
    def __init__(self, taxi_type: str):
        self.taxi_type = taxi_type
        self.data_dir = RAW_DATA_DIR / taxi_type
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
    def construct_url(self, year: int, month: int) -> str:
        """Construct URL for parquet file"""
        pattern = YELLOW_PATTERN if self.taxi_type == 'yellow' else GREEN_PATTERN
        filename = pattern.format(year=year, month=month)
        return f"{TLC_BASE_URL}{filename}"
    
    def check_file_exists(self, year: int, month: int) -> bool:
        """Check if file exists on server"""
        url = self.construct_url(year, month)
        try:
            response = requests.head(url, timeout=10)
            return response.status_code == 200
        except:
            return False
    
    def download_file(self, year: int, month: int, max_retries: int = 3) -> bool:
        """Download a single month's data"""
        url = self.construct_url(year, month)
        filename = f"{self.taxi_type}_tripdata_{year}-{month:02d}.parquet"
        filepath = self.data_dir / filename
        
        # Skip if already exists and valid
        if filepath.exists() and filepath.stat().st_size > 1024:
            logger.debug(f"Skipping {filename} - already exists")
            return True
        
        for attempt in range(max_retries):
            try:
                response = requests.get(url, stream=True, timeout=30)
                response.raise_for_status()
                
                total_size = int(response.headers.get('content-length', 0))
                
                with open(filepath, 'wb') as f, tqdm(
                    desc=f"{filename[:30]:<30}",
                    total=total_size,
                    unit='B',
                    unit_scale=True,
                    unit_divisor=1024,
                    leave=False
                ) as pbar:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            pbar.update(len(chunk))
                
                # Verify file size
                if filepath.stat().st_size < 1024:
                    logger.warning(f"File too small: {filename}")
                    filepath.unlink()
                    continue
                    
                logger.info(f"Downloaded {filename} ({total_size/1024/1024:.1f} MB)")
                return True
                
            except Exception as e:
                logger.warning(f"Attempt {attempt + 1} failed for {filename}: {e}")
                time.sleep(2 ** attempt)  # Exponential backoff
        
        logger.error(f"Failed to download {filename} after {max_retries} attempts")
        return False
    
    def get_available_months(self, year: int) -> List[int]:
        """Get list of available months for a given year"""
        available_months = []
        
        # Check months 1-12
        with ThreadPoolExecutor(max_workers=5) as executor:
            futures = {
                executor.submit(self.check_file_exists, year, month): month
                for month in range(1, 13)
            }
            
            for future in tqdm(
                as_completed(futures),
                total=len(futures),
                desc=f"Checking {self.taxi_type} {year}",
                leave=False
            ):
                month = futures[future]
                try:
                    if future.result():
                        available_months.append(month)
                        logger.debug(f"Found data for {year}-{month:02d}")
                except Exception as e:
                    logger.error(f"Error checking {year}-{month:02d}: {e}")
        
        return sorted(available_months)
    
    def download_year(self, year: int, max_workers: int = 3) -> Tuple[bool, List[int]]:
        """Download all available months for a year"""
        logger.info(f"Downloading {self.taxi_type} data for {year}")
        
        available_months = self.get_available_months(year)
        if not available_months:
            logger.warning(f"No data available for {self.taxi_type} {year}")
            return False, []
        
        logger.info(f"Found {len(available_months)} months for {year}: {available_months}")
        
        # Download files
        success_count = 0
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = {
                executor.submit(self.download_file, year, month): month
                for month in available_months
            }
            
            for future in tqdm(
                as_completed(futures),
                total=len(futures),
                desc=f"Downloading {self.taxi_type} {year}",
                leave=True
            ):
                month = futures[future]
                try:
                    if future.result():
                        success_count += 1
                except Exception as e:
                    logger.error(f"Error downloading {year}-{month:02d}: {e}")
        
        success_rate = success_count / len(available_months) if available_months else 0
        success = success_rate >= 0.8  # 80% success threshold
        
        logger.info(f"Downloaded {success_count}/{len(available_months)} months "
                   f"({success_rate:.1%}) for {self.taxi_type} {year}")
        
        return success, available_months
    
    def validate_schema(self, filepath: Path) -> bool:
        """Validate file schema and integrity"""
        try:
            import pyarrow.parquet as pq
            
            # Check file size
            if not filepath.exists() or filepath.stat().st_size < 1024:
                return False
            
            # Read metadata without loading full file
            metadata = pq.read_metadata(filepath)
            
            # Check if required columns exist
            required_cols = list(COLUMN_MAPPINGS[self.taxi_type].values())
            actual_cols = metadata.schema.names
            
            missing_cols = [col for col in required_cols if col not in actual_cols]
            if missing_cols:
                logger.warning(f"Missing columns in {filepath.name}: {missing_cols}")
                # Some columns might be optional
                if all(col in ['congestion_surcharge', 'tip_amount'] for col in missing_cols):
                    logger.info(f"Optional columns missing, continuing")
                else:
                    return False
            
            return True
            
        except Exception as e:
            logger.error(f"Error validating {filepath}: {e}")
            return False


def scrape_all_data() -> Tuple[Dict, Dict]:
    """
    Scrape data for both taxi types for 2024 and 2025
    
    Returns:
        Tuple of (results dict, missing_dec dict)
    """
    logger.info("=" * 60)
    logger.info("STARTING TLC DATA SCRAPING")
    logger.info("=" * 60)
    
    results = {}
    missing_dec = {}
    
    for taxi_type in ['yellow', 'green']:
        logger.info(f"\nProcessing {taxi_type.upper()} taxi data...")
        
        scraper = TLCScraper(taxi_type)
        type_results = {}
        
        # Download 2024 and 2025 data
        for year in [COMPARISON_YEAR, ANALYSIS_YEAR]:
            success, available_months = scraper.download_year(year)
            type_results[year] = {
                'success': success,
                'available_months': available_months
            }
            
            # Check if December is missing for 2025
            if year == ANALYSIS_YEAR:
                missing_dec[taxi_type] = 12 not in available_months
                logger.info(f"December {ANALYSIS_YEAR} available: {not missing_dec[taxi_type]}")
        
        # Download 2023 December if needed for imputation
        if missing_dec[taxi_type]:
            logger.info(f"December {ANALYSIS_YEAR} missing for {taxi_type}, "
                       f"downloading December 2023 for imputation")
            scraper.download_file(2023, 12)
        
        # Validate downloaded files
        valid_files = []
        invalid_files = []
        for filepath in scraper.data_dir.glob("*.parquet"):
            if scraper.validate_schema(filepath):
                valid_files.append(filepath.name)
            else:
                invalid_files.append(filepath.name)
        
        type_results['validation'] = {
            'valid_files': len(valid_files),
            'invalid_files': len(invalid_files)
        }
        
        results[taxi_type] = type_results
    
    # Print summary
    logger.info("\n" + "=" * 60)
    logger.info("SCRAPING SUMMARY")
    logger.info("=" * 60)
    
    for taxi_type, stats in results.items():
        logger.info(f"\n{taxi_type.upper()} TAXIS:")
        for year in [COMPARISON_YEAR, ANALYSIS_YEAR]:
            if year in stats:
                avail = stats[year].get('available_months', [])
                success = stats[year].get('success', False)
                logger.info(f"  {year}: {'[OK]' if success else '[FAIL]'} "
                          f"({len(avail)} months: {avail})")
        
        if taxi_type in missing_dec and missing_dec[taxi_type]:
            logger.info(f"  December {ANALYSIS_YEAR}: MISSING (will be imputed)")
        
        val = stats.get('validation', {})
        logger.info(f"  Valid files: {val.get('valid_files', 0)}")
        logger.info(f"  Invalid files: {val.get('invalid_files', 0)}")
    
    return results, missing_dec


if __name__ == "__main__":
    scrape_all_data()