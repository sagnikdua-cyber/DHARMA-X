import os
import logging

# Initialize directory logs and file handler configuration
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("logs/app.log", encoding="utf-8"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("DHARMA-X.Launcher")
logger.info("DHARMA-X platform initialization completed.")

import streamlit as st

# Configure root page parameters (must be called as the first Streamlit command)
st.set_page_config(
    page_title="DHARMA-X",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

from utils.helpers import inject_custom_css

# Define the logical pages of the Command Center
dashboard_page = st.Page("pages/Dashboard.py", title="Dashboard", icon="📊", default=True)
new_incident_page = st.Page("pages/New_Incident.py", title="New Incident", icon="➕")
ai_advisor_page = st.Page("pages/AI_Advisor.py", title="AI Advisor", icon="🧠")
analytics_page = st.Page("pages/Analytics.py", title="Analytics", icon="📈")
history_page = st.Page("pages/History.py", title="History", icon="📜")
settings_page = st.Page("pages/Settings.py", title="Settings", icon="⚙️")
help_page = st.Page("pages/Help_&_About.py", title="Help & Specifications", icon="📖")

# Assemble page routes
pages_list = [
    dashboard_page,
    new_incident_page,
    ai_advisor_page,
    analytics_page,
    history_page,
    settings_page,
    help_page
]

# Run navigation config
pg = st.navigation(pages_list)

# Inject custom aesthetics: font, warm colors, cards, and disable animation
inject_custom_css()

# Draw premium top sidebar branding before executing sub-scripts
st.sidebar.markdown(
    """
    <div style="text-align: center; padding: 15px 0 10px 0; border-bottom: 2px solid #D4AF37; margin-bottom: 10px;">
        <h1 style="color: #1F1E1A; margin: 0; font-size: 1.8rem; font-weight: 700; border-bottom: none; padding-bottom: 0;">🛡️ DHARMA-X</h1>
        <p style="color: #757268; font-size: 0.7rem; margin: 4px 0 0 0; text-transform: uppercase; letter-spacing: 0.12em;">Decision Intelligence Platform</p>
    </div>
    """,
    unsafe_allow_html=True
)

# Hackathon Mode toggle in sidebar
hackathon_toggle = st.sidebar.checkbox(
    "🚀 HACKATHON MODE", 
    value=st.session_state.get("hackathon_mode", False),
    help="Preloads city-wide emergency demo datasets and displays guided tour cards."
)

if hackathon_toggle != st.session_state.get("hackathon_mode", False):
    st.session_state.hackathon_mode = hackathon_toggle
    if hackathon_toggle:
        st.session_state.demo_mode = True
        # Clear cached demo data so a fresh random dataset is generated immediately
        st.session_state.pop("hackathon_demo_incidents", None)
    else:
        st.session_state.demo_mode = False
        st.session_state.pop("hackathon_demo_incidents", None)
    st.rerun()

# Show a clear sidebar mode status badge so users always know which mode is active
if st.session_state.get("hackathon_mode", False):
    st.sidebar.markdown(
        """
        <div style="background:#D4AF37; border-radius:6px; padding:6px 10px;
                    text-align:center; margin-bottom:8px;">
            <span style="color:#1F1E1A; font-weight:700; font-size:0.8rem;
                         text-transform:uppercase; letter-spacing:0.1em;">
                🚀 HACKATHON MODE ACTIVE
            </span>
        </div>
        """,
        unsafe_allow_html=True
    )
    # One-click regenerate button for judges
    if st.sidebar.button("🔄 Regenerate Demo Data", use_container_width=True,
                         help="Generate a brand-new random emergency scenario instantly"):
        st.session_state.pop("hackathon_demo_incidents", None)
        st.rerun()
else:
    st.sidebar.markdown(
        """
        <div style="background:#2E8B57; border-radius:6px; padding:6px 10px;
                    text-align:center; margin-bottom:8px;">
            <span style="color:#fff; font-weight:700; font-size:0.8rem;
                         text-transform:uppercase; letter-spacing:0.1em;">
                ✅ NORMAL MODE ACTIVE
            </span>
        </div>
        """,
        unsafe_allow_html=True
    )

# Welcome Guided Tour Banner for Judges (Hackathon Mode)
if st.session_state.get("hackathon_mode", False):
    welcome_html = """
    <div class="crisis-card" style="border: 2px solid #D4AF37; padding: 15px; margin-bottom: 20px;">
        <h4 style="color: #D4AF37; margin: 0 0 8px 0; font-weight:700;">🚀 DHARMA-X GUIDED HACKATHON TOUR</h4>
        <p style="font-size: 0.9rem; margin-bottom: 12px; color: #1F1E1A;">
            Welcome, Judges! DHARMA-X is an AI-powered crisis decision intelligence system. Here is the operational workflow for the preloaded <b>City-wide Emergency Scenario</b>:
        </p>
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px; font-size: 0.8rem; line-height: 1.4;">
            <div style="background-color: #FAF9F6; border: 1px solid #E8E2D2; padding: 8px; border-radius: 6px;">
                <b>1. AI Risk Estimation</b><br>
                <span style="color:#757268;">Random Forest regressor models classify raw threat vectors to initial score indices (0-100%).</span>
            </div>
            <div style="background-color: #FAF9F6; border: 1px solid #E8E2D2; padding: 8px; border-radius: 6px;">
                <b>2. Dependency Graph</b><br>
                <span style="color:#757268;">NetworkX maps cascading propagation channels, isolating loops and feedbacks.</span>
            </div>
            <div style="background-color: #FAF9F6; border: 1px solid #E8E2D2; padding: 8px; border-radius: 6px;">
                <b>3. Triage Priority Engine</b><br>
                <span style="color:#757268;">Re-ranks queue nodes dynamically weighing risk, loop count, population, age, and resources.</span>
            </div>
            <div style="background-color: #FAF9F6; border: 1px solid #E8E2D2; padding: 8px; border-radius: 6px;">
                <b>4. Gemini Strategy Brief</b><br>
                <span style="color:#757268;">Generates <i>Commander's Briefings</i> and calculates XAI factor splits for decision accountability.</span>
            </div>
        </div>
    </div>
    """
    st.markdown(welcome_html, unsafe_allow_html=True)

# Run the selected page script
pg.run()
