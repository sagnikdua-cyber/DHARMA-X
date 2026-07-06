"""
Incident History Log view for DHARMA-X.

Displays historical incident records in an interactive, searchable dashboard.
Allows filtering by categories, severity, status, and locations. Provides status
modification capabilities and deletion with confirmation controls.
"""

import streamlit as st
import pandas as pd
from utils.helpers import render_page_header, render_card
from utils.incident_manager import (
    get_filtered_incidents,
    update_incident_status,
    delete_incident_record,
    get_distinct_locations
)

# Title
render_page_header(
    title="Incident Archives & Action Console",
    subtitle="Audit historical logs, modify incident life cycles, and prune records."
)

# Initialize confirmation state caches
if "delete_confirm_id" not in st.session_state:
    st.session_state.delete_confirm_id = None
if "action_status_message" not in st.session_state:
    st.session_state.action_status_message = ""

# Render status alerts if cached from previous rerun
if st.session_state.action_status_message:
    st.info(st.session_state.action_status_message)
    st.session_state.action_status_message = ""

# Fetch dynamic filter constraints
distinct_locations = get_distinct_locations()

# 1. Rendering Filter Columns
st.subheader("Filter and Search Logs")
col_filt1, col_filt2, col_filt3, col_filt4 = st.columns(4)

with col_filt1:
    search_q = st.text_input("Search Text", placeholder="Search title/description...")
with col_filt2:
    category_filt = st.selectbox(
        "Category",
        options=["All", "infrastructure", "cyber", "supply_chain", "cloud", "financial"]
    )
with col_filt3:
    status_filt = st.selectbox(
        "Status",
        options=["All", "New", "In Progress", "Resolved", "Closed"]
    )
with col_filt4:
    location_options = ["All"] + distinct_locations
    location_filt = st.selectbox(
        "Location",
        options=location_options
    )

severity_filt = st.selectbox(
    "Severity Level Filter",
    options=["All"] + list(range(1, 11))
)
sev_val = None if severity_filt == "All" else int(severity_filt)

# 2. Query incidents matching conditions
incidents = get_filtered_incidents(
    category=category_filt,
    severity=sev_val,
    status=status_filt,
    location=location_filt,
    search_query=search_q
)

st.write("---")

# 3. Split Layout: Left for Table / Right for Action Console
col_table, col_console = st.columns([5, 3])

with col_table:
    st.subheader(f"Matching Archives ({len(incidents)})")
    
    if not incidents:
        st.info("No incident records match the specified filters.")
        selected_id = None
    else:
        # Prepare data for rendering
        table_rows = []
        for inc in incidents:
            incoming_count = len(inc.get("incoming_dependencies", []))
            outgoing_count = len(inc.get("outgoing_dependencies", []))
            rank_val = inc.get("priority_rank", 999)
            rank_str = f"#{rank_val}" if rank_val != 999 and rank_val != 998 else "N/A"
            table_rows.append({
                "Rank": rank_str,
                "Priority Score": f"{inc.get('priority_score', 0.0)}%",
                "Priority Level": inc.get("priority_level", "Low"),
                "Incident ID": inc.get("incident_id"),
                "Title": inc.get("title"),
                "Category": inc.get("category"),
                "Location": inc.get("location"),
                "Severity": inc.get("severity"),
                "Risk Level": inc.get("risk_level", "Unknown"),
                "Dependency Score": f"{inc.get('dependency_score', 0.0)}%",
                "Cascade Level": inc.get("cascade_level", "Very Low"),
                "Connected Incidents": f"{incoming_count} In / {outgoing_count} Out",
                "Status": inc.get("status"),
                "Timestamp": inc.get("timestamp", "")[:19].replace("T", " ")
            })
            
        df = pd.DataFrame(table_rows)
        
        # Display DataFrame
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )
        
        # User selectbox to target an incident for action
        st.markdown("<br>", unsafe_allow_html=True)
        incident_titles = {inc["incident_id"]: f"{inc['incident_id'][:8]} - {inc['title']}" for inc in incidents}
        selected_id = st.selectbox(
            "Select Incident to Manage / Inspect",
            options=list(incident_titles.keys()),
            format_func=lambda x: incident_titles[x]
        )

