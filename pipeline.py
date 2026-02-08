"""
Main pipeline for NYC Congestion Pricing Audit
"""

import logging
from pathlib import Path
import sys
from typing import Dict
import time

from config import *
from scraper import scrape_all_data
from etl import TLCETL
from analysis import CongestionAnalysis
from weather_api import WeatherData
from visualization import CongestionVisualizer
from audit_report import AuditReport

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


class CongestionPipeline:
    """Main pipeline orchestrator for NYC congestion pricing audit"""
    
    def __init__(self):
        self.start_time = None
        self.results = {}
        
    def log_step(self, step_name: str):
        """Log the start of a pipeline step"""
        logger.info("=" * 60)
        logger.info(f"STARTING STEP: {step_name}")
        logger.info("=" * 60)
    
    def log_completion(self, step_name: str, duration: float):
        """Log the completion of a pipeline step"""
        logger.info(f"[OK] Completed {step_name} in {duration:.1f} seconds")
    
    def run_scraping(self) -> Dict:
        """Step 1: Scrape TLC data"""
        self.log_step("DATA SCRAPING")
        start = time.time()
        
        try:
            results, missing_dec = scrape_all_data()
            duration = time.time() - start
            self.log_completion("Data Scraping", duration)
            
            self.results['scraping'] = results
            return missing_dec
            
        except Exception as e:
            logger.error(f"Error in scraping step: {e}")
            raise
    
    def run_etl(self, missing_dec: Dict) -> bool:
        """Step 2: ETL processing"""
        self.log_step("ETL PROCESSING")
        start = time.time()
        
        try:
            etl = TLCETL()
            success = etl.process_all(missing_dec)
            
            duration = time.time() - start
            self.log_completion("ETL Processing", duration)
            
            return success
            
        except Exception as e:
            logger.error(f"Error in ETL step: {e}")
            raise
    
    def run_analysis(self) -> Dict:
        """Step 3: Data analysis"""
        self.log_step("DATA ANALYSIS")
        start = time.time()
        
        try:
            analysis = CongestionAnalysis()
            results = analysis.aggregate_all()
            
            duration = time.time() - start
            self.log_completion("Data Analysis", duration)
            
            self.results['analysis'] = results
            return results
            
        except Exception as e:
            logger.error(f"Error in analysis step: {e}")
            raise
    
    def run_weather_analysis(self) -> Dict:
        """Step 4: Weather impact analysis"""
        self.log_step("WEATHER ANALYSIS")
        start = time.time()
        
        try:
            weather = WeatherData()
            results = weather.analyze_weather_impact()
            
            duration = time.time() - start
            self.log_completion("Weather Analysis", duration)
            
            self.results['weather'] = results
            return results
            
        except Exception as e:
            logger.error(f"Error in weather analysis step: {e}")
            raise
    
    def run_visualization(self, weather_results: Dict = None):
        """Step 5: Create visualizations"""
        self.log_step("VISUALIZATION")
        start = time.time()
        
        try:
            visualizer = CongestionVisualizer()
            results = visualizer.create_all_visualizations(weather_results)
            
            duration = time.time() - start
            self.log_completion("Visualization", duration)
            
            self.results['visualization'] = results
            return results
            
        except Exception as e:
            logger.error(f"Error in visualization step: {e}")
            raise
    
    def run_reporting(self):
        """Step 6: Generate reports"""
        self.log_step("REPORT GENERATION")
        start = time.time()
        
        try:
            report = AuditReport()
            results = report.generate_all_reports()
            
            duration = time.time() - start
            self.log_completion("Report Generation", duration)
            
            self.results['reporting'] = results
            return results
            
        except Exception as e:
            logger.error(f"Error in reporting step: {e}")
            raise
    
    def run_complete_pipeline(self):
        """Run the complete pipeline"""
        self.start_time = time.time()
        
        logger.info("=" * 60)
        logger.info("STARTING NYC CONGESTION PRICING AUDIT PIPELINE")
        logger.info("=" * 60)
        logger.info(f"Base Directory: {BASE_DIR}")
        logger.info(f"Analysis Year: {ANALYSIS_YEAR}")
        logger.info(f"Comparison Year: {COMPARISON_YEAR}")
        logger.info("")
        
        try:
            # Step 1: Data scraping
            missing_dec = self.run_scraping()
            
            # Step 2: ETL processing
            etl_success = self.run_etl(missing_dec)
            if not etl_success:
                logger.warning("ETL processing had some issues")
            
            # Step 3: Analysis
            analysis_results = self.run_analysis()
            
            # Step 4: Weather analysis
            weather_results = self.run_weather_analysis()
            
            # Step 5: Visualization
            visualization_results = self.run_visualization(weather_results)
            
            # Step 6: Reporting
            reporting_results = self.run_reporting()
            
            # Calculate total duration
            total_duration = time.time() - self.start_time
            
            # Generate pipeline summary
            self._generate_summary(total_duration)
            
            logger.info("\n" + "=" * 60)
            logger.info("PIPELINE COMPLETED SUCCESSFULLY")
            logger.info("=" * 60)
            logger.info(f"Total execution time: {total_duration:.1f} seconds")
            logger.info(f"Reports available in: {REPORT_DIR}")
            logger.info(f"Visualizations available in: {PLOTS_DIR}")
            logger.info("")
            logger.info("To launch the dashboard:")
            logger.info("  streamlit run streamlit_app.py")
            
            return True
            
        except Exception as e:
            logger.error(f"Pipeline failed: {e}")
            logger.error("Check the logs for details")
            return False
    
    def _generate_summary(self, total_duration: float):
        """Generate pipeline summary"""
        summary_file = OUTPUT_DIR / "pipeline_summary.txt"
        
        with open(summary_file, 'w') as f:
            f.write("=" * 60 + "\n")
            f.write("NYC CONGESTION PRICING AUDIT - PIPELINE SUMMARY\n")
            f.write("=" * 60 + "\n\n")
            
            f.write(f"Execution Date: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Total Duration: {total_duration:.1f} seconds\n\n")
            
            f.write("Pipeline Steps Completed:\n")
            f.write("-" * 40 + "\n")
            f.write("[OK] Data Scraping\n")
            f.write("[OK] ETL Processing\n")
            f.write("[OK] Data Analysis\n")
            f.write("[OK] Weather Analysis\n")
            f.write("[OK] Visualization\n")
            f.write("[OK] Report Generation\n\n")
            
            # Add key metrics if available
            if 'analysis' in self.results:
                analysis = self.results['analysis']
                summary_metrics = analysis.get('summary_metrics', {})
                
                if summary_metrics:
                    f.write("Key Metrics Generated:\n")
                    f.write("-" * 40 + "\n")
                    
                    for key, value in summary_metrics.items():
                        display_key = key.replace('_', ' ').title()
                        
                        if 'revenue' in key:
                            display_value = f"${value:,.0f}"
                        elif 'pct' in key or 'rate' in key:
                            display_value = f"{value:.1%}"
                        else:
                            display_value = f"{value:,.2f}" if isinstance(value, (int, float)) else str(value)
                        
                        f.write(f"{display_key}: {display_value}\n")
            
            f.write("\n" + "=" * 60 + "\n")
            f.write("Output Files:\n")
            f.write("-" * 40 + "\n")
            f.write(f"Reports: {REPORT_DIR}\n")
            f.write(f"Visualizations: {PLOTS_DIR}\n")
            f.write(f"Processed Data: {PROCESSED_DATA_DIR}\n")
            f.write(f"Analysis Results: {AGGREGATED_DATA_DIR}\n")
            f.write("\n" + "=" * 60 + "\n")


def main():
    """Main function to run the pipeline"""
    pipeline = CongestionPipeline()
    success = pipeline.run_complete_pipeline()
    
    if success:
        print("\n" + "=" * 60)
        print("[PARTY] PIPELINE COMPLETED SUCCESSFULLY!")
        print("=" * 60)
        print("\nNext steps:")
        print("1. View reports in the 'outputs/report' directory")
        print("2. Check visualizations in 'outputs/plots'")
        print("3. Launch the dashboard: streamlit run streamlit_app.py")
        print("\n" + "=" * 60)
    else:
        print("\n" + "=" * 60)
        print("[X] PIPELINE FAILED")
        print("=" * 60)
        print("Check the log file for details: audit_pipeline.log")
        sys.exit(1)


if __name__ == "__main__":
    main()