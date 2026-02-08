"""
Streamlit dashboard for NYC Congestion Pricing Audit
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from pathlib import Path
import pickle
import json
import folium
from streamlit_folium import folium_static
import sys
from typing import Dict, Optional
from datetime import datetime

from config import *

# Page configuration
st.set_page_config(
    page_title="NYC Congestion Pricing Audit Dashboard",
    page_icon="🚕",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Enhanced Custom CSS with 3D effects
st.markdown("""
<style>
    /* Main 3D Gradient Background */
    .stApp {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
    }
    
    /* Main Content Container */
    .main-container {
        background: rgba(255, 255, 255, 0.95);
        backdrop-filter: blur(10px);
        border-radius: 24px;
        padding: 2rem;
        margin: 1rem;
        box-shadow: 
            0 20px 40px rgba(0, 0, 0, 0.1),
            0 1px 3px rgba(0, 0, 0, 0.05),
            inset 0 1px 0 rgba(255, 255, 255, 0.1);
        border: 1px solid rgba(255, 255, 255, 0.2);
    }
    
    .main-header {
        font-size: 3rem;
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        -webkit-background-clip: text;
        text-align: center;
        margin-bottom: 1.5rem;
        font-weight: 900;
        text-shadow: 2px 2px 4px rgba(0, 0, 0, 0.1);
    }
    
    .section-header {
        font-size: 1.8rem;
        background: linear-gradient(135deg, #4CAF50 0%, #2196F3 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin: 2rem 0 1rem 0;
        padding-bottom: 0.5rem;
        border-bottom: 3px solid linear-gradient(135deg, #4CAF50 0%, #2196F3 100%);
        font-weight: 700;
    }
    
    /* Enhanced 3D Metric Cards */
    .metric-card-3d {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 20px;
        border: none;
        color: white;
        box-shadow: 
            0 10px 20px rgba(102, 126, 234, 0.3),
            0 6px 6px rgba(118, 75, 162, 0.2),
            inset 0 1px 0 rgba(255, 255, 255, 0.2);
        transition: all 0.3s ease;
        transform: translateY(0);
        position: relative;
        overflow: hidden;
        margin-bottom: 1.5rem;
    }
    
    .metric-card-3d::before {
        content: '';
        position: absolute;
        top: 0;
        left: 0;
        right: 0;
        height: 4px;
        background: linear-gradient(90deg, #FFD700, #FF6B6B);
    }
    
    .metric-card-3d:hover {
        transform: translateY(-5px);
        box-shadow: 
            0 15px 30px rgba(102, 126, 234, 0.4),
            0 10px 10px rgba(118, 75, 162, 0.3);
    }
    
    /* Enhanced Tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
        background: rgba(255, 255, 255, 0.1);
        backdrop-filter: blur(10px);
        border-radius: 16px;
        padding: 8px;
        margin-bottom: 2rem;
    }
    
    .stTabs [data-baseweb="tab"] {
        height: 60px;
        white-space: pre-wrap;
        background: rgba(255, 255, 255, 0.9);
        border-radius: 12px;
        padding: 15px 25px;
        font-weight: 600;
        color: #333;
        border: 2px solid transparent;
        transition: all 0.3s ease;
    }
    
    .stTabs [data-baseweb="tab"]:hover {
        background: rgba(102, 126, 234, 0.1);
        border: 2px solid rgba(102, 126, 234, 0.3);
    }
    
    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
        color: white !important;
        border: 2px solid white !important;
        box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3);
    }
    
    /* Sidebar Styling */
    .css-1d391kg {
        background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%) !important;
        color: white !important;
    }
    
    /* Button Styling */
    .stButton > button {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%) !important;
        color: white !important;
        border: none !important;
        border-radius: 12px !important;
        padding: 12px 24px !important;
        font-weight: 600 !important;
        transition: all 0.3s ease !important;
        box-shadow: 0 4px 15px rgba(102, 126, 234, 0.3) !important;
    }
    
    .stButton > button:hover {
        transform: translateY(-2px) !important;
        box-shadow: 0 8px 25px rgba(102, 126, 234, 0.4) !important;
    }
    
    /* Custom scrollbar */
    ::-webkit-scrollbar {
        width: 10px;
    }
    
    ::-webkit-scrollbar-track {
        background: rgba(255, 255, 255, 0.1);
        border-radius: 10px;
    }
    
    ::-webkit-scrollbar-thumb {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        border-radius: 10px;
    }
    
    /* Dataframe styling */
    .dataframe {
        border-radius: 12px !important;
        overflow: hidden !important;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.1) !important;
    }
    
    /* Alert boxes */
    .stAlert {
        border-radius: 16px !important;
        border: none !important;
        box-shadow: 0 4px 15px rgba(0, 0, 0, 0.1) !important;
    }
    
    /* Success box */
    .stSuccess {
        background: linear-gradient(135deg, #4CAF50 0%, #2E7D32 100%) !important;
        color: white !important;
    }
    
    /* Warning box */
    .stWarning {
        background: linear-gradient(135deg, #FF9800 0%, #F57C00 100%) !important;
        color: white !important;
    }
    
    /* Error box */
    .stError {
        background: linear-gradient(135deg, #F44336 0%, #D32F2F 100%) !important;
        color: white !important;
    }
    
    /* Info box */
    .stInfo {
        background: linear-gradient(135deg, #2196F3 0%, #1976D2 100%) !important;
        color: white !important;
    }
    
    /* Floating Animation */
    @keyframes float {
        0%, 100% { transform: translateY(0px); }
        50% { transform: translateY(-10px); }
    }
    
    .float-animation {
        animation: float 3s ease-in-out infinite;
    }
    
    /* Glow effect */
    .glow {
        box-shadow: 0 0 20px rgba(102, 126, 234, 0.5);
    }
</style>
""", unsafe_allow_html=True)


class CongestionDashboard:
    """Interactive Streamlit dashboard for congestion pricing audit"""
    
    def __init__(self):
        self.results = self._load_analysis_results()
        self.weather_results = self._load_weather_results()
        
        # Initialize session state for interactivity
        if 'selected_year' not in st.session_state:
            st.session_state.selected_year = ANALYSIS_YEAR
        if 'selected_metric' not in st.session_state:
            st.session_state.selected_metric = 'revenue'
    
    def _load_analysis_results(self) -> Dict:
        """Load analysis results"""
        result_file = AGGREGATED_DATA_DIR / "analysis_results.pkl"
        
        if result_file.exists():
            with open(result_file, 'rb') as f:
                return pickle.load(f)
        else:
            st.warning("Analysis results not found. Please run the pipeline first.")
            return {}
    
    def _load_weather_results(self) -> Dict:
        """Load weather analysis results"""
        weather_file = PROCESSED_DATA_DIR / "weather" / f"rain_elasticity_{ANALYSIS_YEAR}.pkl"
        
        if weather_file.exists():
            with open(weather_file, 'rb') as f:
                return pickle.load(f)
        else:
            return {}
    
    def _create_metrics_row(self):
        """Create top metrics row with 3D cards"""
        st.markdown('<div class="section-header">📊 Key Performance Indicators</div>', unsafe_allow_html=True)
        
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            # Total surcharge revenue
            flow_2025 = self.results.get('traffic_flow_2025', {})
            total_surcharge = 0
            for taxi_type in ['yellow', 'green']:
                if taxi_type in flow_2025:
                    total_surcharge += flow_2025[taxi_type].get('total_surcharge', 0)
            
            st.markdown(f"""
            <div class="metric-card-3d float-animation">
                <div style="font-size: 0.9rem; opacity: 0.9;">💰 Total Surcharge Revenue</div>
                <div style="font-size: 2rem; font-weight: 800; margin: 10px 0;">${total_surcharge:,.0f}</div>
                <div style="font-size: 0.8rem; opacity: 0.8;">Estimated 2025 congestion surcharge</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col2:
            # Volume change
            vol_comp = self.results.get('volume_comparison', {})
            decline_pct = vol_comp.get('decline_pct', 0)
            
            trend_icon = "📈" if decline_pct < 0 else "📉"
            trend_color = "#4CAF50" if decline_pct < 0 else "#F44336"
            
            st.markdown(f"""
            <div class="metric-card-3d float-animation" style="animation-delay: 0.2s;">
                <div style="font-size: 0.9rem; opacity: 0.9;">🚗 Zone Trip Volume Change</div>
                <div style="font-size: 2rem; font-weight: 800; margin: 10px 0; color: {trend_color}">
                    {trend_icon} {decline_pct:+.1f}%
                </div>
                <div style="font-size: 0.8rem; opacity: 0.8;">Q1 2024 vs Q1 2025</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col3:
            # Compliance rate
            compliance_rate = self.results.get('compliance_rate', 1.0)
            compliance_icon = "✅" if compliance_rate >= 0.95 else "⚠️" if compliance_rate >= 0.90 else "❌"
            
            st.markdown(f"""
            <div class="metric-card-3d float-animation" style="animation-delay: 0.4s;">
                <div style="font-size: 0.9rem; opacity: 0.9;">🛡️ Surcharge Compliance</div>
                <div style="font-size: 2rem; font-weight: 800; margin: 10px 0;">
                    {compliance_icon} {compliance_rate:.1%}
                </div>
                <div style="font-size: 0.8rem; opacity: 0.8;">Trips with proper surcharge</div>
            </div>
            """, unsafe_allow_html=True)
        
        with col4:
            # Rain elasticity
            if self.weather_results:
                elasticity = self.weather_results.get('elasticity', 0)
                elasticity_type = self.weather_results.get('elasticity_type', 'Unknown')
                weather_icon = "🌧️" if abs(elasticity) > 0.5 else "⛅"
                
                st.markdown(f"""
                <div class="metric-card-3d float-animation" style="animation-delay: 0.6s;">
                    <div style="font-size: 0.9rem; opacity: 0.9;">{weather_icon} Rain Elasticity</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0;">{elasticity:.3f}</div>
                    <div style="font-size: 0.8rem; opacity: 0.8;">{elasticity_type}</div>
                </div>
                """, unsafe_allow_html=True)
            else:
                st.markdown("""
                <div class="metric-card-3d float-animation" style="animation-delay: 0.6s;">
                    <div style="font-size: 0.9rem; opacity: 0.9;">🌧️ Rain Elasticity</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0;">N/A</div>
                    <div style="font-size: 0.8rem; opacity: 0.8;">Weather data not available</div>
                </div>
                """, unsafe_allow_html=True)
    
    def _create_tab1_border_effect(self):
        """Create Border Effect tab"""
        st.markdown('<div class="section-header">🗺️ Border Effect Analysis</div>', unsafe_allow_html=True)
        
        st.markdown("""
        <div style="background: rgba(102, 126, 234, 0.1); padding: 1.5rem; border-radius: 16px; margin-bottom: 2rem;">
            <h4 style="color: #667eea; margin: 0;">🎯 Hypothesis</h4>
            <p style="margin: 0.5rem 0 0 0;">Are passengers ending trips just outside the zone to avoid the toll?</p>
            <p style="margin: 0.5rem 0 0 0; font-size: 0.9rem; opacity: 0.8;">
            This map shows the percentage change in drop-offs at taxi zones immediately bordering 
            the 60th Street cutoff (congestion zone boundary).
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        # Load and display the border effect map
        map_file = PLOTS_DIR / "border_effect_map.html"
        
        if map_file.exists():
            with open(map_file, 'r') as f:
                html_content = f.read()
            
            # Display map in a 3D container
            st.markdown("""
            <div style="background: white; padding: 1rem; border-radius: 20px; box-shadow: 
                0 20px 40px rgba(0, 0, 0, 0.15),
                inset 0 1px 0 rgba(255, 255, 255, 0.5);
                border: 1px solid rgba(255, 255, 255, 0.3);
                margin-bottom: 2rem;">
            """, unsafe_allow_html=True)
            
            st.components.v1.html(html_content, height=600, scrolling=True)
            
            st.markdown("</div>", unsafe_allow_html=True)
            
            # Add interpretation
            border_effect = self.results.get('border_effect', {})
            percent_changes = border_effect.get('percent_changes', {})
            
            if percent_changes:
                # Calculate statistics
                changes = list(percent_changes.values())
                avg_change = np.mean(changes)
                max_increase = max(changes)
                max_decrease = min(changes)
                
                col1, col2, col3 = st.columns(3)
                
                with col1:
                    st.markdown(f"""
                    <div class="metric-card-3d">
                        <div style="font-size: 0.9rem; opacity: 0.9;">📊 Average Change</div>
                        <div style="font-size: 2rem; font-weight: 800; margin: 10px 0; color: {'#4CAF50' if avg_change < 0 else '#F44336'}">
                            {avg_change:+.1f}%
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                
                with col2:
                    # Find zone with max increase
                    max_zone = max(percent_changes.items(), key=lambda x: x[1])
                    st.markdown(f"""
                    <div class="metric-card-3d">
                        <div style="font-size: 0.9rem; opacity: 0.9;">📈 Max Increase</div>
                        <div style="font-size: 2rem; font-weight: 800; margin: 10px 0; color: #F44336">
                            {max_increase:.1f}%
                        </div>
                        <div style="font-size: 0.8rem; opacity: 0.8;">Zone {max_zone[0]}</div>
                    </div>
                    """, unsafe_allow_html=True)
                
                with col3:
                    # Find zone with max decrease
                    min_zone = min(percent_changes.items(), key=lambda x: x[1])
                    st.markdown(f"""
                    <div class="metric-card-3d">
                        <div style="font-size: 0.9rem; opacity: 0.9;">📉 Max Decrease</div>
                        <div style="font-size: 2rem; font-weight: 800; margin: 10px 0; color: #4CAF50">
                            {max_decrease:+.1f}%
                        </div>
                        <div style="font-size: 0.8rem; opacity: 0.8;">Zone {min_zone[0]}</div>
                    </div>
                    """, unsafe_allow_html=True)
                
                # Interpretation
                if avg_change > 5:
                    st.success("""
                    🚨 **Key Insight:** Significant increase in border zone drop-offs suggests possible toll avoidance behavior.
                    This may indicate passengers are intentionally ending trips just outside the congestion zone to avoid charges.
                    """)
                elif avg_change < -5:
                    st.info("""
                    📉 **Key Insight:** Decrease in border zone drop-offs suggests the toll may not be significantly 
                    influencing drop-off location choices.
                    """)
                else:
                    st.info("""
                    📊 **Key Insight:** Minimal change in border zone drop-offs suggests limited toll avoidance behavior.
                    """)
        else:
            st.warning("⚠️ Border effect map not found. Please run the visualization pipeline.")
    
    def _create_tab2_velocity(self):
        """Create Velocity tab"""
        st.markdown('<div class="section-header">🏎️ Traffic Velocity Analysis</div>', unsafe_allow_html=True)
        
        st.markdown("""
        <div style="background: rgba(255, 107, 107, 0.1); padding: 1.5rem; border-radius: 16px; margin-bottom: 2rem;">
            <h4 style="color: #FF6B6B; margin: 0;">🎯 Hypothesis</h4>
            <p style="margin: 0.5rem 0 0 0;">Did the toll actually speed up traffic within the congestion zone?</p>
            <p style="margin: 0.5rem 0 0 0; font-size: 0.9rem; opacity: 0.8;">
            These heatmaps show average trip speed by hour of day and day of week for Q1 2024 (before toll) 
            and Q1 2025 (after toll implementation).
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown("""
            <div style="text-align: center; margin-bottom: 1rem;">
                <h4 style="color: #667eea;">⏳ Q1 2024 (Before Toll)</h4>
            </div>
            """, unsafe_allow_html=True)
            heatmap_2024 = PLOTS_DIR / "velocity_heatmap_2024.png"
            if heatmap_2024.exists():
                st.image(str(heatmap_2024), use_container_width=True)
            else:
                st.warning("⚠️ 2024 heatmap not found")
        
        with col2:
            st.markdown("""
            <div style="text-align: center; margin-bottom: 1rem;">
                <h4 style="color: #4CAF50;">⚡ Q1 2025 (After Toll)</h4>
            </div>
            """, unsafe_allow_html=True)
            heatmap_2025 = PLOTS_DIR / "velocity_heatmap_2025.png"
            if heatmap_2025.exists():
                st.image(str(heatmap_2025), use_container_width=True)
            else:
                st.warning("⚠️ 2025 heatmap not found")
        
        # Add speed comparison metrics
        velocity_data = self.results.get('velocity_data', {})
        
        if COMPARISON_YEAR in velocity_data and ANALYSIS_YEAR in velocity_data:
            speed_2024 = velocity_data[COMPARISON_YEAR]['speed_mph'].mean()
            speed_2025 = velocity_data[ANALYSIS_YEAR]['speed_mph'].mean()
            speed_change = ((speed_2025 - speed_2024) / speed_2024 * 100) if speed_2024 > 0 else 0
            
            # Create a speed gauge chart
            fig = go.Figure()
            
            # Speed gauge
            fig.add_trace(go.Indicator(
                mode="gauge+number+delta",
                value=speed_2025,
                delta={'reference': speed_2024, 'relative': True},
                domain={'x': [0, 1], 'y': [0, 1]},
                title={'text': "Average Speed (MPH)", 'font': {'size': 24}},
                gauge={
                    'axis': {'range': [0, 30], 'tickwidth': 1, 'tickcolor': "darkblue"},
                    'bar': {'color': "darkblue"},
                    'bgcolor': "white",
                    'borderwidth': 2,
                    'bordercolor': "gray",
                    'steps': [
                        {'range': [0, 10], 'color': 'red'},
                        {'range': [10, 20], 'color': 'yellow'},
                        {'range': [20, 30], 'color': 'green'}
                    ],
                    'threshold': {
                        'line': {'color': "red", 'width': 4},
                        'thickness': 0.75,
                        'value': 25
                    }
                }
            ))
            
            fig.update_layout(
                height=300,
                margin=dict(l=20, r=20, t=50, b=20),
                paper_bgcolor='rgba(0,0,0,0)',
                font={'color': "white", 'family': "Arial"}
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">⏳ 2024 Average</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0;">{speed_2024:.1f} MPH</div>
                </div>
                """, unsafe_allow_html=True)
            
            with col2:
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">⚡ 2025 Average</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0;">{speed_2025:.1f} MPH</div>
                </div>
                """, unsafe_allow_html=True)
            
            with col3:
                change_color = "#4CAF50" if speed_change > 0 else "#F44336"
                change_icon = "📈" if speed_change > 0 else "📉"
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">📊 Speed Change</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0; color: {change_color}">
                        {change_icon} {speed_change:+.1f}%
                    </div>
                </div>
                """, unsafe_allow_html=True)
            
            # Interpretation
            if speed_change > 5:
                st.success("""
                🎉 **Excellent Result!** Significant speed improvement detected after toll implementation.
                The congestion pricing appears to be working effectively to reduce traffic congestion.
                """)
            elif speed_change > 0:
                st.info("""
                👍 **Positive Trend:** Moderate speed improvement detected.
                The toll is having a measurable positive impact on traffic flow.
                """)
            elif speed_change > -5:
                st.warning("""
                ⚠️ **Limited Impact:** Minimal change in traffic speed observed.
                The toll may need adjustment or other measures may be required.
                """)
            else:
                st.error("""
                ❌ **Concerning Result:** Decrease in traffic speed observed.
                This may indicate unintended consequences of the congestion pricing scheme.
                """)
        else:
            st.warning("⚠️ Velocity data not available for comparison.")
    
    def _create_tab3_economics(self):
        """Create Economics tab"""
        st.markdown('<div class="section-header">💵 Economic Impact Analysis</div>', unsafe_allow_html=True)
        
        st.markdown("""
        <div style="background: rgba(255, 215, 0, 0.1); padding: 1.5rem; border-radius: 16px; margin-bottom: 2rem;">
            <h4 style="color: #FFD700; margin: 0;">🎯 Hypothesis</h4>
            <p style="margin: 0.5rem 0 0 0;">Higher tolls reduce the disposable income passengers leave for drivers</p>
            <p style="margin: 0.5rem 0 0 0; font-size: 0.9rem; opacity: 0.8;">
            This analysis examines the relationship between congestion surcharges and tip percentages.
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Display tip analysis chart
            tip_chart = PLOTS_DIR / "tip_analysis.png"
            if tip_chart.exists():
                st.image(str(tip_chart), use_container_width=True)
            else:
                st.warning("⚠️ Tip analysis chart not found")
        
        with col2:
            # Add metrics and interpretation
            tip_data = self.results.get('tip_analysis', pd.DataFrame())
            
            if not tip_data.empty:
                correlation = tip_data['avg_surcharge'].corr(tip_data['avg_tip_pct'])
                avg_tip = tip_data['avg_tip_pct'].mean()
                avg_surcharge = tip_data['avg_surcharge'].mean()
                
                # Correlation gauge
                fig = go.Figure()
                
                fig.add_trace(go.Indicator(
                    mode="gauge+number",
                    value=correlation,
                    domain={'x': [0, 1], 'y': [0, 1]},
                    title={'text': "Correlation Coefficient", 'font': {'size': 20}},
                    gauge={
                        'axis': {'range': [-1, 1], 'tickwidth': 1},
                        'bar': {'color': "darkblue"},
                        'steps': [
                            {'range': [-1, -0.5], 'color': "red"},
                            {'range': [-0.5, 0], 'color': "orange"},
                            {'range': [0, 0.5], 'color': "yellow"},
                            {'range': [0.5, 1], 'color': "green"}
                        ],
                        'threshold': {
                            'line': {'color': "black", 'width': 4},
                            'thickness': 0.75,
                            'value': correlation
                        }
                    }
                ))
                
                fig.update_layout(
                    height=300,
                    margin=dict(l=20, r=20, t=50, b=20),
                    paper_bgcolor='rgba(0,0,0,0)'
                )
                
                st.plotly_chart(fig, use_container_width=True)
            
            col1, col2, col3 = st.columns(3)
            
            with col1:
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">📊 Correlation</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0;">{correlation:.3f}</div>
                </div>
                """, unsafe_allow_html=True)
            
            with col2:
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">💰 Avg Tip %</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0;">{avg_tip:.1f}%</div>
                </div>
                """, unsafe_allow_html=True)
            
            with col3:
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">💳 Avg Surcharge</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0;">${avg_surcharge:.2f}</div>
                </div>
                """, unsafe_allow_html=True)
            
            # Interpretation
            if correlation < -0.3:
                st.error("""
                ❌ **Strong Crowding Out Effect Detected!**
                Higher surcharges are significantly associated with lower tip percentages. 
                This suggests passengers may be reducing tips to compensate for toll costs.
                This could negatively impact driver earnings.
                """)
            elif correlation < -0.1:
                st.warning("""
                ⚠️ **Moderate Crowding Out Effect**
                Some evidence that higher surcharges are associated with lower tips.
                Monitor driver compensation trends closely.
                """)
            elif correlation < 0.1:
                st.info("""
                📊 **No Significant Effect Detected**
                Little to no relationship between surcharges and tips detected.
                The toll does not appear to be affecting tipping behavior.
                """)
            else:
                st.success("""
                ✅ **Positive Relationship Found!**
                Higher surcharges are associated with higher tips, contrary to crowding out hypothesis.
                This suggests the toll may not be impacting disposable income negatively.
                """)
        
        # Revenue analysis
        st.markdown("""
        <div style="margin-top: 3rem;">
            <h4 style="color: #FFD700;">💰 Revenue Analysis</h4>
        </div>
        """, unsafe_allow_html=True)
        
        revenue_chart = PLOTS_DIR / "revenue_analysis.png"
        if revenue_chart.exists():
            st.image(str(revenue_chart), use_container_width=True)
        else:
            st.warning("⚠️ Revenue analysis chart not found")
        
        # Add revenue metrics
        flow_2025 = self.results.get('traffic_flow_2025', {})
        
        if flow_2025:
            total_revenue = 0
            total_surcharge = 0
            
            for taxi_type in ['yellow', 'green']:
                if taxi_type in flow_2025:
                    total_revenue += flow_2025[taxi_type].get('total_revenue', 0)
                    total_surcharge += flow_2025[taxi_type].get('total_surcharge', 0)
            
            col1, col2 = st.columns(2)
            
            with col1:
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">💰 Total 2025 Revenue</div>
                    <div style="font-size: 2.5rem; font-weight: 800; margin: 10px 0; color: #4CAF50">
                        ${total_revenue:,.0f}
                    </div>
                </div>
                """, unsafe_allow_html=True)
            
            with col2:
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">💳 Total 2025 Surcharge</div>
                    <div style="font-size: 2.5rem; font-weight: 800; margin: 10px 0; color: #FF6B6B">
                        ${total_surcharge:,.0f}
                    </div>
                </div>
                """, unsafe_allow_html=True)
    
    def _create_tab4_weather(self):
        """Create Weather tab"""
        st.markdown('<div class="section-header">🌧️ Weather Impact Analysis</div>', unsafe_allow_html=True)
        
        st.markdown("""
        <div style="background: rgba(33, 150, 243, 0.1); padding: 1.5rem; border-radius: 16px; margin-bottom: 2rem;">
            <h4 style="color: #2196F3; margin: 0;">📈 Rain Elasticity Analysis</h4>
            <p style="margin: 0.5rem 0 0 0; font-size: 0.9rem; opacity: 0.8;">
            <strong>Formula:</strong> Rain Elasticity = (% change in trips) / (% change in precipitation)
            </p>
            <p style="margin: 0.5rem 0 0 0; font-size: 0.9rem; opacity: 0.8;">
            How does precipitation affect taxi demand, and has this relationship changed with congestion pricing?
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        col1, col2 = st.columns([2, 1])
        
        with col1:
            # Display rain elasticity chart
            rain_chart = PLOTS_DIR / "rain_elasticity_scatter.png"
            if rain_chart.exists():
                st.image(str(rain_chart), use_container_width=True)
            else:
                st.warning("⚠️ Rain elasticity chart not found")
        
        with col2:
            # Weather metrics in cards
            if self.weather_results:
                elasticity = self.weather_results.get('elasticity', 0)
                elasticity_type = self.weather_results.get('elasticity_type', 'Unknown')
                correlation = self.weather_results.get('correlation', 0)
                r_squared = self.weather_results.get('r_squared', 0)
                wettest_month = self.weather_results.get('wettest_month_name', 'Unknown')
                
                # Elasticity gauge
                fig = go.Figure()
                
                fig.add_trace(go.Indicator(
                    mode="gauge+number",
                    value=abs(elasticity),
                    domain={'x': [0, 1], 'y': [0, 1]},
                    title={'text': "Elasticity Magnitude", 'font': {'size': 20}},
                    gauge={
                        'axis': {'range': [0, 2], 'tickwidth': 1},
                        'bar': {'color': "darkblue"},
                        'steps': [
                            {'range': [0, 0.5], 'color': "green"},
                            {'range': [0.5, 1], 'color': "yellow"},
                            {'range': [1, 1.5], 'color': "orange"},
                            {'range': [1.5, 2], 'color': "red"}
                        ],
                        'threshold': {
                            'line': {'color': "black", 'width': 4},
                            'thickness': 0.75,
                            'value': abs(elasticity)
                        }
                    }
                ))
                
                fig.update_layout(
                    height=300,
                    margin=dict(l=20, r=20, t=50, b=20),
                    paper_bgcolor='rgba(0,0,0,0)'
                )
                
                st.plotly_chart(fig, use_container_width=True)
            
            # Metric cards
            st.markdown(f"""
            <div class="metric-card-3d" style="margin-bottom: 1rem;">
                <div style="font-size: 0.9rem; opacity: 0.9;">📊 Elasticity Value</div>
                <div style="font-size: 1.8rem; font-weight: 800; margin: 10px 0;">{elasticity:.3f}</div>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown(f"""
            <div class="metric-card-3d" style="margin-bottom: 1rem;">
                <div style="font-size: 0.9rem; opacity: 0.9;">📈 Correlation</div>
                <div style="font-size: 1.8rem; font-weight: 800; margin: 10px 0;">{correlation:.3f}</div>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown(f"""
            <div class="metric-card-3d" style="margin-bottom: 1rem;">
                <div style="font-size: 0.9rem; opacity: 0.9;">💧 Wettest Month</div>
                <div style="font-size: 1.8rem; font-weight: 800; margin: 10px 0;">{wettest_month}</div>
            </div>
            """, unsafe_allow_html=True)
        
        # Interpretation section
        if self.weather_results:
            elasticity = self.weather_results.get('elasticity', 0)
            
            st.markdown("""
            <div style="margin-top: 3rem;">
                <h4 style="color: #2196F3;">📋 Interpretation</h4>
            </div>
            """, unsafe_allow_html=True)
            
            if abs(elasticity) > 1.5:
                st.error(f"""
                🌧️ **Highly Elastic Demand** (|{elasticity:.3f}| > 1.5)
                - Taxi demand is **very sensitive** to rain
                - A 1% increase in precipitation leads to a **{abs(elasticity):.1f}%** change in trips
                - **Recommendation:** Consider dynamic pricing during inclement weather
                - Potential for surge pricing during rainy periods
                """)
            elif abs(elasticity) > 1.0:
                st.warning(f"""
                🌧️ **Elastic Demand** (1.0 < |{elasticity:.3f}| < 1.5)
                - Taxi demand shows **significant sensitivity** to rain
                - A 1% increase in precipitation leads to a **{abs(elasticity):.1f}%** change in trips
                - **Recommendation:** Monitor weather impact on congestion patterns
                - Weather significantly affects ridership decisions
                """)
            elif abs(elasticity) > 0.5:
                st.info(f"""
                ☁️ **Moderately Elastic Demand** (0.5 < |{elasticity:.3f}| < 1.0)
                - Taxi demand shows **moderate sensitivity** to rain
                - A 1% increase in precipitation leads to a **{abs(elasticity):.1f}%** change in trips
                - Weather affects ridership but not dramatically
                - Standard pricing may be sufficient
                """)
            else:
                st.success(f"""
                ⛅ **Inelastic Demand** (|{elasticity:.3f}| < 0.5)
                - Taxi demand is **relatively insensitive** to rain
                - A 1% increase in precipitation leads to a **{abs(elasticity):.1f}%** change in trips
                - **Great news!** Weather has minimal impact on congestion pricing effectiveness
                - Consistent demand patterns regardless of weather
                """)
            
            # Additional weather data
            if 'combined_data' in self.weather_results:
                weather_df = self.weather_results['combined_data']
                
                st.markdown("""
                <div style="margin-top: 3rem;">
                    <h4 style="color: #2196F3;">📊 Weather Data Summary</h4>
                </div>
                """, unsafe_allow_html=True)
                
                col1, col2, col3, col4 = st.columns(4)
                
                with col1:
                    st.markdown(f"""
                    <div class="metric-card-3d">
                        <div style="font-size: 0.9rem; opacity: 0.9;">💧 Mean Daily Precipitation</div>
                        <div style="font-size: 1.5rem; font-weight: 800; margin: 10px 0;">
                            {weather_df['precipitation_mm'].mean():.1f} mm
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                
                with col2:
                    st.markdown(f"""
                    <div class="metric-card-3d">
                        <div style="font-size: 0.9rem; opacity: 0.9;">🌊 Max Daily Precipitation</div>
                        <div style="font-size: 1.5rem; font-weight: 800; margin: 10px 0;">
                            {weather_df['precipitation_mm'].max():.1f} mm
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                
                with col3:
                    st.markdown(f"""
                    <div class="metric-card-3d">
                        <div style="font-size: 0.9rem; opacity: 0.9;">🚗 Mean Daily Trips</div>
                        <div style="font-size: 1.5rem; font-weight: 800; margin: 10px 0;">
                            {weather_df['trip_count'].mean():,.0f}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                
                with col4:
                    st.markdown(f"""
                    <div class="metric-card-3d">
                        <div style="font-size: 0.9rem; opacity: 0.9;">📊 Max Daily Trips</div>
                        <div style="font-size: 1.5rem; font-weight: 800; margin: 10px 0;">
                            {weather_df['trip_count'].max():,.0f}
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
        else:
            st.warning("⚠️ Weather analysis results not available.")
    
    def _create_tab5_audit(self):
        """Create Audit tab"""
        st.markdown('<div class="section-header">🔍 Compliance & Fraud Audit</div>', unsafe_allow_html=True)
        
        st.markdown("""
        <div style="background: rgba(244, 67, 54, 0.1); padding: 1.5rem; border-radius: 16px; margin-bottom: 2rem;">
            <h4 style="color: #F44336; margin: 0;">🎯 Analysis Goal</h4>
            <p style="margin: 0.5rem 0 0 0;">Is the congestion pricing system watertight against leakage and fraud?</p>
            <p style="margin: 0.5rem 0 0 0; font-size: 0.9rem; opacity: 0.8;">
            This section examines surcharge compliance rates and detects suspicious trip patterns.
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        col1, col2 = st.columns(2)
        
        with col1:
            # Compliance analysis
            st.markdown("""
            <div style="text-align: center; margin-bottom: 1rem;">
                <h4 style="color: #4CAF50;">🛡️ Surcharge Compliance Analysis</h4>
            </div>
            """, unsafe_allow_html=True)
            
            compliance_rate = self.results.get('compliance_rate', 1.0)
            top_leakage = self.results.get('top_leakage', pd.DataFrame())
            
            # Create compliance gauge
            fig = go.Figure()
            
            fig.add_trace(go.Indicator(
                mode="gauge+number",
                value=compliance_rate * 100,
                domain={'x': [0, 1], 'y': [0, 1]},
                title={'text': "Compliance Rate (%)", 'font': {'size': 24}},
                gauge={
                    'axis': {'range': [0, 100], 'tickwidth': 1},
                    'bar': {'color': "darkblue"},
                    'steps': [
                        {'range': [0, 90], 'color': "red"},
                        {'range': [90, 95], 'color': "orange"},
                        {'range': [95, 98], 'color': "yellow"},
                        {'range': [98, 100], 'color': "green"}
                    ],
                    'threshold': {
                        'line': {'color': "black", 'width': 4},
                        'thickness': 0.75,
                        'value': compliance_rate * 100
                    }
                }
            ))
            
            fig.update_layout(
                height=300,
                margin=dict(l=20, r=20, t=50, b=20),
                paper_bgcolor='rgba(0,0,0,0)'
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Compliance interpretation
            if compliance_rate >= 0.98:
                st.success("""
                ✅ **Excellent Compliance**
                - System is working effectively
                - Minimal revenue leakage
                - High enforcement effectiveness
                """)
            elif compliance_rate >= 0.95:
                st.info("""
                👍 **Good Compliance**
                - System is working well
                - Minor improvements possible
                - Continue current monitoring
                """)
            elif compliance_rate >= 0.90:
                st.warning("""
                ⚠️ **Moderate Compliance**
                - Some revenue leakage detected
                - Enhanced monitoring recommended
                - Consider enforcement adjustments
                """)
            else:
                st.error("""
                ❌ **Low Compliance**
                - Significant revenue leakage
                - Immediate investigation needed
                - System may require redesign
                """)
        
        with col2:
            # Leakage locations
            st.markdown("""
            <div style="text-align: center; margin-bottom: 1rem;">
                <h4 style="color: #FF9800;">📍 Top Leakage Locations</h4>
            </div>
            """, unsafe_allow_html=True)
            
            if not top_leakage.empty:
                # Convert to display format
                display_df = top_leakage.copy()
                
                # Handle column name variations
                if 'missing_rate' in display_df.columns:
                    display_df['Missing Rate'] = (display_df['missing_rate'] * 100).round(1)
                elif 'rate' in display_df.columns:
                    display_df['Missing Rate'] = (display_df['rate'] * 100).round(1)
                
                if 'total_trips' in display_df.columns:
                    display_df['Total Trips'] = display_df['total_trips']
                
                # Reset index if needed
                if 'LocationID' not in display_df.columns:
                    display_df['LocationID'] = display_df.index
                
                # Select relevant columns
                relevant_cols = ['LocationID', 'Missing Rate']
                if 'Total Trips' in display_df.columns:
                    relevant_cols.append('Total Trips')
                
                # Display as styled dataframe
                st.dataframe(
                    display_df[relevant_cols].head(5),
                    hide_index=True,
                    use_container_width=True
                )
                
                # Create bar chart for visualization
                if len(display_df) > 0:
                    fig = px.bar(
                        display_df.head(5),
                        x='LocationID',
                        y='Missing Rate',
                        title='Top Leakage Zones',
                        labels={'LocationID': 'Zone ID', 'Missing Rate': 'Missing Rate (%)'},
                        color='Missing Rate',
                        color_continuous_scale='reds'
                    )
                    fig.update_layout(height=300)
                    st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("📊 No significant leakage patterns detected")
        
        # Ghost trip analysis
        st.markdown("""
        <div style="margin-top: 3rem;">
            <h4 style="color: #9C27B0;">👻 Ghost Trip Detection</h4>
        </div>
        """, unsafe_allow_html=True)
        
        suspicious_vendors = self.results.get('suspicious_vendors', pd.DataFrame())
        
        if not suspicious_vendors.empty:
            col1, col2 = st.columns([2, 1])
            
            with col1:
                # Create bar chart
                fig = px.bar(
                    suspicious_vendors.head(10),
                    x='VendorID',
                    y='ghost_count',
                    title='Ghost Trips by Vendor',
                    labels={'VendorID': 'Vendor ID', 'ghost_count': 'Ghost Trip Count'},
                    color='ghost_count',
                    color_continuous_scale='reds'
                )
                fig.update_layout(height=400)
                st.plotly_chart(fig, use_container_width=True)
            
            with col2:
                # Summary statistics
                total_ghosts = suspicious_vendors['ghost_count'].sum()
                avg_ghosts = suspicious_vendors['ghost_count'].mean()
                top_vendor = suspicious_vendors.iloc[0]['VendorID'] if len(suspicious_vendors) > 0 else "N/A"
                
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">👻 Total Ghost Trips</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0; color: #F44336">
                        {total_ghosts:,}
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">📊 Avg per Vendor</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0;">
                        {avg_ghosts:.1f}
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">🏆 Top Vendor</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0;">
                        {top_vendor}
                    </div>
                </div>
                """, unsafe_allow_html=True)
            
            st.info("""
            👻 **Ghost Trip Types Detected:**
            1. **🚀 Impossible Physics:** Average speed > 65 MPH
            2. **🌀 Teleporter:** Trip time < 1 minute but fare > $20
            3. **🛑 Stationary Ride:** Trip distance = 0 but fare > $0
            4. **📱 GPS Spoofing:** Location inconsistencies
            5. **💳 Fare Manipulation:** Unusual fare patterns
            """)
        else:
            st.success("""
            ✅ **No Suspicious Vendors Detected**
            - System appears secure against fraud
            - All vendors showing legitimate trip patterns
            - Continue regular monitoring
            """)
    
    def _create_tab6_summary(self):
        """Create Summary tab"""
        st.markdown('<div class="section-header">📊 Executive Summary</div>', unsafe_allow_html=True)
        
        # Load and display executive summary
        exec_file = REPORT_DIR / "executive_summary.md"
        
        if exec_file.exists():
            with open(exec_file, 'r') as f:
                exec_summary = f.read()
            
            # Display with proper formatting
            st.markdown(exec_summary)
        else:
            # Generate summary from results
            st.markdown("""
            <div style="background: linear-gradient(135deg, rgba(102, 126, 234, 0.1), rgba(118, 75, 162, 0.1)); 
                        padding: 2rem; border-radius: 20px; margin-bottom: 2rem;">
                <h3 style="color: #667eea; margin-bottom: 1.5rem;">🎯 Key Findings Summary</h3>
            """, unsafe_allow_html=True)
            
            # Effectiveness
            col1, col2, col3 = st.columns(3)
            
            with col1:
                flow_2025 = self.results.get('traffic_flow_2025', {})
                total_surcharge = 0
                for taxi_type in ['yellow', 'green']:
                    if taxi_type in flow_2025:
                        total_surcharge += flow_2025[taxi_type].get('total_surcharge', 0)
                
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">💰 Surcharge Revenue</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0; color: #4CAF50">
                        ${total_surcharge:,.0f}
                    </div>
                    <div style="font-size: 0.8rem; opacity: 0.8;">Total 2025 revenue</div>
                </div>
                """, unsafe_allow_html=True)
            
            with col2:
                vol_comp = self.results.get('volume_comparison', {})
                decline_pct = vol_comp.get('decline_pct', 0)
                
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">📉 Volume Change</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0; color: {'#4CAF50' if decline_pct < 0 else '#F44336'}">
                        {decline_pct:+.1f}%
                    </div>
                    <div style="font-size: 0.8rem; opacity: 0.8;">Q1 2024 vs 2025</div>
                </div>
                """, unsafe_allow_html=True)
            
            with col3:
                compliance_rate = self.results.get('compliance_rate', 1.0)
                
                st.markdown(f"""
                <div class="metric-card-3d">
                    <div style="font-size: 0.9rem; opacity: 0.9;">🛡️ Compliance Rate</div>
                    <div style="font-size: 2rem; font-weight: 800; margin: 10px 0; color: {'#4CAF50' if compliance_rate >= 0.95 else '#FF9800' if compliance_rate >= 0.90 else '#F44336'}">
                        {compliance_rate:.1%}
                    </div>
                    <div style="font-size: 0.8rem; opacity: 0.8;">System effectiveness</div>
                </div>
                """, unsafe_allow_html=True)
            
            st.markdown("</div>", unsafe_allow_html=True)
        
        # Download links in cards
        st.markdown('<div class="section-header">📥 Download Reports</div>', unsafe_allow_html=True)
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            pdf_file = REPORT_DIR / "audit_report.pdf"
            if pdf_file.exists():
                with open(pdf_file, "rb") as file:
                    btn = st.download_button(
                        label="📄 Download Full PDF Report",
                        data=file,
                        file_name="nyc_congestion_audit_report.pdf",
                        mime="application/pdf",
                        use_container_width=True
                    )
            else:
                st.info("📄 PDF report not available")
        
        with col2:
            exec_file = REPORT_DIR / "executive_summary.md"
            if exec_file.exists():
                with open(exec_file, "r") as file:
                    btn = st.download_button(
                        label="📋 Download Executive Summary",
                        data=file.read(),
                        file_name="executive_summary.md",
                        mime="text/markdown",
                        use_container_width=True
                    )
            else:
                st.info("📋 Executive summary not available")
        
        with col3:
            st.link_button(
                label="🌐 View GitHub Repository",
                url="https://github.com/yourusername/nyc-congestion-audit",
                use_container_width=True
            )
    
    def run(self):
        """Run the Streamlit dashboard"""
        # Main container with 3D effect
        st.markdown('<div class="main-container">', unsafe_allow_html=True)
        
        # Header with floating animation
        st.markdown("""
        <div style="text-align: center; margin-bottom: 2rem;">
            <h1 class="main-header">🚕 NYC Congestion Pricing Audit 2025</h1>
            <p style="font-size: 1.2rem;color: white;  margin-top: 0.5rem;">
            A Comprehensive Analysis of Manhattan Congestion Relief Zone Toll Impact
            </p>
            <div style="display: flex; justify-content: center; gap: 1rem; margin-top: 1rem; opacity: 0.8;">
                <span>📊 Data Analysis</span> • <span>🗺️ Spatial Mapping</span> • <span>💰 Economic Impact</span> • <span>🔍 Fraud Detection</span>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        # Metrics row
        self._create_metrics_row()
        
        # Create tabs with custom styling
        tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
            "🗺️ Border Effect", 
            "🏎️ Traffic Velocity", 
            "💵 Economic Impact",
            "🌧️ Weather Analysis",
            "🔍 Compliance Audit",
            "📊 Executive Summary"
        ])
        
        with tab1:
            self._create_tab1_border_effect()
        
        with tab2:
            self._create_tab2_velocity()
        
        with tab3:
            self._create_tab3_economics()
        
        with tab4:
            self._create_tab4_weather()
        
        with tab5:
            self._create_tab5_audit()
        
        with tab6:
            self._create_tab6_summary()
        
        st.markdown('</div>', unsafe_allow_html=True)
        
        # Enhanced sidebar
        with st.sidebar:
            st.markdown("""
            <div style="text-align: center; margin-bottom: 2rem;">
                <h2 style="color: black; margin: 0;">🎮 Dashboard Controls</h2>
                <p style="color: black; margin: 0.5rem 0 0 0;">
                Interactive Analysis Panel
                </p>
            </div>
            """, unsafe_allow_html=True)
            
            # Year selection with custom styling
            st.markdown("### 📅 Analysis Year")
            year = st.select_slider(
                "",
                options=[2024, 2025],
                value=ANALYSIS_YEAR,
                help="Select the primary year for analysis"
            )
            
            st.markdown("---")
            
            # Metric selection
            st.markdown("### 📊 Primary Metric")
            metric = st.radio(
                "",
                ["💰 Revenue", "🚗 Volume", "⚡ Speed", "🛡️ Compliance", "🌧️ Elasticity"],
                index=0,
                help="Select the primary metric to focus on"
            )
            
            st.markdown("---")
            
            # Data information in cards
            st.markdown("### 📈 Data Information")
            
            flow_2025 = self.results.get('traffic_flow_2025', {})
            total_trips = 0
            for taxi_type in ['yellow', 'green']:
                if taxi_type in flow_2025:
                    total_trips += flow_2025[taxi_type].get('total_trips', 0)
            
            st.markdown(f"""
            <div style="background: rgba(255, 255, 255, 0.1); padding: 1rem; border-radius: 12px; margin-bottom: 1rem;">
                <div style="font-size: 0.9rem; opacity: 0.8;">🚕 Total 2025 Trips Analyzed</div>
                <div style="font-size: 1.5rem; font-weight: 800; color: white;">
                    {total_trips:,}
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            # Last updated
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M")
            st.markdown(f"""
            <div style="background: rgba(255, 255, 255, 0.1); padding: 1rem; border-radius: 12px; margin-bottom: 1rem;">
                <div style="font-size: 0.9rem; opacity: 0.8;">🕐 Last Updated</div>
                <div style="font-size: 1.2rem; font-weight: 600; color: white;">
                    {current_time}
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown("---")
            
            # Pipeline controls
            st.markdown("### ⚙️ Pipeline Controls")
            
            col1, col2 = st.columns(2)
            
            with col1:
                if st.button("🔄 Refresh", use_container_width=True):
                    st.rerun()
            
            with col2:
                if st.button("🚀 Run Analysis", use_container_width=True):
                    st.info("Running analysis pipeline...")
                    st.rerun()
            
            st.markdown("---")
            
            # Documentation
            st.markdown("### 📚 Documentation")
            
            st.markdown("""
            <div style="background: rgba(255, 255, 255, 0.1); padding: 1rem; border-radius: 12px;">
                <div style="font-size: 0.9rem; color: white; opacity: 0.9;">
                    <strong>📊 Methodology:</strong><br>
                    • NYC TLC Trip Records<br>
                    • Jan 5 - Dec 31, 2025<br>
                    • Python, Dask, Streamlit<br><br>
                    
                    <strong>🎯 Questions:</strong><br>
                    1. <strong>Did it work?</strong> Traffic flow & revenue<br>
                    2. <strong>Is it fair?</strong> Driver tips & economics<br>
                    3. <strong>Is it watertight?</strong> Leakage & fraud detection
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown("---")
            
            # Contact information
            st.markdown("### 📧 Contact")
            st.markdown("""
            <div style="background: rgba(255, 255, 255, 0.1); padding: 1rem; border-radius: 12px;">
                <div style="font-size: 0.9rem; color: white;">
                    📧 data-team@transport-consultancy.com<br>
                    🔒 Confidential - For Client Use Only
                </div>
            </div>
            """, unsafe_allow_html=True)


def main():
    """Main function to run the dashboard"""
    try:
        dashboard = CongestionDashboard()
        dashboard.run()
    except Exception as e:
        st.error(f"""
        <div style="background: rgba(244, 67, 54, 0.1); padding: 2rem; border-radius: 16px; margin: 2rem 0;">
            <h3 style="color: #F44336;">❌ Error Loading Dashboard</h3>
            <p style="color: #666;">{str(e)}</p>
            <p style="color: #666; margin-top: 1rem;">
            Please ensure you have run the analysis pipeline first.
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        # Show setup instructions
        with st.expander("⚙️ Setup Instructions", expanded=True):
            st.markdown("""
            ### 🚀 Quick Start Guide
            
            1. **Install Dependencies:**
            ```bash
            pip install -r requirements.txt
            ```
            
            2. **Run Analysis Pipeline:**
            ```bash
            python pipeline.py
            ```
            
            3. **Start Dashboard:**
            ```bash
            streamlit run streamlit_app.py
            ```
            
            4. **Access Dashboard:**
            Open your browser and navigate to:
            ```
            http://localhost:8501
            ```
            
            ### 📁 Required Files
            
            After running the pipeline, ensure these files exist:
            - `data/aggregated/analysis_results.pkl`
            - `outputs/plots/*` (various charts)
            - `outputs/report/*` (report files)
            
            ### 🆘 Need Help?
            
            Check the log file for detailed error messages:
            ```
            audit_pipeline.log
            ```
            """)
        
        # Add troubleshooting section
        with st.expander("🔧 Troubleshooting"):
            st.markdown("""
            ### Common Issues & Solutions
            
            **1. Missing Analysis Results:**
            ```bash
            # Clean and re-run pipeline
            python cleanup_all.py
            python pipeline.py
            ```
            
            **2. Missing Dependencies:**
            ```bash
            # Install all required packages
            pip install streamlit pandas numpy plotly folium dask
            ```
            
            **3. Permission Issues:**
            ```bash
            # Check file permissions
            chmod +x *.py
            ```
            
            **4. Memory Issues:**
            ```bash
            # Run with limited memory
            python pipeline.py --memory-limit 4GB
            ```
            """)


if __name__ == "__main__":
    main()