"""
Settings & System Administration view for DHARMA-X.

Hosts Demo Mode controls, global auto-refresh frequencies, map display templates,
and hidden developer diagnostics telemetry.
"""

import streamlit as st
import time
import os
import psutil
from datetime import datetime, timezone
from utils.helpers import render_page_header
from database.mongodb import check_health
from ai.gemini_advisor import get_gemini_api_key

# Page config
st.set_page_config(layout="wide", page_title="DHARMA-X Settings")

# 1. Title
render_page_header(
    title="System Settings & Administration",
    subtitle="Configure platform variables, trigger demonstration modes, and monitor cluster diagnostics."
)

# 2. Settings Grid
col_settings_left, col_settings_right = st.columns(2)

with col_settings_left:
    st.markdown("### ⚙️ PLATFORM CONFIGURATION")
    
    # Auto-refresh setting placeholder (stored in session state)
    current_refresh = st.session_state.get("global_refresh_select", "Manual Refresh")
    refresh_idx = ["Manual Refresh", "30 sec", "1 min", "5 min"].index(current_refresh) if current_refresh in ["Manual Refresh", "30 sec", "1 min", "5 min"] else 0
    new_refresh = st.selectbox(
        "Global Dashboard Auto-Refresh Schedule",
        options=["Manual Refresh", "30 sec", "1 min", "5 min"],
        index=refresh_idx
    )
    st.session_state.global_refresh_select = new_refresh
    
    # Map styles preference
    map_style = st.selectbox(
        "Default Folium Map Theme",
        options=["OpenStreetMap Standard", "CartoDB Positron", "CartoDB Dark Matter"]
    )
    st.session_state.map_style_pref = map_style
    
    # Theme Preference (Light/Dark toggle representation)
    theme_pref = st.radio(
        "Global UI Theme Template",
        options=["Classic White & Gold Accent Theme (Default)", "High-Contrast Executive Dark Mode"],
        index=0
    )
    st.session_state.theme_pref = theme_pref
    
    st.success("Preferences synchronized. Changes apply on next page reload.")

with col_settings_right:
    st.markdown("### 🕹️ DEMONSTRATION WORKSPACE")
    st.markdown(
        "Enable **Hackathon Mode** or **Demo Mode** to populate the system with a realistic city-wide emergency scenario. "
        "This bypasses MongoDB writes and provides instant showcases of incident maps, network cascade loops, "
        "KPI metrics, and strategic advisor outcomes."
    )
    
    # Initialize session state toggles if missing
    if "demo_mode" not in st.session_state:
        st.session_state.demo_mode = False
    if "hackathon_mode" not in st.session_state:
        st.session_state.hackathon_mode = False
        
    hackathon_toggle = st.checkbox(
        "🚀 ACTIVATE GUIDED HACKATHON TOUR MODE",
        value=st.session_state.hackathon_mode,
        key="hackathon_mode_checkbox"
    )
    
    if hackathon_toggle != st.session_state.hackathon_mode:
        st.session_state.hackathon_mode = hackathon_toggle
        st.session_state.demo_mode = hackathon_toggle  # Hackathon Mode auto-forces Demo Mode data
        st.toast(
            "Hackathon Tour Mode ACTIVATED." if hackathon_toggle else "Hackathon Tour Mode DEACTIVATED.",
            icon="🚀"
        )
        time.sleep(0.5)
        st.rerun()
        
    demo_toggle = st.checkbox(
        "🕹️ ACTIVATE STANDARD DEMONSTRATION MODE",
        value=st.session_state.demo_mode,
        key="demo_mode_checkbox"
    )
    
    if demo_toggle != st.session_state.demo_mode:
        st.session_state.demo_mode = demo_toggle
        if not demo_toggle:
            st.session_state.hackathon_mode = False  # Deactivating demo mode also disables hackathon tour
        st.toast(
            "Demo Mode ACTIVATED." if demo_toggle else "Demo Mode DEACTIVATED. Reconnecting to MongoDB.",
            icon="🕹️"
        )
        time.sleep(0.5)
        st.rerun()

    if st.session_state.demo_mode:
        st.warning(
            "⚠️ DEMO SCENARIO ACTIVE: Platform is currently showing simulated crisis telemetry. "
            "To view your live database, disable the toggles above."
        )
    else:
        st.info("ℹ️ LIVE REPOSITORY ACTIVE: Platform is querying your MongoDB Atlas database clusters.")

st.markdown("<br><hr>", unsafe_allow_html=True)

# 3. Hidden Developer Diagnostics Panel (Section 13)
with st.expander("🛠️ DEVELOPER DIAGNOSTIC PANEL (DEBUGGING ONLY)", expanded=False):
    st.markdown("##### 🩺 System Telemetry & Cluster Performance Logs")
    
    # Calculate telemetry variables
    start_time = time.time()
    db_status = check_health()
    db_resp = round((time.time() - start_time) * 1000.0, 1)
    
    gemini_key = get_gemini_api_key()
    gemini_status = "ACTIVE" if gemini_key else "LOCAL ADVISOR FALLBACK (NO API KEY DETECTED)"
    
    # System RAM/Process telemetry
    process = psutil.Process(os.getpid())
    memory_mb = round(process.memory_info().rss / (1024 * 1024), 2)
    
    col_tele1, col_tele2, col_tele3 = st.columns(3)
    
    with col_tele1:
        st.metric("MongoDB Cluster Connection", "ONLINE" if db_status["Connected"] else "OFFLINE")
        st.metric("Database Ping Response", f"{db_resp} ms")
        
    with col_tele2:
        st.metric("Gemini API Pipeline", gemini_status)
        st.metric("Application Memory Footprint", f"{memory_mb} MB")
        
    with col_tele3:
        st.metric("Streamlit Process ID", f"PID {os.getpid()}")
        st.metric("Operational Database Queries Count", "1 Query / Fetch Event")

    st.markdown("<hr style='margin:10px 0;'>", unsafe_allow_html=True)
    st.markdown("<small style='color:#757268;'>Developer Diagnostic Panel metrics represent live values compiled during runtime rendering cycles.</small>", unsafe_allow_html=True)
