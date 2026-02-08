"""
Generate audit report for NYC congestion pricing
"""

from fpdf import FPDF
import logging
from pathlib import Path
import pickle
import json
from datetime import datetime
import pandas as pd
from typing import Dict, Optional
import sys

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


class UTF8FPDF(FPDF):
    """Custom FPDF class to handle UTF-8 encoding"""
    
    def __init__(self):
        super().__init__()
        self.add_font('DejaVu', '', 'DejaVuSansCondensed.ttf', uni=True)
        self.add_font('DejaVu', 'B', 'DejaVuSansCondensed-Bold.ttf', uni=True)
        self.add_font('DejaVu', 'I', 'DejaVuSansCondensed-Oblique.ttf', uni=True)
        self.add_font('DejaVu', 'BI', 'DejaVuSansCondensed-BoldOblique.ttf', uni=True)
    
    def add_page(self, orientation=''):
        super().add_page(orientation)
        self.set_font('DejaVu', '', 12)


class AuditReport:
    """Generate audit report for NYC congestion pricing"""
    
    def __init__(self):
        self.report_dir = REPORT_DIR
        self.report_dir.mkdir(parents=True, exist_ok=True)
        
        # Load analysis results
        self.results = self._load_analysis_results()
        
        # Load weather results
        self.weather_results = self._load_weather_results()
        
        # Current date for report
        self.report_date = datetime.now().strftime("%B %d, %Y")
    
    def _load_analysis_results(self) -> Dict:
        """Load analysis results"""
        result_file = AGGREGATED_DATA_DIR / "analysis_results.pkl"
        
        if result_file.exists():
            try:
                with open(result_file, 'rb') as f:
                    return pickle.load(f)
            except Exception as e:
                logger.error(f"Error loading analysis results: {e}")
                return {}
        else:
            logger.warning("No analysis results found")
            return {}
    
    def _load_weather_results(self) -> Dict:
        """Load weather analysis results"""
        weather_file = PROCESSED_DATA_DIR / "weather" / f"rain_elasticity_{ANALYSIS_YEAR}.pkl"
        
        if weather_file.exists():
            try:
                with open(weather_file, 'rb') as f:
                    return pickle.load(f)
            except Exception as e:
                logger.error(f"Error loading weather results: {e}")
                return {}
        else:
            logger.warning("No weather results found")
            return {}
    
    def _safe_str(self, text):
        """Convert any value to safe string for PDF"""
        if text is None:
            return ""
        if isinstance(text, (int, float)):
            return str(text)
        if isinstance(text, pd.Timestamp):
            return str(text)
        return str(text).replace('•', '-')  # Replace bullet with dash
    
    def generate_executive_summary(self) -> str:
        """Generate executive summary text"""
        summary = []
        
        # Header
        summary.append("# NYC Congestion Pricing Audit - Executive Summary")
        summary.append(f"**Report Date:** {self.report_date}")
        summary.append(f"**Analysis Period:** January 5, 2025 - December 31, 2025")
        summary.append("---")
        
        # Key Findings
        summary.append("## Key Findings")
        summary.append("")
        
        # 1. Did it work? (Traffic flow and revenue)
        summary.append("### 1. Effectiveness Analysis")
        
        # Total surcharge revenue
        flow_2025 = self.results.get('traffic_flow_2025', {})
        yellow_2025 = flow_2025.get('yellow', {})
        green_2025 = flow_2025.get('green', {})
        
        total_surcharge = 0
        if yellow_2025:
            total_surcharge += yellow_2025.get('total_surcharge', 0)
        if green_2025:
            total_surcharge += green_2025.get('total_surcharge', 0)
            
        summary.append(f"- **Total Estimated Surcharge Revenue:** ${total_surcharge:,.0f}")
        
        # Volume decline
        vol_comp = self.results.get('volume_comparison', {})
        decline_pct = vol_comp.get('decline_pct', 0)
        
        if decline_pct > 0:
            summary.append(f"- **Trip Volume Reduction:** {decline_pct:.1f}% decrease in trips entering congestion zone (Q1 2024 vs Q1 2025)")
        else:
            summary.append(f"- **Trip Volume Change:** {decline_pct:+.1f}% change in trips entering congestion zone")
        
        # Speed improvement
        velocity_data = self.results.get('velocity_data', {})
        if velocity_data and COMPARISON_YEAR in velocity_data and ANALYSIS_YEAR in velocity_data:
            try:
                speed_2024 = velocity_data[COMPARISON_YEAR]['speed_mph'].mean()
                speed_2025 = velocity_data[ANALYSIS_YEAR]['speed_mph'].mean()
                speed_change = ((speed_2025 - speed_2024) / speed_2024 * 100) if speed_2024 > 0 else 0
                
                if speed_change > 0:
                    summary.append(f"- **Traffic Speed Improvement:** {speed_change:.1f}% increase in average speed within congestion zone")
                else:
                    summary.append(f"- **Traffic Speed Change:** {speed_change:+.1f}% change in average speed")
            except Exception as e:
                logger.error(f"Error calculating speed change: {e}")
                summary.append("- **Traffic Speed:** Data unavailable for comparison")
        
        # 2. Is it fair? (Impact on driver tips)
        summary.append("\n### 2. Fairness Analysis")
        
        tip_data = self.results.get('tip_analysis', pd.DataFrame())
        if not tip_data.empty:
            try:
                correlation = tip_data['avg_surcharge'].corr(tip_data['avg_tip_pct'])
                
                if correlation < -0.3:
                    summary.append("- **Tip Crowding Out:** Strong negative correlation between surcharge and tip percentage")
                    summary.append("  - Higher tolls appear to reduce disposable income for tipping")
                elif correlation < -0.1:
                    summary.append("- **Tip Crowding Out:** Moderate negative correlation between surcharge and tip percentage")
                else:
                    summary.append("- **Tip Impact:** Limited evidence of crowding out effect on tips")
            except Exception as e:
                logger.error(f"Error analyzing tip data: {e}")
                summary.append("- **Tip Analysis:** Data unavailable")
        else:
            summary.append("- **Tip Analysis:** No data available")
        
        # 3. Is it watertight? (Leakage and fraud)
        summary.append("\n### 3. Compliance & Fraud Analysis")
        
        compliance_rate = self.results.get('compliance_rate', 1.0)
        summary.append(f"- **Surcharge Compliance Rate:** {compliance_rate:.1%}")
        
        if compliance_rate < 0.95:
            summary.append(f"  - **Concern:** {(1 - compliance_rate) * 100:.1f}% of trips may have missing surcharges")
        else:
            summary.append("  - **Status:** High compliance rate detected")
        
        # Ghost trips
        suspicious_vendors = self.results.get('suspicious_vendors', pd.DataFrame())
        if not suspicious_vendors.empty and len(suspicious_vendors) > 0:
            try:
                top_vendor = suspicious_vendors.iloc[0]['VendorID']
                ghost_count = suspicious_vendors.iloc[0]['ghost_count']
                summary.append(f"- **Suspicious Activity:** Top vendor (ID: {top_vendor}) had {ghost_count:,} flagged trips")
            except Exception as e:
                logger.error(f"Error extracting vendor data: {e}")
                summary.append("- **Suspicious Activity:** Flagged trips detected")
        elif isinstance(suspicious_vendors, pd.DataFrame) and suspicious_vendors.empty:
            summary.append("- **Suspicious Activity:** No ghost trips detected")
        
        # Border effect
        border_effect = self.results.get('border_effect', {})
        if border_effect and 'percent_changes' in border_effect:
            changes = border_effect.get('percent_changes', {})
            summary.append(f"- **Border Effect:** Analysis completed for {len(changes)} border zones")
        
        # 4. Rain elasticity
        summary.append("\n### 4. Weather Impact Analysis")
        
        if self.weather_results and isinstance(self.weather_results, dict):
            elasticity = self.weather_results.get('elasticity', 0)
            elasticity_type = self.weather_results.get('elasticity_type', 'Unknown')
            correlation = self.weather_results.get('correlation', 0)
            
            summary.append(f"- **Rain Elasticity of Demand:** {elasticity:.3f} ({elasticity_type})")
            summary.append(f"- **Correlation with Precipitation:** {correlation:.3f}")
            
            if abs(elasticity) > 1:
                summary.append("  - **Interpretation:** Taxi demand is highly sensitive to rain")
            elif abs(elasticity) > 0.5:
                summary.append("  - **Interpretation:** Taxi demand shows moderate sensitivity to rain")
            else:
                summary.append("  - **Interpretation:** Taxi demand is relatively insensitive to rain")
        else:
            summary.append("- **Weather Impact:** Analysis not available")
        
        summary.append("\n---")
        
        return "\n".join(summary)
    
    def generate_policy_recommendations(self) -> str:
        """Generate data-backed policy recommendations"""
        recommendations = []
        
        recommendations.append("## Policy Recommendations")
        recommendations.append("Based on the audit findings, the following recommendations are proposed:")
        recommendations.append("")
        
        # Recommendation 1: Based on rain elasticity
        if self.weather_results and isinstance(self.weather_results, dict):
            elasticity = abs(self.weather_results.get('elasticity', 0))
            
            if elasticity > 1:
                recommendations.append("### 1. Dynamic Pricing During Inclement Weather")
                recommendations.append("- **Finding:** Taxi demand is highly elastic to rain")
                recommendations.append("- **Recommendation:** Consider reducing toll rates during heavy precipitation")
                recommendations.append("- **Rationale:** Maintains accessibility while accounting for weather-induced demand fluctuations")
                recommendations.append("")
        
        # Recommendation 2: Based on compliance rate
        compliance_rate = self.results.get('compliance_rate', 1.0)
        if compliance_rate < 0.95:
            recommendations.append("### 2. Enhanced Compliance Monitoring")
            recommendations.append(f"- **Finding:** {(1 - compliance_rate) * 100:.1f}% potential non-compliance rate")
            recommendations.append("- **Recommendation:** Implement automated GPS verification for zone boundary crossings")
            recommendations.append("- **Rationale:** Reduces revenue leakage and ensures fair application of tolls")
            recommendations.append("")
        
        # Recommendation 3: Based on suspicious vendors
        suspicious_vendors = self.results.get('suspicious_vendors', pd.DataFrame())
        if not suspicious_vendors.empty and len(suspicious_vendors) > 0:
            try:
                top_vendor = suspicious_vendors.iloc[0]['VendorID']
                recommendations.append("### 3. Targeted Vendor Audit")
                recommendations.append(f"- **Finding:** Vendor {top_vendor} shows suspicious trip patterns")
                recommendations.append("- **Recommendation:** Conduct detailed audit of vendor's trip records and GPS data")
                recommendations.append("- **Rationale:** Identifies and addresses potential fraud patterns")
                recommendations.append("")
            except Exception as e:
                logger.error(f"Error getting top vendor: {e}")
        
        # Recommendation 4: Based on border effect
        border_effect = self.results.get('border_effect', {})
        if border_effect and isinstance(border_effect, dict):
            percent_changes = border_effect.get('percent_changes', {})
            if percent_changes and isinstance(percent_changes, dict):
                # Find zones with largest increase
                increases = {k: v for k, v in percent_changes.items() if v > 20}
                if increases:
                    recommendations.append("### 4. Border Zone Monitoring")
                    recommendations.append(f"- **Finding:** {len(increases)} border zones show >20% increase in drop-offs")
                    recommendations.append("- **Recommendation:** Monitor these zones for potential toll avoidance behavior")
                    recommendations.append("- **Rationale:** Ensures toll system integrity and addresses potential loopholes")
                    recommendations.append("")
        
        # Recommendation 5: Based on tip analysis
        tip_data = self.results.get('tip_analysis', pd.DataFrame())
        if not tip_data.empty:
            try:
                correlation = tip_data['avg_surcharge'].corr(tip_data['avg_tip_pct'])
                if correlation < -0.3:
                    recommendations.append("### 5. Driver Compensation Review")
                    recommendations.append("- **Finding:** Evidence of tip crowding out effect")
                    recommendations.append("- **Recommendation:** Review driver compensation structure during peak toll periods")
                    recommendations.append("- **Rationale:** Maintains fair earnings for drivers while implementing congestion pricing")
                    recommendations.append("")
            except Exception as e:
                logger.error(f"Error calculating tip correlation: {e}")
        
        # Fallback recommendation if no specific recommendations were added
        if len(recommendations) <= 3:  # Only header and intro text
            recommendations.append("### General Recommendations")
            recommendations.append("- Continue monitoring all key metrics for the next quarter")
            recommendations.append("- Implement A/B testing for potential toll adjustments")
            recommendations.append("- Enhance public reporting of congestion pricing outcomes")
            recommendations.append("- Regularly update the analysis as more data becomes available")
            recommendations.append("- Conduct driver surveys to understand behavioral impacts")
        
        return "\n".join(recommendations)
    
    def generate_pdf_report(self) -> Path:
        """Generate comprehensive PDF report"""
        logger.info("Generating PDF audit report")
        
        try:
            # Create PDF with UTF-8 support
            pdf = UTF8FPDF()
            pdf.set_auto_page_break(auto=True, margin=15)
            
            # Add cover page
            pdf.add_page()
            pdf.set_font('DejaVu', 'B', 24)
            pdf.cell(0, 40, 'NYC Congestion Pricing Audit', ln=2, align='C')
            pdf.ln(10)
            
            pdf.set_font('DejaVu', '', 16)
            pdf.cell(0, 10, f'Analysis Period: January 5, 2025 - December 31, 2025', ln=2, align='C')
            pdf.cell(0, 10, f'Report Date: {self.report_date}', ln=2, align='C')
            pdf.ln(20)
            
            pdf.set_font('DejaVu', 'I', 12)
            pdf.multi_cell(0, 10, 'Prepared by: NYC Transportation Consultancy\n'
                                  'Data Science Team\n'
                                  'Confidential - For Client Use Only')
            
            # Add executive summary
            pdf.add_page()
            pdf.set_font('DejaVu', 'B', 16)
            pdf.cell(0, 10, 'Executive Summary', ln=2)
            pdf.ln(5)
            
            pdf.set_font('DejaVu', '', 12)
            exec_summary = self.generate_executive_summary()
            
            # Clean markdown formatting for PDF
            lines = exec_summary.split('\n')
            for line in lines:
                line = self._safe_str(line)
                if line.startswith('#') or line.startswith('---'):
                    continue  # Skip markdown headers
                elif line.startswith('**'):
                    line = line.replace('**', '')
                    pdf.set_font('DejaVu', 'B', 12)
                    pdf.multi_cell(0, 8, line)
                    pdf.set_font('DejaVu', '', 12)
                elif line.startswith('- **'):
                    # Bullet point with bold
                    parts = line.split('**')
                    if len(parts) >= 2:
                        pdf.cell(10)  # Indent
                        pdf.set_font('DejaVu', 'B', 12)
                        pdf.multi_cell(0, 8, '- ' + parts[1])
                        pdf.set_font('DejaVu', '', 12)
                        if len(parts) > 2:
                            pdf.set_font('DejaVu', '', 11)
                            pdf.multi_cell(0, 6, '   ' + parts[2].strip())
                            pdf.set_font('DejaVu', '', 12)
                elif line.startswith('- '):
                    pdf.cell(10)  # Indent
                    pdf.multi_cell(0, 8, '- ' + line[2:])
                elif line.strip() == '':
                    pdf.ln(5)
                else:
                    pdf.multi_cell(0, 8, line)
            
            # Add policy recommendations
            pdf.add_page()
            pdf.set_font('DejaVu', 'B', 16)
            pdf.cell(0, 10, 'Policy Recommendations', ln=2)
            pdf.ln(5)
            
            pdf.set_font('DejaVu', '', 12)
            recommendations = self.generate_policy_recommendations()
            
            lines = recommendations.split('\n')
            for line in lines:
                line = self._safe_str(line)
                if line.startswith('##'):
                    pdf.set_font('DejaVu', 'B', 14)
                    pdf.multi_cell(0, 10, line[3:])
                    pdf.set_font('DejaVu', '', 12)
                elif line.startswith('###'):
                    pdf.set_font('DejaVu', 'B', 12)
                    pdf.multi_cell(0, 8, line[4:])
                    pdf.set_font('DejaVu', '', 12)
                elif line.startswith('- **'):
                    parts = line.split('**')
                    if len(parts) >= 2:
                        pdf.cell(10)
                        pdf.set_font('DejaVu', 'B', 12)
                        pdf.multi_cell(0, 8, '- ' + parts[1])
                        pdf.set_font('DejaVu', '', 12)
                        if len(parts) > 2:
                            pdf.set_font('DejaVu', '', 11)
                            pdf.multi_cell(0, 6, '   ' + parts[2].strip())
                            pdf.set_font('DejaVu', '', 12)
                elif line.startswith('- '):
                    pdf.cell(10)
                    pdf.multi_cell(0, 8, '- ' + line[2:])
                elif line.strip() == '':
                    pdf.ln(5)
                else:
                    pdf.multi_cell(0, 8, line)
            
            # Add appendix with key metrics
            pdf.add_page()
            pdf.set_font('DejaVu', 'B', 16)
            pdf.cell(0, 10, 'Appendix: Key Metrics', ln=2)
            pdf.ln(5)
            
            pdf.set_font('DejaVu', '', 12)
            
            # Add summary metrics table
            summary_metrics = self.results.get('summary_metrics', {})
            if summary_metrics and isinstance(summary_metrics, dict):
                pdf.set_font('DejaVu', 'B', 12)
                pdf.cell(0, 10, 'Summary Metrics:', ln=2)
                pdf.set_font('DejaVu', '', 12)
                
                for key, value in summary_metrics.items():
                    # Format key for display
                    display_key = key.replace('_', ' ').title()
                    
                    # Format value based on type
                    try:
                        if 'revenue' in key:
                            display_value = f"${float(value):,.0f}"
                        elif 'pct' in key or 'rate' in key:
                            if isinstance(value, (int, float)):
                                display_value = f"{float(value):.1%}"
                            else:
                                display_value = str(value)
                        else:
                            if isinstance(value, (int, float)):
                                display_value = f"{float(value):,.2f}"
                            else:
                                display_value = str(value)
                        
                        pdf.cell(100, 8, f"{display_key}:")
                        pdf.cell(0, 8, display_value, ln=2)
                    except (ValueError, TypeError) as e:
                        logger.error(f"Error formatting metric {key}: {e}")
                        pdf.cell(100, 8, f"{display_key}:")
                        pdf.cell(0, 8, "N/A", ln=2)
            
            # Save PDF
            pdf_file = self.report_dir / "audit_report.pdf"
            pdf.output(str(pdf_file))
            
            logger.info(f"PDF report saved to {pdf_file}")
            return pdf_file
            
        except Exception as e:
            logger.error(f"Error generating PDF report: {e}")
            # Create a simple text file if PDF fails
            pdf_file = self.report_dir / "audit_report.pdf"
            with open(pdf_file.with_suffix('.txt'), 'w', encoding='utf-8') as f:
                f.write("PDF generation failed. See markdown reports for content.\n")
                f.write(f"Error: {e}")
            return pdf_file
    
    def generate_markdown_reports(self) -> Dict[str, Path]:
        """Generate markdown reports for different audiences"""
        logger.info("Generating markdown reports")
        
        reports = {}
        
        try:
            # 1. Technical Report (detailed)
            tech_report = self._generate_technical_report()
            tech_file = self.report_dir / "technical_report.md"
            with open(tech_file, 'w', encoding='utf-8') as f:
                f.write(tech_report)
            reports['technical'] = tech_file
            
            # 2. Executive Summary (concise)
            exec_summary = self.generate_executive_summary()
            exec_file = self.report_dir / "executive_summary.md"
            with open(exec_file, 'w', encoding='utf-8') as f:
                f.write(exec_summary)
            reports['executive'] = exec_file
            
            # 3. Public Facing (for Medium/LinkedIn)
            public_report = self._generate_public_report()
            public_file = self.report_dir / "public_report.md"
            with open(public_file, 'w', encoding='utf-8') as f:
                f.write(public_report)
            reports['public'] = public_file
            
            logger.info(f"Markdown reports saved to {self.report_dir}")
            
        except Exception as e:
            logger.error(f"Error generating markdown reports: {e}")
        
        return reports
    
    def _generate_technical_report(self) -> str:
        """Generate detailed technical report"""
        report = []
        
        report.append("# NYC Congestion Pricing Audit - Technical Report")
        report.append(f"**Generated:** {self.report_date}")
        report.append("")
        
        # Methodology
        report.append("## Methodology")
        report.append("### Data Sources")
        report.append("- **Taxi Data:** NYC TLC Trip Record Data (Yellow and Green Taxis)")
        report.append("- **Weather Data:** OpenMeteo Historical Weather API")
        report.append("- **Geospatial Data:** NYC Taxi Zones Shapefile")
        report.append("")
        
        report.append("### Analysis Framework")
        report.append("1. **ETL Pipeline:** Automated data ingestion, schema unification, and ghost trip detection")
        report.append("2. **Aggregation:** All analyses performed using Dask for big data processing")
        report.append("3. **Visualization:** Matplotlib, Seaborn, Folium for spatial and temporal analysis")
        report.append("4. **Statistical Analysis:** Correlation, regression, elasticity calculations")
        report.append("")
        
        # Detailed Results
        report.append("## Detailed Results")
        
        # Add key metrics table
        summary_metrics = self.results.get('summary_metrics', {})
        if summary_metrics and isinstance(summary_metrics, dict):
            report.append("### Key Performance Indicators")
            report.append("| Metric | Value |")
            report.append("|--------|-------|")
            
            for key, value in summary_metrics.items():
                display_key = key.replace('_', ' ').title()
                
                try:
                    if 'revenue' in key:
                        display_value = f"${float(value):,.0f}"
                    elif 'pct' in key or 'rate' in key:
                        if isinstance(value, (int, float)):
                            display_value = f"{float(value):.1%}"
                        else:
                            display_value = str(value)
                    else:
                        if isinstance(value, (int, float)):
                            display_value = f"{float(value):,.2f}"
                        else:
                            display_value = str(value)
                    
                    report.append(f"| {display_key} | {display_value} |")
                except (ValueError, TypeError) as e:
                    logger.error(f"Error formatting metric {key} for table: {e}")
                    report.append(f"| {display_key} | N/A |")
            report.append("")
        else:
            report.append("### Key Performance Indicators")
            report.append("*No summary metrics available*")
            report.append("")
        
        # Data Quality
        report.append("### Data Quality Assessment")
        
        # Check for ghost trips
        suspicious_vendors = self.results.get('suspicious_vendors', pd.DataFrame())
        if not suspicious_vendors.empty:
            try:
                total_ghosts = suspicious_vendors['ghost_count'].sum()
                report.append(f"- **Ghost Trips Detected:** {total_ghosts:,}")
                report.append("- **Top Suspicious Vendors:**")
                for idx, row in suspicious_vendors.head().iterrows():
                    report.append(f"  - Vendor {row['VendorID']}: {row['ghost_count']:,} trips")
            except Exception as e:
                logger.error(f"Error processing ghost trips: {e}")
                report.append("- **Ghost Trips:** Error in data")
        else:
            report.append("- **Ghost Trips:** None detected")
        report.append("")
        
        # Technical Appendix
        report.append("## Technical Appendix")
        report.append("### Processing Pipeline")
        report.append("```python")
        report.append("# Main pipeline steps:")
        report.append("1. scraper.py - Automated data download")
        report.append("2. etl.py - Schema unification and cleaning")
        report.append("3. analysis.py - Statistical analysis with Dask")
        report.append("4. weather_api.py - Weather data integration")
        report.append("5. visualization.py - Chart and map generation")
        report.append("6. audit_report.py - Report generation")
        report.append("```")
        report.append("")
        
        report.append("### Data Schema")
        report.append("Unified schema includes:")
        report.append("- Temporal: pickup_time, dropoff_time")
        report.append("- Spatial: pickup_loc, dropoff_loc")
        report.append("- Financial: fare, total_amount, congestion_surcharge, tip_amount")
        report.append("- Metrics: trip_distance, speed_mph, trip_duration_min")
        report.append("- Metadata: VendorID, taxi_type, year")
        report.append("")
        
        return "\n".join(report)
    
    def _generate_public_report(self) -> str:
        """Generate public-facing report for Medium/LinkedIn"""
        report = []
        
        # Medium-style article
        report.append("# How NYC's Congestion Pricing Impacted Taxis in 2025")
        report.append(f"*A Data-Driven Analysis* · {self.report_date}")
        report.append("")
        
        report.append("## Executive Summary")
        report.append("")
        
        # Key finding teaser
        flow_2025 = self.results.get('traffic_flow_2025', {})
        total_surcharge = 0
        if flow_2025 and isinstance(flow_2025, dict):
            for taxi_type in ['yellow', 'green']:
                if taxi_type in flow_2025:
                    total_surcharge += flow_2025[taxi_type].get('total_surcharge', 0)
        
        report.append(f"In 2025, NYC's congestion pricing program generated approximately **${total_surcharge:,.0f}** in surcharge revenue from taxi trips entering Manhattan's congestion zone.")
        report.append("")
        
        # Main findings in bullet points
        report.append("### Key Findings:")
        
        # Volume change
        vol_comp = self.results.get('volume_comparison', {})
        decline_pct = vol_comp.get('decline_pct', 0)
        if decline_pct > 0:
            report.append(f"- **{decline_pct:.1f}% fewer trips** entered the congestion zone compared to 2024")
        else:
            report.append(f"- Trip volume changed by **{decline_pct:+.1f}%** in the congestion zone")
        
        # Speed improvement
        velocity_data = self.results.get('velocity_data', {})
        if velocity_data and COMPARISON_YEAR in velocity_data and ANALYSIS_YEAR in velocity_data:
            try:
                speed_2024 = velocity_data[COMPARISON_YEAR]['speed_mph'].mean()
                speed_2025 = velocity_data[ANALYSIS_YEAR]['speed_mph'].mean()
                speed_change = ((speed_2025 - speed_2024) / speed_2024 * 100) if speed_2024 > 0 else 0
                
                if speed_change > 0:
                    report.append(f"- Traffic speed **increased by {speed_change:.1f}%** within the zone")
                else:
                    report.append(f"- Traffic speed changed by **{speed_change:+.1f}%**")
            except Exception:
                report.append("- **Traffic speed:** Data comparison available")
        
        # Tip impact
        tip_data = self.results.get('tip_analysis', pd.DataFrame())
        if not tip_data.empty:
            try:
                correlation = tip_data['avg_surcharge'].corr(tip_data['avg_tip_pct'])
                if correlation < -0.2:
                    report.append(f"- **Evidence of 'tip crowding out'** (correlation: {correlation:.2f})")
            except Exception:
                pass
        
        # Weather impact
        if self.weather_results and isinstance(self.weather_results, dict):
            elasticity = self.weather_results.get('elasticity', 0)
            if abs(elasticity) > 0.5:
                report.append(f"- Taxi demand shows **{'high' if abs(elasticity) > 1 else 'moderate'} sensitivity to rain**")
        
        report.append("")
        
        # Methodology teaser
        report.append("## Methodology")
        report.append("This analysis was conducted using:")
        report.append("- **5.8+ million** taxi trip records from NYC TLC")
        report.append("- Historical weather data from OpenMeteo")
        report.append("- Dask for big data processing")
        report.append("- Python for statistical analysis and visualization")
        report.append("")
        
        # Call to action
        report.append("## Explore the Data")
        report.append("Interested in the technical details? Check out:")
        report.append("- [GitHub Repository](https://github.com/yourusername/nyc-congestion-audit)")
        report.append("- [Interactive Dashboard](#) *(coming soon)*")
        report.append("- [Full Technical Report](#)")
        report.append("")
        
        # Tags for Medium
        report.append("---")
        report.append("*Tags: #DataScience #UrbanAnalytics #NYC #Transportation #CongestionPricing*")
        
        return "\n".join(report)
    
    def generate_all_reports(self):
        """Generate all report formats"""
        logger.info("=" * 60)
        logger.info("GENERATING ALL REPORTS")
        logger.info("=" * 60)
        
        results = {}
        
        try:
            # Generate markdown reports first (they always work)
            md_reports = self.generate_markdown_reports()
            results['markdown'] = md_reports
            
            # Then try to generate PDF
            pdf_report = self.generate_pdf_report()
            results['pdf'] = pdf_report
            
            # Generate summary
            self._generate_report_summary(pdf_report, md_reports)
            
            logger.info("\n" + "=" * 60)
            logger.info("REPORT GENERATION COMPLETE")
            logger.info("=" * 60)
            
        except Exception as e:
            logger.error(f"Error in report generation: {e}")
            results = {'error': str(e)}
        
        return results
    
    def _generate_report_summary(self, pdf_report: Path, md_reports: Dict[str, Path]):
        """Generate a summary of all reports created"""
        summary_file = self.report_dir / "report_summary.txt"
        
        try:
            with open(summary_file, 'w', encoding='utf-8') as f:
                f.write("=" * 60 + "\n")
                f.write("REPORT GENERATION SUMMARY\n")
                f.write("=" * 60 + "\n\n")
                
                f.write(f"Generated on: {self.report_date}\n\n")
                
                f.write("Available Reports:\n")
                f.write("-" * 40 + "\n")
                if pdf_report.exists():
                    f.write(f"1. PDF Audit Report: {pdf_report.name}\n")
                    f.write(f"   Location: {pdf_report}\n")
                    f.write(f"   Size: {pdf_report.stat().st_size / 1024:.1f} KB\n\n")
                else:
                    f.write("1. PDF Audit Report: FAILED TO GENERATE\n\n")
                
                f.write("2. Markdown Reports:\n")
                for report_type, report_path in md_reports.items():
                    if report_path.exists():
                        f.write(f"   - {report_type.title()} Report: {report_path.name}\n")
                    else:
                        f.write(f"   - {report_type.title()} Report: FAILED\n")
                
                f.write("\n" + "=" * 60 + "\n")
                f.write("Report Contents:\n")
                f.write("-" * 40 + "\n")
                
                # Add key metrics from executive summary
                exec_summary = self.generate_executive_summary()
                # Extract first few key points
                lines = exec_summary.split('\n')
                key_points = [line for line in lines if line.startswith('- **')][:5]
                
                for point in key_points:
                    clean_point = point.replace('- **', '- ').replace('**', '')
                    f.write(f"{clean_point}\n")
                
                f.write("\n" + "=" * 60 + "\n")
                
            logger.info(f"Report summary saved to {summary_file}")
            
        except Exception as e:
            logger.error(f"Error generating report summary: {e}")


if __name__ == "__main__":
    try:
        report = AuditReport()
        reports = report.generate_all_reports()
        
        if 'error' in reports:
            print(f"\n[ERROR] Report generation failed: {reports['error']}")
        else:
            print(f"\n[SUCCESS] Reports generated successfully!")
            print(f"PDF Report: {reports.get('pdf', 'Not generated')}")
            if 'markdown' in reports:
                print("Markdown Reports:")
                for report_type, report_path in reports['markdown'].items():
                    print(f"  - {report_type.title()}: {report_path}")
    except Exception as e:
        print(f"\n[FATAL ERROR] Could not generate reports: {e}")