# 4. Action Console Panel
with col_console:
    st.subheader("Crisis Action Console")
    
    if selected_id:
        # Find matching details
        selected_incident = next(i for i in incidents if i["incident_id"] == selected_id)
        
        r_level = selected_incident.get("risk_level", "Low")
        r_score = selected_incident.get("risk_score", 0.0)
        r_conf = int(selected_incident.get("confidence", 0.70) * 100)

        level_colors = {"Low": "#2E8B57", "Medium": "#D4AF37", "High": "#D2691E", "Critical": "#B22222"}
        badge_color = level_colors.get(r_level, "#757268")

        # Build neighbor lists
        id_to_title = {i["incident_id"]: i["title"] for i in incidents}
        inc_list = [f"🔌 {id_to_title.get(i_id, i_id[:8])}" for i_id in selected_incident.get("incoming_dependencies", [])]
        out_list = [f"➔ {id_to_title.get(o_id, o_id[:8])}" for o_id in selected_incident.get("outgoing_dependencies", [])]
        aff_list = [f"💥 {id_to_title.get(a_id, a_id[:8])}" for a_id in selected_incident.get("affected_incidents", [])]

        inc_str = ", ".join(inc_list) if inc_list else "None"
        out_str = ", ".join(out_list) if out_list else "None"
        aff_str = ", ".join(aff_list) if aff_list else "None"

        dep_level = selected_incident.get("cascade_level", "Very Low")
        dep_score = selected_incident.get("dependency_score", 0.0)
        dep_badge_color = level_colors.get(dep_level, "#757268")

        # Priority variables mapping
        p_rank = selected_incident.get("priority_rank", 999)
        p_rank_str = f"#{p_rank}" if p_rank != 999 and p_rank != 998 else "N/A"
        p_score = selected_incident.get("priority_score", 0.0)
        p_level = selected_incident.get("priority_level", "Low")
        
        level_colors = {"Low": "#2E8B57", "Medium": "#D4AF37", "High": "#D2691E", "Very High": "#FF8C00", "Critical": "#B22222"}
        p_badge_color = level_colors.get(p_level, "#757268")

        # Draw detailed metadata card
        card_details = f"""
        <b>Category:</b> {selected_incident.get('category', '').upper()}<br>
        <b>Location:</b> {selected_incident.get('location', '')}<br>
        <b>Severity:</b> {selected_incident.get('severity', '')}/10<br>
        <b>AI Risk Level:</b> <span style="background-color: {badge_color}; color: #FFFFFF; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 0.85rem;">{r_level} ({r_score}%)</span><br>
        <b>AI Confidence:</b> {r_conf}%<br>
        <hr style="margin: 8px 0;">
        <b>Triage Priority Rank:</b> <span style="font-weight: 700; color: #B22222;">{p_rank_str}</span><br>
        <b>Priority Score:</b> <span style="background-color: {p_badge_color}; color: #FFFFFF; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 0.85rem;">{p_level} ({p_score}%)</span><br>
        <b>Priority Explanation:</b> <small>{selected_incident.get('priority_reason', 'None')}</small><br>
        <hr style="margin: 8px 0;">
        <b>Cascade Risk Level:</b> <span style="background-color: {dep_badge_color}; color: #FFFFFF; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 0.85rem;">{dep_level} ({dep_score}%)</span><br>
        <b>Incoming Dependencies:</b> {inc_str}<br>
        <b>Outgoing Dependencies:</b> {out_str}<br>
        <b>Downstream Affected:</b> {aff_str}<br>
        <b>Dependency Explanation:</b> <small>{selected_incident.get('dependency_reason', 'None')}</small><br>
        <hr style="margin: 8px 0;">
        <b>Affected Pop:</b> {selected_incident.get('affected_population', 0):,}<br>
        <b>Resources:</b> {selected_incident.get('resources_required', 0):,}<br>
        <b>Reported By:</b> {selected_incident.get('reported_by', '')}<br>
        <b>Created:</b> {selected_incident.get('timestamp', '')[:19].replace('T', ' ')}
        """
        
        render_card(
            title=selected_incident.get("title"),
            content=f"<i>\"{selected_incident.get('description', '')}\"</i><hr style='margin:10px 0;'>{card_details}",
            header_icon="🚨"
        )
        
        # Render Priority Breakdown Progress Bars
        if selected_incident.get("status") not in ["Resolved", "Closed"]:
            st.markdown("##### AI Priority Contribution Breakdown")
            breakdown = selected_incident.get("priority_breakdown", {})
            r_val = breakdown.get("risk_contribution", 0.0)
            d_val = breakdown.get("dependency_contribution", 0.0)
            p_val = breakdown.get("population_contribution", 0.0)
            res_val = breakdown.get("resources_contribution", 0.0)
            a_val = breakdown.get("age_contribution", 0.0)
            c_val = breakdown.get("category_contribution", 0.0)
            
            st.progress(r_val / 35.0, text=f"Risk Score Contribution: **{r_val} / 35.0**")
            st.progress(d_val / 25.0, text=f"Dependency Cascade Contribution: **{d_val} / 25.0**")
            st.progress(p_val / 15.0, text=f"Affected Population Contribution: **{p_val} / 15.0**")
            st.progress(res_val / 10.0, text=f"Resources Required Contribution: **{res_val} / 10.0**")
            st.progress(a_val / 10.0, text=f"Incident Stagnation Age Contribution: **{a_val} / 10.0**")
            st.progress(c_val / 5.0, text=f"Category Importance Contribution: **{c_val} / 5.0**")
            st.markdown("<hr>", unsafe_allow_html=True)
        
        # A. Update Status form
        st.markdown("##### Update Status")
        current_status = selected_incident.get("status", "New")
        status_options = ["New", "In Progress", "Resolved", "Closed"]
        
        # Align select index
        try:
            status_index = status_options.index(current_status)
        except ValueError:
            status_index = 0
            
        new_status = st.selectbox(
            "Modify Target Status",
            options=status_options,
            index=status_index,
            key=f"status_select_{selected_id}"
        )
        
        # Update button
        if new_status != current_status:
            if st.button("Apply Status Change"):
                if update_incident_status(selected_id, new_status):
                    st.session_state.action_status_message = f"Successfully updated status of {selected_id[:8]} to: **{new_status}**"
                    st.rerun()
                else:
                    st.error("Failed to update status in database.")
                    
        # B. Delete Record control
        st.write("---")
        st.markdown("##### Danger Zone")
        
        # Deletion confirmation loop
        if st.session_state.delete_confirm_id == selected_id:
            st.warning(f"Are you sure you want to permanently delete incident log `{selected_id[:8]}`?")
            col_confirm_yes, col_confirm_no = st.columns(2)
            with col_confirm_yes:
                if st.button("Confirm Delete", type="primary"):
                    if delete_incident_record(selected_id):
                        st.session_state.action_status_message = f"Permanently deleted incident record: **{selected_id}**"
                        st.session_state.delete_confirm_id = None
                        st.rerun()
                    else:
                        st.error("Failed to delete record from database.")
            with col_confirm_no:
                if st.button("Cancel"):
                    st.session_state.delete_confirm_id = None
                    st.rerun()
        else:
            if st.button("Delete Incident Log", type="primary"):
                st.session_state.delete_confirm_id = selected_id
                st.rerun()
                
    else:
        st.info("Select an active incident node from the archives table to inspect detailed metrics, update its operational status, or remove logs.")
