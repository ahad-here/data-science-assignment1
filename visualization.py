"""
Visualization module for NYC congestion pricing audit
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import folium
from folium.plugins import HeatMap
import geopandas as gpd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import logging
from pathlib import Path
import pickle
import json
from typing import Dict, Optional, Tuple
import sys
import zipfile
import urllib.request
import tempfile

from config import *

# Setup plotting style
plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")
plt.rcParams['figure.figsize'] = (12, 8)
plt.rcParams['figure.dpi'] = 100
plt.rcParams['savefig.dpi'] = 300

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


class CongestionVisualizer:
    """Create visualizations for congestion pricing audit"""
    
    def __init__(self):
        self.plots_dir = PLOTS_DIR
        self.plots_dir.mkdir(parents=True, exist_ok=True)
        
        # Load analysis results
        self.results = self._load_results()
        
        # Load taxi zones shapefile
        self.zones_gdf = self._load_taxi_zones()
    
    def _load_results(self) -> Dict:
        """Load analysis results"""
        result_file = AGGREGATED_DATA_DIR / "analysis_results.pkl"
        
        if result_file.exists():
            with open(result_file, 'rb') as f:
                return pickle.load(f)
        else:
            logger.warning("No analysis results found")
            return {}
    
    def _load_taxi_zones(self) -> Optional[gpd.GeoDataFrame]:
        """Load taxi zones shapefile"""
        zones_dir = DATA_DIR / "taxi_zones"
        zones_dir.mkdir(parents=True, exist_ok=True)
        
        shapefile_path = zones_dir / "taxi_zones.shp"
        
        if not shapefile_path.exists():
            logger.info("Downloading taxi zones shapefile...")
            try:
                # Download zip file
                zip_path = zones_dir / "taxi_zones.zip"
                urllib.request.urlretrieve(TAXI_ZONES_URL, zip_path)
                
                # Extract
                with zipfile.ZipFile(zip_path, 'r') as z:
                    z.extractall(zones_dir)
                
                logger.info("Taxi zones shapefile downloaded")
            except Exception as e:
                logger.error(f"Error downloading taxi zones: {e}")
                return None
        
        try:
            gdf = gpd.read_file(shapefile_path)
            gdf['LocationID'] = gdf['LocationID'].astype(int)
            return gdf
        except Exception as e:
            logger.error(f"Error loading shapefile: {e}")
            return None
    
    def create_border_effect_map(self) -> Optional[folium.Map]:
        """
        Create choropleth map showing border effect
        
        Hypothesis: Are passengers ending trips just outside the zone to avoid the toll?
        """
        logger.info("Creating border effect map")
        
        if 'border_effect' not in self.results or self.zones_gdf is None:
            logger.warning("No data for border effect map")
            return None
        
        border_data = self.results['border_effect']
        percent_changes = border_data.get('percent_changes', {})
        
        if not percent_changes:
            logger.warning("No percent change data")
            return None
        
        # Prepare data for merging
        changes_df = pd.DataFrame.from_dict(
            percent_changes, 
            orient='index', 
            columns=['percent_change']
        )
        changes_df['LocationID'] = changes_df.index.astype(int)
        
        # Merge with zones
        merged_gdf = self.zones_gdf.merge(
            changes_df, 
            on='LocationID', 
            how='left'
        )
        merged_gdf['percent_change'] = merged_gdf['percent_change'].fillna(0)
        
        # Create base map centered on NYC
        m = folium.Map(
            location=[40.75, -73.98],
            zoom_start=11,
            tiles='CartoDB positron'
        )
        
        # Add congestion zone boundary
        congestion_zones = merged_gdf[
            merged_gdf['LocationID'].isin(CONGESTION_ZONE_IDS)
        ]
        
        folium.GeoJson(
            congestion_zones,
            style_function=lambda x: {
                'fillColor': '#ff7800',
                'color': '#ff7800',
                'weight': 2,
                'fillOpacity': 0.1
            },
            name="Congestion Zone"
        ).add_to(m)
        
        # Add choropleth for border effect
        choropleth = folium.Choropleth(
            geo_data=merged_gdf,
            data=merged_gdf,
            columns=['LocationID', 'percent_change'],
            key_on='feature.properties.LocationID',
            fill_color='RdYlBu_r',  # Red-Yellow-Blue reversed
            fill_opacity=0.7,
            line_opacity=0.2,
            legend_name='% Change in Drop-offs (2024 vs 2025)',
            bins=7,
            nan_fill_color='white',
            nan_fill_opacity=0,
            name="Border Effect"
        ).add_to(m)
        
        # Add tooltips
        choropleth.geojson.add_child(
            folium.features.GeoJsonTooltip(
                fields=['zone', 'percent_change'],
                aliases=['Zone:', 'Change:'],
                style=(
                    "background-color: white; color: #333333; "
                    "font-family: arial; font-size: 12px; padding: 10px;"
                )
            )
        )
        
        # Add layer control
        folium.LayerControl().add_to(m)
        
        # Save map
        map_file = self.plots_dir / "border_effect_map.html"
        m.save(str(map_file))
        
        logger.info(f"Border effect map saved to {map_file}")
        return m
    
    def create_velocity_heatmaps(self) -> Dict:
        """
        Create velocity heatmaps for Q1 2024 vs 2025
        
        Hypothesis: Did the toll actually speed up traffic?
        """
        logger.info("Creating velocity heatmaps")
        
        if 'velocity_data' not in self.results:
            logger.warning("No velocity data")
            return {}
        
        velocity_data = self.results['velocity_data']
        figs = {}
        
        day_names = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 
                     'Friday', 'Saturday', 'Sunday']
        
        for year in [COMPARISON_YEAR, ANALYSIS_YEAR]:
            if year not in velocity_data:
                continue
            
            data = velocity_data[year]
            
            # Pivot for heatmap
            heatmap_df = data.reset_index()
            heatmap_pivot = heatmap_df.pivot(
                index='day', 
                columns='hour', 
                values='speed_mph'
            )
            
            # Create figure
            fig, ax = plt.subplots(figsize=(14, 8))
            
            # Create heatmap
            im = ax.imshow(
                heatmap_pivot.values,
                cmap='viridis',
                aspect='auto',
                interpolation='nearest'
            )
            
            # Customize axes
            ax.set_xticks(range(0, 24, 2))
            ax.set_xticklabels([f"{h:02d}:00" for h in range(0, 24, 2)])
            ax.set_yticks(range(7))
            ax.set_yticklabels(day_names)
            
            # Add colorbar
            cbar = plt.colorbar(im, ax=ax)
            cbar.set_label('Average Speed (MPH)')
            
            # Add title and labels
            ax.set_title(
                f'Average Trip Speed Inside Congestion Zone\n'
                f'Q1 {year} - Before vs After Toll Implementation',
                fontsize=14,
                fontweight='bold'
            )
            ax.set_xlabel('Hour of Day', fontsize=12)
            ax.set_ylabel('Day of Week', fontsize=12)
            
            # Add grid
            ax.grid(visible=True, which='both', linestyle='--', alpha=0.3)
            
            # Annotate with average speed
            avg_speed = heatmap_pivot.values.mean()
            ax.text(
                0.02, 0.98,
                f'Average Speed: {avg_speed:.1f} MPH',
                transform=ax.transAxes,
                fontsize=11,
                verticalalignment='top',
                bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8)
            )
            
            plt.tight_layout()
            
            # Save figure
            fig_file = self.plots_dir / f"velocity_heatmap_{year}.png"
            fig.savefig(fig_file, dpi=300, bbox_inches='tight')
            plt.close(fig)
            
            figs[year] = fig_file
            
            logger.info(f"Velocity heatmap for {year} saved")
        
        return figs
    
    def create_tip_analysis_chart(self) -> Optional[Path]:
        """
        Create tip percentage vs surcharge chart
        
        Hypothesis: Higher tolls reduce the disposable income passengers leave for drivers
        """
        logger.info("Creating tip analysis chart")
        
        if 'tip_analysis' not in self.results:
            logger.warning("No tip analysis data")
            return None
        
        tip_data = self.results['tip_analysis']
        
        if tip_data.empty:
            logger.warning("Empty tip analysis data")
            return None
        
        # Create figure with dual axes
        fig, ax1 = plt.subplots(figsize=(12, 6))
        
        # Bar chart for average surcharge
        months = tip_data.index
        month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 
                       'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        
        bars = ax1.bar(
            months,
            tip_data['avg_surcharge'],
            color='steelblue',
            alpha=0.7,
            width=0.8,
            label='Average Surcharge'
        )
        
        ax1.set_xlabel('Month', fontsize=12)
        ax1.set_ylabel('Average Surcharge ($)', color='steelblue', fontsize=12)
        ax1.tick_params(axis='y', labelcolor='steelblue')
        ax1.set_xticks(months)
        ax1.set_xticklabels(month_names[:len(months)], rotation=45)
        
        # Line chart for average tip percentage
        ax2 = ax1.twinx()
        line = ax2.plot(
            months,
            tip_data['avg_tip_pct'],
            color='crimson',
            marker='o',
            linewidth=2,
            markersize=8,
            label='Average Tip %'
        )
        
        ax2.set_ylabel('Average Tip Percentage (%)', color='crimson', fontsize=12)
        ax2.tick_params(axis='y', labelcolor='crimson')
        
        # Add title and grid
        plt.title(
            'Tip Percentage vs Congestion Surcharge Analysis - 2025\n'
            '"Crowding Out" Effect of Congestion Pricing',
            fontsize=14,
            fontweight='bold'
        )
        
        # Add legend
        lines_labels = [ax1.get_legend_handles_labels(), ax2.get_legend_handles_labels()]
        lines, labels = [sum(lol, []) for lol in zip(*lines_labels)]
        ax1.legend(lines, labels, loc='upper right')
        
        # Add correlation annotation
        correlation = tip_data['avg_surcharge'].corr(tip_data['avg_tip_pct'])
        ax1.text(
            0.02, 0.98,
            f'Correlation: {correlation:.3f}',
            transform=ax1.transAxes,
            fontsize=11,
            verticalalignment='top',
            bbox=dict(boxstyle='round', facecolor='lightgray', alpha=0.8)
        )
        
        # Add grid
        ax1.grid(True, alpha=0.3, linestyle='--')
        
        plt.tight_layout()
        
        # Save figure
        fig_file = self.plots_dir / "tip_analysis.png"
        fig.savefig(fig_file, dpi=300, bbox_inches='tight')
        plt.close(fig)
        
        logger.info(f"Tip analysis chart saved to {fig_file}")
        return fig_file
    
    def create_rain_elasticity_plot(self, weather_results: Dict) -> Optional[Path]:
        """
        Create rain elasticity scatter plot
        
        Visualization: Plot "Daily Trip Count vs. Precipitation (mm)" for the wettest month
        """
        logger.info("Creating rain elasticity plot")
        
        if not weather_results or ANALYSIS_YEAR not in weather_results:
            logger.warning("No weather results for analysis year")
            return None
        
        year_data = weather_results[ANALYSIS_YEAR]
        
        if not year_data or 'wettest_month_data' not in year_data:
            logger.warning("No wettest month data")
            return None
        
        wettest_data = year_data['wettest_month_data']
        wettest_month = year_data.get('wettest_month_name', 'Unknown')
        elasticity = year_data.get('elasticity', 0)
        elasticity_type = year_data.get('elasticity_type', 'Unknown')
        
        if wettest_data.empty:
            logger.warning("Empty wettest month data")
            return None
        
        # Create scatter plot
        fig, ax = plt.subplots(figsize=(12, 7))
        
        # Scatter plot with size based on trip count
        scatter = ax.scatter(
            wettest_data['precipitation_mm'],
            wettest_data['trip_count'],
            c=wettest_data['precipitation_mm'],
            cmap='Blues',
            s=100,
            alpha=0.7,
            edgecolors='black',
            linewidth=0.5
        )
        
        # Add regression line
        z = np.polyfit(
            wettest_data['precipitation_mm'], 
            wettest_data['trip_count'], 
            1
        )
        p = np.poly1d(z)
        
        x_range = np.linspace(
            wettest_data['precipitation_mm'].min(),
            wettest_data['precipitation_mm'].max(),
            100
        )
        ax.plot(
            x_range,
            p(x_range),
            color='red',
            linewidth=2,
            linestyle='--',
            label=f'Regression line (slope={z[0]:.1f})'
        )
        
        # Customize plot
        ax.set_xlabel('Daily Precipitation (mm)', fontsize=12)
        ax.set_ylabel('Daily Trip Count', fontsize=12)
        
        title = (
            f'Rain Elasticity of Taxi Demand - {wettest_month} {ANALYSIS_YEAR}\n'
            f'Elasticity: {elasticity:.3f} ({elasticity_type})\n'
            f'Correlation: {year_data.get("correlation", 0):.3f}'
        )
        ax.set_title(title, fontsize=14, fontweight='bold')
        
        # Add colorbar
        cbar = plt.colorbar(scatter, ax=ax)
        cbar.set_label('Precipitation (mm)')
        
        # Add grid
        ax.grid(True, alpha=0.3, linestyle='--')
        
        # Add legend
        ax.legend(loc='upper right')
        
        # Add annotation for interpretation
        interpretation = self._get_elasticity_interpretation(elasticity)
        ax.text(
            0.02, 0.98,
            interpretation,
            transform=ax.transAxes,
            fontsize=10,
            verticalalignment='top',
            bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8)
        )
        
        plt.tight_layout()
        
        # Save figure
        fig_file = self.plots_dir / "rain_elasticity_scatter.png"
        fig.savefig(fig_file, dpi=300, bbox_inches='tight')
        plt.close(fig)
        
        logger.info(f"Rain elasticity plot saved to {fig_file}")
        return fig_file
    
    def _get_elasticity_interpretation(self, elasticity: float) -> str:
        """Get interpretation text for elasticity value"""
        abs_elas = abs(elasticity)
        
        if abs_elas > 1.5:
            return "Highly Elastic: Trips are very sensitive to rain"
        elif abs_elas > 1.0:
            return "Elastic: Trips are sensitive to rain"
        elif abs_elas > 0.5:
            return "Moderately Elastic: Some sensitivity to rain"
        elif abs_elas > 0.2:
            return "Slightly Elastic: Limited sensitivity to rain"
        else:
            return "Inelastic: Trips are not sensitive to rain"
    
    def create_revenue_analysis_chart(self) -> Tuple[Optional[Path], float]:
        """
        Create revenue analysis chart
        
        Shows monthly revenue and surcharge for 2025
        """
        logger.info("Creating revenue analysis chart")
        
        if 'traffic_flow_2025' not in self.results:
            logger.warning("No traffic flow data for 2025")
            return None, 0
        
        flow_data = self.results['traffic_flow_2025']
        
        # Prepare data
        months = list(range(1, 13))
        month_names = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 
                       'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
        
        yellow_revenue = []
        green_revenue = []
        yellow_surcharge = []
        green_surcharge = []
        
        for month in months:
            # Yellow taxi
            if 'yellow' in flow_data and 'monthly_stats' in flow_data['yellow']:
                stats = flow_data['yellow']['monthly_stats']
                if month in stats.index:
                    yellow_revenue.append(stats.loc[month, 'total_revenue'] / 1e6)  # Millions
                    yellow_surcharge.append(stats.loc[month, 'surcharge_revenue'] / 1e6)
                else:
                    yellow_revenue.append(0)
                    yellow_surcharge.append(0)
            else:
                yellow_revenue.append(0)
                yellow_surcharge.append(0)
            
            # Green taxi
            if 'green' in flow_data and 'monthly_stats' in flow_data['green']:
                stats = flow_data['green']['monthly_stats']
                if month in stats.index:
                    green_revenue.append(stats.loc[month, 'total_revenue'] / 1e6)  # Millions
                    green_surcharge.append(stats.loc[month, 'surcharge_revenue'] / 1e6)
                else:
                    green_revenue.append(0)
                    green_surcharge.append(0)
            else:
                green_revenue.append(0)
                green_surcharge.append(0)
        
        # Calculate total surcharge revenue
        total_surcharge = sum(yellow_surcharge) + sum(green_surcharge)
        
        # Create figure with subplots
        fig, axes = plt.subplots(2, 1, figsize=(14, 10), sharex=True)
        
        x = np.arange(len(months))
        width = 0.35
        
        # Plot 1: Total Revenue
        axes[0].bar(
            x - width/2,
            yellow_revenue,
            width,
            label='Yellow Taxis',
            color='#FFD700',  # Gold
            alpha=0.8
        )
        axes[0].bar(
            x + width/2,
            green_revenue,
            width,
            label='Green Taxis',
            color='#228B22',  # Forest green
            alpha=0.8
        )
        axes[0].set_ylabel('Revenue ($ Millions)', fontsize=12)
        axes[0].set_title(
            'Monthly Taxi Revenue 2025 - Congestion Zone Trips',
            fontsize=14,
            fontweight='bold'
        )
        axes[0].legend(loc='upper left')
        axes[0].grid(True, alpha=0.3, linestyle='--')
        
        # Add total revenue annotation
        total_rev = sum(yellow_revenue) + sum(green_revenue)
        axes[0].text(
            0.02, 0.98,
            f'Total Revenue: ${total_rev:,.1f}M',
            transform=axes[0].transAxes,
            fontsize=11,
            verticalalignment='top',
            bbox=dict(boxstyle='round', facecolor='lightgray', alpha=0.8)
        )
        
        # Plot 2: Congestion Surcharge
        axes[1].bar(
            x - width/2,
            yellow_surcharge,
            width,
            label='Yellow Taxis',
            color='#FFD700',
            alpha=0.8
        )
        axes[1].bar(
            x + width/2,
            green_surcharge,
            width,
            label='Green Taxis',
            color='#228B22',
            alpha=0.8
        )
        axes[1].set_xlabel('Month', fontsize=12)
        axes[1].set_ylabel('Surcharge ($ Millions)', fontsize=12)
        axes[1].set_title(
            'Monthly Congestion Surcharge Revenue 2025',
            fontsize=14,
            fontweight='bold'
        )
        axes[1].legend(loc='upper left')
        axes[1].grid(True, alpha=0.3, linestyle='--')
        
        # Set x-ticks
        axes[1].set_xticks(x)
        axes[1].set_xticklabels(month_names, rotation=45)
        
        # Add total surcharge annotation
        axes[1].text(
            0.02, 0.98,
            f'Total Surcharge: ${total_surcharge:,.1f}M',
            transform=axes[1].transAxes,
            fontsize=11,
            verticalalignment='top',
            bbox=dict(boxstyle='round', facecolor='lightgray', alpha=0.8)
        )
        
        plt.tight_layout()
        
        # Save figure
        fig_file = self.plots_dir / "revenue_analysis.png"
        fig.savefig(fig_file, dpi=300, bbox_inches='tight')
        plt.close(fig)
        
        logger.info(f"Revenue analysis chart saved to {fig_file}")
        return fig_file, total_surcharge
    
    def create_compliance_analysis_chart(self) -> Optional[Path]:
     """
     Create chart for surcharge compliance analysis
     """
     logger.info("Creating compliance analysis chart")
    
     if 'compliance_rate' not in self.results or 'top_leakage' not in self.results:
        logger.warning("No compliance data")
        return None
    
     compliance_rate = self.results.get('compliance_rate', 1.0)
     top_leakage = self.results.get('top_leakage', pd.DataFrame())
    
     if top_leakage.empty:
        logger.warning("Empty leakage data")
        # Create a simple compliance chart anyway
        return self._create_simple_compliance_chart(compliance_rate)
    
     # Check what columns are actually available
     logger.debug(f"Top leakage columns: {top_leakage.columns.tolist()}")
    
     # Create figure
     fig, axes = plt.subplots(1, 2, figsize=(14, 6))
    
     # Plot 1: Compliance rate gauge
     ax1 = axes[0]
     self._create_compliance_gauge(ax1, compliance_rate)
    
     # Plot 2: Top leakage locations - handle different column names
     ax2 = axes[1]
    
     try:
        # Try different possible column names
        if 'rate' in top_leakage.columns:
            missing_col = 'rate'
        elif 'missing_rate' in top_leakage.columns:
            missing_col = 'missing_rate'
        elif 'leakage_rate' in top_leakage.columns:
            missing_col = 'leakage_rate'
        else:
            # If no rate column, calculate it
            if 'missing_count' in top_leakage.columns and 'total_trips' in top_leakage.columns:
                top_leakage['rate'] = top_leakage['missing_count'] / top_leakage['total_trips']
                missing_col = 'rate'
            else:
                # Just use the first numeric column
                numeric_cols = top_leakage.select_dtypes(include=[np.number]).columns
                if len(numeric_cols) > 0:
                    missing_col = numeric_cols[0]
                else:
                    raise ValueError("No suitable columns found for leakage analysis")
        
        # Prepare data
        locations = [f"Zone {int(idx)}" if isinstance(idx, (int, float)) else str(idx) 
                    for idx in top_leakage.index]
        missing_rates = top_leakage[missing_col].values * 100  # Convert to percentage
        
        bars = ax2.barh(locations, missing_rates, color='coral', alpha=0.7)
        ax2.set_xlabel(f'Missing Surcharge Rate (%)', fontsize=12)
        ax2.set_title('Top Leakage Locations\n(Highest Missing Surcharge Rate)', 
                     fontsize=12, fontweight='bold')
        ax2.invert_yaxis()  # Highest on top
        ax2.grid(True, alpha=0.3, linestyle='--', axis='x')
        
        # Add value labels
        for bar in bars:
            width = bar.get_width()
            ax2.text(
                width + 0.5,
                bar.get_y() + bar.get_height()/2,
                f'{width:.1f}%',
                ha='left',
                va='center',
                fontweight='bold'
            )
        
        plt.tight_layout()
        
        # Save figure
        fig_file = self.plots_dir / "compliance_analysis.png"
        fig.savefig(fig_file, dpi=300, bbox_inches='tight')
        plt.close(fig)
        
        logger.info(f"Compliance analysis chart saved to {fig_file}")
        return fig_file
        
     except Exception as e:
        logger.error(f"Error creating leakage chart: {e}")
        # Fall back to simple chart
        plt.close(fig)
        return self._create_simple_compliance_chart(compliance_rate)

    
    def _create_compliance_gauge(self, ax, compliance_rate: float):
        """Create gauge chart for compliance rate"""
        # Colors for gauge
        colors = ['#FF4C4C', '#FFA500', '#32CD32', '#228B22']
        
        # Create gauge
        wedges, texts = ax.pie(
            [25, 25, 25, 25],
            colors=colors,
            startangle=90,
            counterclock=False,
            wedgeprops=dict(width=0.3, edgecolor='w')
        )
        
        # Add needle
        angle = 180 * compliance_rate  # Convert to degrees (0-100% -> 0-180)
        ax.arrow(
            0, 0,
            0.5 * np.cos(np.radians(angle)),
            0.5 * np.sin(np.radians(angle)),
            width=0.02,
            head_width=0.05,
            head_length=0.1,
            fc='black',
            ec='black'
        )
        
        # Add center circle
        centre_circle = plt.Circle((0, 0), 0.15, fc='white', ec='black')
        ax.add_artist(centre_circle)
        
        # Add compliance rate text
        ax.text(
            0, 0,
            f'{compliance_rate:.1%}',
            ha='center',
            va='center',
            fontsize=20,
            fontweight='bold'
        )
        
        # Add labels
        ax.text(0, 0.6, 'Compliance Rate', ha='center', fontsize=12, fontweight='bold')
        ax.text(-0.85, -0.1, '0%', ha='center', fontsize=10)
        ax.text(0, -0.85, '50%', ha='center', fontsize=10)
        ax.text(0.85, -0.1, '100%', ha='center', fontsize=10)
        
        ax.set_aspect('equal')
        ax.set_xlim(-1, 1)
        ax.set_ylim(-1, 1)
    
    def create_all_visualizations(self, weather_results: Dict = None) -> Dict:
        """
        Create all visualizations
        """
        logger.info("=" * 60)
        logger.info("CREATING ALL VISUALIZATIONS")
        logger.info("=" * 60)
        
        visualizations = {}
        
        # Border effect map
        visualizations['border_map'] = self.create_border_effect_map()
        
        # Velocity heatmaps
        visualizations['velocity_plots'] = self.create_velocity_heatmaps()
        
        # Tip analysis
        visualizations['tip_plot'] = self.create_tip_analysis_chart()
        
        # Revenue analysis
        visualizations['revenue_plot'], total_surcharge = self.create_revenue_analysis_chart()
        visualizations['total_surcharge'] = total_surcharge
        
        # Compliance analysis
        visualizations['compliance_plot'] = self.create_compliance_analysis_chart()
        
        # Rain elasticity plot (if weather data available)
        if weather_results:
            visualizations['rain_plot'] = self.create_rain_elasticity_plot(weather_results)
        
        # Create summary dashboard
        self.create_summary_dashboard(visualizations, weather_results)
        
        logger.info("\n" + "=" * 60)
        logger.info("VISUALIZATION COMPLETE")
        logger.info("=" * 60)
        
        return visualizations
    
    def create_summary_dashboard(self, visualizations: Dict, weather_results: Dict = None):
        """Create a summary dashboard image"""
        logger.info("Creating summary dashboard")
        
        # This would create a comprehensive dashboard image
        # For simplicity, we'll create a text summary
        
        summary_file = self.plots_dir / "visualization_summary.txt"
        
        with open(summary_file, 'w') as f:
            f.write("=" * 60 + "\n")
            f.write("NYC CONGESTION PRICING AUDIT - VISUALIZATION SUMMARY\n")
            f.write("=" * 60 + "\n\n")
            
            f.write("Created Visualizations:\n")
            f.write("-" * 40 + "\n")
            
            if visualizations.get('border_map'):
                f.write("[OK] Border Effect Map (HTML)\n")
            
            if visualizations.get('velocity_plots'):
                f.write("[OK] Velocity Heatmaps (2024 vs 2025)\n")
            
            if visualizations.get('tip_plot'):
                f.write("[OK] Tip Crowding Out Analysis\n")
            
            if visualizations.get('revenue_plot'):
                f.write("[OK] Revenue Analysis Chart\n")
                if 'total_surcharge' in visualizations:
                    f.write(f"  Total Estimated Surcharge: ${visualizations['total_surcharge']:,.1f}M\n")
            
            if visualizations.get('compliance_plot'):
                f.write("[OK] Compliance Analysis Chart\n")
            
            if visualizations.get('rain_plot') and weather_results:
                f.write("[OK] Rain Elasticity Analysis\n")
                if ANALYSIS_YEAR in weather_results:
                    elas = weather_results[ANALYSIS_YEAR].get('elasticity', 0)
                    elas_type = weather_results[ANALYSIS_YEAR].get('elasticity_type', 'Unknown')
                    f.write(f"  Elasticity: {elas:.3f} ({elas_type})\n")
            
            f.write("\n" + "=" * 60 + "\n")
            f.write("All visualizations saved to: " + str(self.plots_dir) + "\n")
            f.write("=" * 60 + "\n")
        
        logger.info(f"Summary saved to {summary_file}")
    def _create_simple_compliance_chart(self, compliance_rate: float) -> Path:
     """Create a simple compliance chart when detailed data is unavailable"""
     fig, ax = plt.subplots(figsize=(8, 6))
    
     # Create a simple gauge
     colors = ['#FF4C4C', '#FFA500', '#32CD32', '#228B22']
     wedges, _ = ax.pie(
        [25, 25, 25, 25],
        colors=colors,
        startangle=90,
        counterclock=False,
        wedgeprops=dict(width=0.3, edgecolor='w')
     )
    
     # Add needle
     angle = 180 * compliance_rate
     ax.arrow(
        0, 0,
        0.5 * np.cos(np.radians(angle)),
        0.5 * np.sin(np.radians(angle)),
        width=0.02,
        head_width=0.05,
        head_length=0.1,
        fc='black',
        ec='black'
     )
    
     # Add center circle
     centre_circle = plt.Circle((0, 0), 0.15, fc='white', ec='black')
     ax.add_artist(centre_circle)
    
     # Add compliance rate text
     ax.text(0, 0, f'{compliance_rate:.1%}', ha='center', va='center', 
            fontsize=20, fontweight='bold')
    
     # Add labels
     ax.text(0, 0.6, 'Surcharge Compliance Rate', ha='center', 
            fontsize=14, fontweight='bold')
     ax.text(-0.85, -0.1, '0%', ha='center', fontsize=10)
     ax.text(0, -0.85, '50%', ha='center', fontsize=10)
     ax.text(0.85, -0.1, '100%', ha='center', fontsize=10)
    
     ax.set_aspect('equal')
     ax.set_xlim(-1, 1)
     ax.set_ylim(-1, 1)
    
     # Add compliance status
     if compliance_rate >= 0.95:
        status = "EXCELLENT"
        color = "green"
     elif compliance_rate >= 0.90:
        status = "GOOD"
        color = "orange"
     elif compliance_rate >= 0.80:
        status = "FAIR"
        color = "yellow"
     else:
        status = "POOR"
        color = "red"
    
     ax.text(0, -1.2, f"Status: {status}", ha='center', fontsize=12, 
            fontweight='bold', color=color)
    
     plt.tight_layout()
    
     # Save figure
     fig_file = self.plots_dir / "compliance_analysis.png"
     fig.savefig(fig_file, dpi=300, bbox_inches='tight')
     plt.close(fig)
    
     logger.info(f"Simple compliance chart saved to {fig_file}")
     return fig_file


if __name__ == "__main__":
    visualizer = CongestionVisualizer()
    
    # Load weather results if available
    weather_file = PROCESSED_DATA_DIR / "weather" / f"rain_elasticity_{ANALYSIS_YEAR}.pkl"
    weather_results = None
    
    if weather_file.exists():
        with open(weather_file, 'rb') as f:
            weather_results = {ANALYSIS_YEAR: pickle.load(f)}
    
    results = visualizer.create_all_visualizations(weather_results)