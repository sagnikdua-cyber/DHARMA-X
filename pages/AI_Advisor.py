"""
Strategic AI Advisor Interface for DHARMA-X.

Integrates the Google Gemini decision intelligence platform. Features the premium
military-style Commander's Brief card, quick action analysis buttons, a resource
metrics board, risk logs, what-if simulators, and text/PDF file export options.
"""

import streamlit as st
import pandas as pd
from datetime import datetime, timezone
from utils.helpers import render_page_header, render_card
from utils.incident_manager import get_filtered_incidents
from ai.gemini_advisor import generate_strategic_advisor_brief, simulate_what_if_scenario

# 1. Page Header
render_page_header(
    title="Strategic AI Advisor",
    subtitle="AI Decision Support, Operational Threat Simulations, and Commander Briefings."
)

# 2. Re-evaluate live triage stats
all_incidents = get_filtered_incidents()

# Verify if there are active incidents in queue
active_nodes = [i for i in all_incidents if i.get("status") not in ["Resolved", "Closed"]]

if not active_nodes:
    st.info("The crisis queue is empty. No strategic briefing is required.")
else:
    # Compile advisor briefing from Gemini (or fallback solver)
    # Check if we should re-trigger or load from session
    if "advisor_brief" not in st.session_state:
        with st.spinner("Analyzing crisis database and constructing commander briefing..."):
            st.session_state.advisor_brief = generate_strategic_advisor_brief()

    advisor_data = st.session_state.advisor_brief
    brief = advisor_data.get("commanders_brief", {})

    # 3. Premium Commander's Brief Card
    st.markdown("### 💂‍♂️ COMMANDER'S BRIEF")
    
    brief_html = f"""
    <div style="background-color: #FAF9F6; border-left: 5px solid #D4AF37; border-right: 1px solid #E4E2DD; border-top: 1px solid #E4E2DD; border-bottom: 1px solid #E4E2DD; border-radius: 4px; padding: 20px; font-family: 'Outfit', sans-serif; color: #1F1E1A; margin-bottom: 25px;">
        <h4 style="margin: 0 0 12px 0; color: #1F1E1A; font-weight: 700; border-bottom: 1px solid #D4AF37; padding-bottom: 5px; text-transform: uppercase; font-size: 1.15rem; letter-spacing: 1px;">
            🎖️ MISSION OVERVIEW BRIEFING
        </h4>
        <p style="font-size: 0.95rem; line-height: 1.5; color: #4A4A4A; font-style: italic; margin-bottom: 15px;">
            <b>Overview:</b> {brief.get('mission_overview')}
        </p>
        
        <table style="width: 100%; border-collapse: collapse; font-size: 0.9rem; margin-bottom: 15px;">
            <tr style="border-bottom: 1px solid #E4E2DD;">
                <td style="padding: 6px 0; font-weight: 600; color: #757268; width: 30%;">Highest Priority Target</td>
                <td style="padding: 6px 0; font-weight: 700; color: #B22222;">{brief.get('highest_priority_incident')}</td>
            </tr>
            <tr style="border-bottom: 1px solid #E4E2DD;">
                <td style="padding: 6px 0; font-weight: 600; color: #757268;">Tactical Significance</td>
                <td style="padding: 6px 0; color: #1F1E1A;">{brief.get('why_it_matters')}</td>
            </tr>
            <tr style="border-bottom: 1px solid #E4E2DD;">
                <td style="padding: 6px 0; font-weight: 600; color: #757268;">Recommended Initiative</td>
                <td style="padding: 6px 0; font-weight: 700; color: #385723;">{brief.get('recommended_first_action')}</td>
            </tr>
            <tr style="border-bottom: 1px solid #E4E2DD;">
                <td style="padding: 6px 0; font-weight: 600; color: #757268;">Expected Operational Gain</td>
                <td style="padding: 6px 0; color: #1F1E1A;">{brief.get('estimated_operational_gain')}</td>
            </tr>
            <tr style="border-bottom: 1px solid #E4E2DD;">
                <td style="padding: 6px 0; font-weight: 600; color: #757268;">Downstream Protection</td>
                <td style="padding: 6px 0; color: #1F1E1A;">{brief.get('estimated_lives_assets_protected')}</td>
            </tr>
            <tr style="border-bottom: 1px solid #E4E2DD;">
                <td style="padding: 6px 0; font-weight: 600; color: #757268;">Cascade Risk Impact</td>
                <td style="padding: 6px 0; color: #D2691E;">{brief.get('estimated_cascade_reduction')}</td>
            </tr>
            <tr>
                <td style="padding: 6px 0; font-weight: 600; color: #757268;">Situation Assessment</td>
                <td style="padding: 6px 0; font-weight: 700; color: #1F1E1A;">{brief.get('overall_situation_assessment')}</td>
            </tr>
        </table>
        
        <div style="background-color: rgba(212, 175, 55, 0.08); border: 1px dashed #D4AF37; padding: 10px; border-radius: 4px; font-size: 0.85rem; color: #757268;">
            <b>Tactical Assets Required:</b> {brief.get('recommended_resource_deployment')}
        </div>
    </div>
    """
    st.markdown(brief_html, unsafe_allow_html=True)

    # 4. Quick Action Buttons
    st.markdown("##### ⚡ QUICK BRIEFING ACTIONS")
    col_act1, col_act2, col_act3, col_act4, col_act5 = st.columns(5)
    
    with col_act1:
        if st.button("🔄 Analyze Situation", use_container_width=True):
            with st.spinner("Re-evaluating incident database..."):
                st.session_state.advisor_brief = generate_strategic_advisor_brief()
                st.rerun()
                
    with col_act2:
        if st.button("👮 Allocate Resources", use_container_width=True):
            st.toast("Optimizing resource matrices...", icon="⚙️")
            st.info(f"Recommended Resource Footprint: {brief.get('recommended_resource_deployment')}")
            
    with col_act3:
        if st.button("💥 Show Cascade Map", use_container_width=True):
            st.toast("Tracing network loops...", icon="🧬")
            st.warning(f"Cascade Estimate: {brief.get('estimated_cascade_reduction')}")
            
    # Compile text for exporters
    export_text = f"""==================================================
DHARMA-X EXECUTIVE CRITICAL CRISIS REPORT
==================================================
Date generated: {datetime.now(timezone.utc).isoformat()}
AI Confidence: {advisor_data.get('confidence_level', '90%')}

EXECUTIVE SUMMARY:
{advisor_data.get('executive_summary')}

IMMEDIATE STEPS:
"""
    for idx, step in enumerate(advisor_data.get('immediate_actions', [])):
        export_text += f"{idx+1}. {step}\n"
        
    export_text += f"\nPRIORITY MITIGATION DIRECTIVE:\n{brief.get('why_it_matters')}\n"
    export_text += f"\nTACTICAL RESOURCE ASSIGNMENT:\n{brief.get('recommended_resource_deployment')}\n"

    with col_act4:
        st.download_button(
            label="💾 Export TXT",
            data=export_text,
            file_name="dharma_x_executive_brief.txt",
            mime="text/plain",
            use_container_width=True
        )

    with col_act5:
        # Simple PDF generation using Helvetica Type1 fonts
        def generate_simple_pdf(text_content: str) -> bytes:
            pdf_header = (
                "%PDF-1.4\n"
                "1 0 obj <</Type /Catalog /Pages 2 0 R>> endobj\n"
                "2 0 obj <</Type /Pages /Kids [3 0 R] /Count 1>> endobj\n"
                "3 0 obj <</Type /Page /Parent 2 0 R /Resources <</Font <</F1 4 0 R>>>> /MediaBox [0 0 595 842] /Contents 5 0 R>> endobj\n"
                "4 0 obj <</Type /Font /Subtype /Type1 /BaseFont /Helvetica>> endobj\n"
            )
            stream_content = "BT\n/F1 10 Tf\n40 800 Td\n14 TL\n"
            lines = text_content.split("\n")
            for line in lines:
                escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
                stream_content += f"({escaped}) Tj T*\n"
            stream_content += "ET"
            stream_len = len(stream_content)
            pdf_body = (
                f"5 0 obj\n<< /Length {stream_len} >>\nstream\n{stream_content}\nendstream\nendobj\n"
                "xref\n0 6\n0000000000 65535 f\n"
                "trailer\n<< /Size 6 /Root 1 0 R >>\n"
                "startxref\n10\n%%EOF\n"
            )
            return (pdf_header + pdf_body).encode("latin1", errors="ignore")

        pdf_bytes = generate_simple_pdf(export_text)
        st.download_button(
            label="📄 Export PDF",
            data=pdf_bytes,
            file_name="dharma_x_executive_brief.pdf",
            mime="application/pdf",
            use_container_width=True
        )

    st.markdown("<hr style='margin:15px 0;'>", unsafe_allow_html=True)

    # 5. UI Layout Sections
    col_left, col_right = st.columns(2)
    
    with col_left:
        st.markdown("#### 📝 Executive Summary")
        st.write(advisor_data.get("executive_summary"))
        
        st.markdown("#### 🚨 Immediate Steps")
        for step in advisor_data.get("immediate_actions", []):
            st.markdown(f"- **{step}**")
            
        st.markdown("#### 📈 Priority Justification")
        st.write(advisor_data.get("priority_justification"))

        st.markdown("#### 🔮 Operational Horizon Outlook")
        st.info(f"**Next 6 Hours Outlook:** {advisor_data.get('next_6_hours_outlook')}")
        st.warning(f"**Next 24 Hours Outlook:** {advisor_data.get('next_24_hours_outlook')}")

    with col_right:
        st.markdown("#### 📦 Recommended Resource Deployment")
        res_data = advisor_data.get("recommended_resource_allocation", {})
        
        col_res1, col_res2, col_res3 = st.columns(3)
        with col_res1:
            st.metric("Medical Teams", str(res_data.get("medical_teams", 0)))
            st.metric("Engineers", str(res_data.get("engineers", 0)))
        with col_res2:
            st.metric("Fire Units", str(res_data.get("fire_units", 0)))
            st.metric("Rescue Teams", str(res_data.get("rescue_teams", 0)))
        with col_res3:
            st.metric("Police Units", str(res_data.get("police_units", 0)))
            st.metric("Comm Teams", str(res_data.get("communication_teams", 0)))
            
        st.metric("Total Emergency Vehicles", str(res_data.get("emergency_vehicles", 0)))

        st.markdown("<hr style='margin:10px 0;'>", unsafe_allow_html=True)
        st.markdown("#### ⚠️ Operational Risks & Cascades")
        
        st.markdown("**Predicted Cascading Effects:**")
        for effect in advisor_data.get("predicted_cascading_effects", []):
            st.markdown(f"💥 *{effect}*")
            
        st.markdown("**Long-Term Risk Mitigation:**")
        for rec in advisor_data.get("long_term_recommendations", []):
            st.markdown(f"➔ {rec}")

    st.markdown("<hr style='margin:15px 0;'>", unsafe_allow_html=True)

    # 6. What-If Simulation
    st.markdown("### 🔮 WHAT-IF SCENARIO SIMULATOR")
    st.markdown("Hypothesize operational choices to run instant crisis cascade projections.")
    
    scenario_selection = st.selectbox(
        "Select Quick Hypothetical Scenario",
        options=[
            "Custom Query (Type Below)",
            "What happens if this incident is delayed?",
            "What if more resources are allocated?",
            "What if the highest priority incident is resolved?"
        ]
    )
    
    custom_query = st.text_input(
        "Or Input Custom Simulation Vector",
        value="",
        placeholder="e.g. What if Sector 1 experienced a network lockout?"
    )
    
    if st.button("🚀 Run Crisis Projection Simulation", type="primary"):
        # Select prompt
        query_prompt = custom_query
        if scenario_selection != "Custom Query (Type Below)":
            query_prompt = scenario_selection
            
        if not query_prompt.strip():
            st.error("Please enter or select a simulation query vector first.")
        else:
            with st.spinner("Processing network cascades and simulating outcomes..."):
                projection_memo = simulate_what_if_scenario(query_prompt)
                
            st.markdown("#### 📋 Simulated Triage Report")
            st.info(projection_memo)
