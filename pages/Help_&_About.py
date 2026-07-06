"""
Help & About Center view for DHARMA-X.

Provides executive workflow charts, priority calculation blueprints, architecture diagrams,
and technology specifications.
"""

import streamlit as st
from utils.helpers import render_page_header

# Page config
st.set_page_config(layout="wide", page_title="DHARMA-X Help Center")

# 1. Page Header
render_page_header(
    title="Help Center & Specifications",
    subtitle="Interactive handbook, mathematical formula maps, and technology specifications."
)

# 2. Tabs Layout
tab_help, tab_about = st.tabs(["📖 Help Center & Formulas", "⚜️ Architecture & Specifications"])

with tab_help:
    st.markdown("### 📖 HOW DHARMA-X WORKS")
    st.markdown(
        "DHARMA-X uses a multi-tier **Decision Intelligence** pipeline to parse, rank, and "
        "advise on crisis incidents in real-time. The calculation cascade operates as follows:"
    )
    
    # Render ASCII/Unicode Workflow Diagram
    st.code(
        """
        [ Incident Submission ]  -->  Registers coordinates, severity, and population footprint
                   │
                   ▼
        [ AI Risk Analysis ]     -->  ML classification models estimate initial threat indices (0-100%)
                   │
                   ▼
        [ Dependency Mapping ]   -->  NetworkX DiGraphs map cascade potentials and loops
                   │
                   ▼
        [ Dynamic Priority Engine]--> Weighted triage scoring computes Rank indices (1-n)
                   │
                   ▼
        [ Strategic AI Advisor ] -->  Google Gemini generates Commander's Brief tactical briefings
                   │
                   ▼
        [ Strategic Command ]    -->  Geospatial maps, timelines, and monitoring feeds
        """,
        language="text"
    )

    st.markdown("---")
    
    st.markdown("#### 🧮 TRIAGE PRIORITY FORMULA")
    st.markdown(
        "The consolidated **Priority Score (0-100%)** combines multiple operational factors "
        "calculated dynamically for every active incident. Each factor has specific weights:"
    )
    
    formula_html = """
    <div style="background-color: #FAF9F6; border: 1px solid #D4AF37; border-radius: 4px; padding: 15px; font-family: monospace; font-size: 0.95rem; line-height: 1.6; color: #1F1E1A; margin-bottom: 15px;">
        Priority Score = (Risk Score * 35%) <br>
                       + (Dependency Score * 25%) <br>
                       + (Affected Population Factor * 15%) <br>
                       + (Logistics Resource Factor * 10%) <br>
                       + (Stagnation Age Factor * 10%) <br>
                       + (Category Importance Weight * 5%)
    </div>
    """
    st.markdown(formula_html, unsafe_allow_html=True)
    
    st.markdown("##### Factor Breakdowns:")
    st.markdown(
        "- **Risk Score (35%)**: Initial risk index classification estimated by the Random Forest classifier.\n"
        "- **Dependency Score (25%)**: Calculated dynamically using directed successor graph structures to model cascading risks.\n"
        "- **Affected Population Factor (15%)**: Normalized logarithmic scale based on civilian population totals within the threat sector.\n"
        "- **Logistics Resource Factor (10%)**: Required equipment unit loads scaled linearly up to standard capacity thresholds.\n"
        "- **Stagnation Age Factor (10%)**: Triage priority increments automatically over time to prevent incidents from becoming bottlenecked.\n"
        "- **Category Importance Weight (5%)**: Predefined weight parameters mapping sector classifications (e.g. Infrastructure/Medical = high, Cloud/Office = low)."
    )

with tab_about:
    st.markdown("### ⚜️ ARCHITECTURE & TECH STACK")
    
    col_tech_left, col_tech_right = st.columns(2)
    
    with col_tech_left:
        st.markdown("##### Core Technologies:")
        st.markdown(
            "- **Web App UI Framework**: Streamlit (Python)\n"
            "- **Database Layer**: MongoDB Atlas Cloud Document Store\n"
            "- **AI Models & Advisor**: Google Gemini API Generative Large Language Model\n"
            "- **Risk Classifications**: Scikit-Learn (Random Forest Regressor / Pipeline)\n"
            "- **Network Adjacency mapping**: NetworkX Directed Graph Topology Engine\n"
            "- **Charts & Visualization**: Plotly Express & Graph Objects\n"
            "- **Geospatial Mapping**: Folium & xyzservices"
        )
        
    with col_tech_right:
        st.markdown("##### Build Version Info:")
        st.markdown(
            "```text\n"
            "DHARMA-X Platform: v1.2.0-Enterprise\n"
            "Build Date: June 2026\n"
            "Database Connectivity: Atlas Central-Shard-1\n"
            "Advisor Engine: Gemini-1.5-Flash (API-v1beta)\n"
            "```"
        )
        
        st.markdown("##### Developer Credits:")
        st.markdown(
            "Designed and coded in partnership with the AI Triage Engineering Group. "
            "All rights reserved."
        )

    st.markdown("---")
    st.markdown("#### 🧬 GRAPH RECONCILIATION & CYCLES")
    st.markdown(
        "To prevent infinite cascading feedback loops in dependency maps, the Platform employs "
        "automatic topological sorting algorithms. Cycles are dynamically identified using "
        "depth-first search methods. Back-edges are broken at the weakest link, ensuring cascade "
        "calculations always converge to stable priority values."
    )
