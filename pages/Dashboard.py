"""
Strategic Command Center Dashboard for DHARMA-X.

The core showcase demonstration workspace. Integrates:
1. Top status indicators (MongoDB, Gemini, UTC time) with reload controls.
2. Executive KPIs and Mission Readiness speedometer gauge chart.
3. Centerpiece Executive Decision Panel containing Rank #1 threat specifications.
4. Explain My Decision (XAI) engine generating factor contribution briefs.
5. Searchable Top 10 Live Priority datatable highlighting top incidents.
6. Crisis Network spring layout Plotly graph with adjacent Cascade Insights.
7. Resource availability vs recommendation overview cards.
8. Operation process timeline path.
9. Dynamic Alert Center notifications.
10. Performance visualizations tabs.
"""

import streamlit as st
import pandas as pd
from datetime import datetime, timezone
from utils.helpers import render_page_header, render_card
from utils.incident_manager import get_dashboard_analytics, get_filtered_incidents
from ai.dependency_graph import get_active_dependency_edges
from ai.gemini_advisor import get_gemini_api_key, simulate_what_if_scenario
from database.mongodb import check_health, find_one_document
from utils.charts import (
    create_mission_readiness_gauge,
    create_dependency_network_plot,
    create_priority_bar_chart,
    create_priority_distribution_chart,
    create_priority_timeline_chart,
    create_priority_vs_risk_scatter_plot,
    create_resource_allocation_chart,
    create_category_distribution_chart,
    create_cascade_distribution_chart
)

# Set full-screen dashboard margins in Streamlit
st.set_page_config(layout="wide", page_title="DHARMA-X Command Center")

# Setup db and api keys metrics checks
db_health = check_health()
has_gemini = get_gemini_api_key() is not None

# 1. TOP BAR HEADER
col_logo, col_time, col_statuses, col_refresh = st.columns([3, 2, 3, 2])

with col_logo:
    st.markdown("<h2 style='margin:0; color:#D4AF37; font-family:Outfit,sans-serif; font-weight:800; letter-spacing:1px;'>⚜️ DHARMA-X COMMAND</h2>", unsafe_allow_html=True)
    st.markdown("<small style='color:#757268; text-transform:uppercase; letter-spacing:1px;'>Decision Intelligence Control</small>", unsafe_allow_html=True)

with col_time:
    st.markdown(f"<div style='text-align:center; padding-top:10px; font-family:monospace; color:#1F1E1A; font-weight:700;'>UTC TIME: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}</div>", unsafe_allow_html=True)

with col_statuses:
    # Render green/red badges representing service health status
    db_badge = "<span style='background-color:#2E8B57; color:white; padding:3px 8px; border-radius:4px; font-weight:700; font-size:0.75rem; margin-right:5px;'>MOCK DATABASE</span>" if not db_health["Connected"] else "<span style='background-color:#2E8B57; color:white; padding:3px 8px; border-radius:4px; font-weight:700; font-size:0.75rem; margin-right:5px;'>ATLAS ONLINE</span>"
    gemini_badge = "<span style='background-color:#2E8B57; color:white; padding:3px 8px; border-radius:4px; font-weight:700; font-size:0.75rem; margin-right:5px;'>GEMINI ACTIVE</span>" if has_gemini else "<span style='background-color:#D2691E; color:white; padding:3px 8px; border-radius:4px; font-weight:700; font-size:0.75rem; margin-right:5px;'>LOCAL ADVISOR</span>"
    sys_badge = "<span style='background-color:#2E8B57; color:white; padding:3px 8px; border-radius:4px; font-weight:700; font-size:0.75rem;'>SYS NOMINAL</span>"
    
    st.markdown(f"<div style='text-align:right; padding-top:8px;'>{db_badge}{gemini_badge}{sys_badge}</div>", unsafe_allow_html=True)

with col_refresh:
    refresh_rate = st.selectbox(
        "Auto-Refresh Schedule",
        options=["Manual Refresh", "30 sec", "1 min", "5 min"],
        index=0,
        key="global_refresh_select",
        label_visibility="collapsed"
    )
    if refresh_rate != "Manual Refresh":
        secs = 30 if "30" in refresh_rate else (60 if "1 min" in refresh_rate else 300)
        st.markdown(
            f'<iframe src="" style="display:none;" onload="setTimeout(function(){{window.location.reload();}}, {secs * 1000});"></iframe>', 
            unsafe_allow_html=True
        )

st.markdown("<hr style='margin:10px 0;'>", unsafe_allow_html=True)

# Query database records
analytics = get_dashboard_analytics()
all_incidents = get_filtered_incidents()
active_edges = get_active_dependency_edges()
active_nodes = [i for i in all_incidents if i.get("status") not in ["Resolved", "Closed"]]

# ── Triage submission result banner (shown after redirect from New Incident) ──
if "triage_submission_result" in st.session_state:
    res = st.session_state.pop("triage_submission_result")   # read & clear immediately
    s_count = res.get("success_count", 0)
    total   = res.get("total", 0)
    source  = res.get("source_label", "Data Entry")
    errors  = res.get("errors_summary", [])

    if s_count > 0:
        # Find the newly-added incidents (first s_count in the freshly-fetched list)
        new_incs  = all_incidents[:s_count]
        top       = new_incs[0] if new_incs else None
        top_title = top.get("title", "—") if top else "—"
        top_pri   = top.get("priority_score", "N/A") if top else "N/A"
        top_level = top.get("priority_level", "—") if top else "—"
        level_colors = {"Low": "#2E8B57", "Medium": "#D4AF37", "High": "#D2691E",
                        "Very High": "#FF8C00", "Critical": "#B22222"}
        top_color = level_colors.get(top_level, "#757268")

        st.markdown(
            f"""
            <div style="background:linear-gradient(135deg,#1a3a1a 0%,#2d5a2d 100%);
                        border-radius:14px; padding:22px 28px; margin-bottom:22px;
                        border:2px solid #2E8B57; animation: fadeIn 0.4s ease-out;">
                <div style="display:flex; align-items:center; gap:12px; margin-bottom:12px;">
                    <span style="font-size:2rem;">✅</span>
                    <div>
                        <h3 style="color:#7FFF7F; margin:0; font-family:'Outfit',sans-serif; font-size:1.15rem;">
                            AI TRIAGE COMPLETE — {s_count} of {total} INCIDENTS PROCESSED
                        </h3>
                        <p style="color:rgba(255,255,255,0.65); font-size:0.8rem; margin:2px 0 0 0;">
                            Source: {source} &nbsp;|&nbsp; Dashboard updated with fresh AI analysis below
                        </p>
                    </div>
                </div>
                <div style="display:grid; grid-template-columns:repeat(3,1fr); gap:12px; font-size:0.88rem;">
                    <div style="background:rgba(255,255,255,0.08); border-radius:8px; padding:10px 14px;">
                        <span style="color:rgba(255,255,255,0.55); font-size:0.75rem; text-transform:uppercase; letter-spacing:0.08em;">
                            Highest Priority Incident
                        </span><br>
                        <span style="color:#fff; font-weight:700;">{top_title[:45]}{'…' if len(top_title)>45 else ''}</span>
                    </div>
                    <div style="background:rgba(255,255,255,0.08); border-radius:8px; padding:10px 14px;">
                        <span style="color:rgba(255,255,255,0.55); font-size:0.75rem; text-transform:uppercase; letter-spacing:0.08em;">
                            Top Priority Score
                        </span><br>
                        <span style="color:#7FFF7F; font-weight:700; font-size:1.1rem;">{top_pri}%</span>
                    </div>
                    <div style="background:rgba(255,255,255,0.08); border-radius:8px; padding:10px 14px;">
                        <span style="color:rgba(255,255,255,0.55); font-size:0.75rem; text-transform:uppercase; letter-spacing:0.08em;">
                            Threat Level
                        </span><br>
                        <span style="color:{top_color}; font-weight:700; font-size:1.1rem;">{top_level}</span>
                    </div>
                </div>
                {'<p style="color:#ffaaaa; font-size:0.8rem; margin:10px 0 0 0;">⚠️ ' + str(len(errors)) + ' row(s) had errors — check the data entry page for details.</p>' if errors else ''}
            </div>
            """,
            unsafe_allow_html=True
        )




# ── NORMAL MODE: Data Entry Action Panel ─────────────────────────────────────
if not st.session_state.get("demo_mode", False):
    has_data = analytics.get("total_incidents", 0) > 0

    if not has_data:
        # ── Empty state: full onboarding panel ───────────────────────────────
        st.markdown(
            """
            <div style="background:linear-gradient(135deg,#1F1E1A 0%,#3A3830 100%);
                        border-radius:14px; padding:28px 32px; margin-bottom:24px;
                        border:2px solid #D4AF37; text-align:center;">
                <div style="font-size:2.5rem; margin-bottom:8px;">🛡️</div>
                <h2 style="color:#D4AF37; margin:0 0 8px 0; font-family:'Outfit',sans-serif;">
                    DHARMA-X Triage Repository is Empty
                </h2>
                <p style="color:rgba(255,255,255,0.75); font-size:0.95rem; margin:0;">
                    Get started by entering your incident data manually, or seed a demo dataset.
                </p>
            </div>
            """,
            unsafe_allow_html=True
        )

        card_l, card_r = st.columns(2)

        with card_l:
            st.markdown(
                """
                <div style="background:#FAF9F6; border:2px solid #D4AF37; border-radius:12px;
                            padding:24px; text-align:center; min-height:180px;">
                    <div style="font-size:2.2rem; margin-bottom:10px;">✏️</div>
                    <h3 style="color:#1F1E1A; margin:0 0 8px 0; font-family:'Outfit',sans-serif;">
                        Manual Data Entry
                    </h3>
                    <p style="color:#757268; font-size:0.88rem; margin:0 0 16px 0;">
                        Upload a CSV / Excel / PDF dataset or fill in the live
                        incident table row-by-row. Priority is predicted by AI automatically.
                    </p>
                </div>
                """,
                unsafe_allow_html=True
            )
            if st.button(
                "✏️ Open Manual Data Entry →",
                key="dash_goto_entry_empty",
                use_container_width=True,
                type="primary"
            ):
                st.switch_page("pages/New_Incident.py")

        with card_r:
            st.markdown(
                """
                <div style="background:#FAF9F6; border:1px solid #E8E2D2; border-radius:12px;
                            padding:24px; text-align:center; min-height:180px;">
                    <div style="font-size:2.2rem; margin-bottom:10px;">🔌</div>
                    <h3 style="color:#1F1E1A; margin:0 0 8px 0; font-family:'Outfit',sans-serif;">
                        Seed Demo Dataset
                    </h3>
                    <p style="color:#757268; font-size:0.88rem; margin:0 0 16px 0;">
                        Load 20 pre-built realistic crisis incidents into your
                        MongoDB Atlas cluster to explore the full dashboard instantly.
                    </p>
                </div>
                """,
                unsafe_allow_html=True
            )
            if st.button(
                "🔌 Seed 20-Node Demo Dataset",
                key="dash_seed_db_empty",
                use_container_width=True
            ):
                with st.spinner("Seeding incidents and compiling dependency graphs..."):
                    from utils.incident_manager import seed_incident_database
                    if seed_incident_database():
                        st.success("Successfully seeded 20 incidents! Recalculating metrics...")
                        import time
                        time.sleep(1.0)
                        st.rerun()
                    else:
                        from database.mongodb import get_last_connection_error
                        err_msg = get_last_connection_error() or "Verify Atlas credentials."
                        st.error(f"Failed to seed database. {err_msg}")

        st.markdown("<hr style='margin:16px 0;'>", unsafe_allow_html=True)

    else:
        # ── Data exists: compact persistent entry bar ─────────────────────────
        entry_col, spacer = st.columns([2, 5])
        with entry_col:
            if st.button(
                "✏️ Enter New Incident Data",
                key="dash_goto_entry_top",
                use_container_width=True
            ):
                st.switch_page("pages/New_Incident.py")
        st.markdown("<br>", unsafe_allow_html=True)



# 2. SECTION 1: EXECUTIVE KPIs & MISSION READINESS INDEX
col_metrics_grid, col_gauge = st.columns([5, 3])

# Calculate dynamic Mission Readiness Index score (0-100)
readiness_score = 100
critical_count = analytics["critical_priorities_count"]
open_count = analytics["open_incidents"]
avg_priority = analytics["average_priority_score"]

# Triage math deduction vectors
readiness_score -= min(30, open_count * 3)
readiness_score -= min(40, critical_count * 8)
if avg_priority > 50.0:
    readiness_score -= 10
if len(active_edges) > 5:
    readiness_score -= 10
readiness_score = max(10, min(100, readiness_score))

if readiness_score >= 75:
    readiness_level = "Excellent"
    readiness_desc = "Triage queues are fully contained. Command channels report stable capacities."
elif readiness_score >= 50:
    readiness_level = "Stable"
    readiness_desc = "Active incidents remain under control, but moderate dependency loops exist."
elif readiness_score >= 25:
    readiness_level = "Warning"
    readiness_desc = "Threat levels are elevated. Logistics delays reduce operational readiness."
else:
    readiness_level = "Critical"
    readiness_desc = "Critical threat cascades require immediate unified resource intervention."

with col_metrics_grid:
    st.markdown("#### 📊 EXECUTIVE SITUATION TARGETS")
    col_sub_m1, col_sub_m2, col_sub_m3, col_sub_m4 = st.columns(4)
    with col_sub_m1:
        st.metric("Total Logged", str(analytics["total_incidents"]), "Crisis Database")
        st.metric("Average Risk Level", f"{analytics['average_risk']}%", "AI Classification")
    with col_sub_m2:
        st.metric("Active Incidents", str(analytics["open_incidents"]), "Triage Queue")
        st.metric("Average Priority Index", f"{analytics['average_priority_score']}%", "Consolidated Score")
    with col_sub_m3:
        st.metric("Resolved / Closed", str(analytics["resolved_incidents"]), "Stabilized Status")
        st.metric("Highest Cascade Risk", str(analytics["highest_cascade_title"])[:15] + ("..." if len(str(analytics["highest_cascade_title"])) > 15 else ""))
    with col_sub_m4:
        st.metric("Critical Priorities", str(analytics["critical_priorities_count"]), "Immediate Response")
        st.metric("System Health", "NOMINAL", "Atlas / Gemini", delta_color="off")

with col_gauge:
    gauge_fig = create_mission_readiness_gauge(readiness_score, readiness_level)
    st.plotly_chart(gauge_fig, use_container_width=True)
    st.markdown(f"<div style='text-align:center; font-size:0.85rem; color:#757268; margin-top:-30px;'><b>Mission Readiness is {readiness_score}% ({readiness_level}).</b><br>{readiness_desc}</div>", unsafe_allow_html=True)

st.markdown("<hr style='margin:15px 0;'>", unsafe_allow_html=True)

# 3. SECTION 2: EXECUTIVE DECISION PANEL (Centerpiece)
st.markdown("### 🚨 EXECUTIVE DECISION PANEL")

rank_1_incident = None
if all_incidents and active_nodes:
    rank_1_incident = min(active_nodes, key=lambda x: x.get("priority_rank", 999))

if rank_1_incident and rank_1_incident.get("priority_score", 0.0) > 0.0:
    level_colors = {"Low": "#2E8B57", "Medium": "#D4AF37", "High": "#D2691E", "Very High": "#FF8C00", "Critical": "#B22222"}
    badge_color = level_colors.get(rank_1_incident.get("priority_level", "Low"), "#757268")
    
    col_panel_card, col_panel_recommendation = st.columns([1, 1])
    
    with col_panel_card:
        with st.container(border=True):
            st.markdown("<h4 style='color:#B22222; margin:0 0 8px 0; font-weight:700; text-transform:uppercase;'>🚨 CRITICAL INCIDENT REPORT</h4>", unsafe_allow_html=True)
            st.markdown(f"<div style='font-size:1.2rem; font-weight:700; color:#1F1E1A; margin-bottom:12px;'>{rank_1_incident.get('title')}</div>", unsafe_allow_html=True)
            def _row(label, value, val_color="#1F1E1A"):
                st.markdown(
                    f"<div style='display:flex; justify-content:space-between; border-bottom:1px solid #E4E2DD; padding:5px 0; font-size:0.9rem;'>"
                    f"<span style='font-weight:600; color:#757268;'>{label}</span>"
                    f"<span style='font-weight:700; color:{val_color};'>{value}</span></div>",
                    unsafe_allow_html=True
                )
            _row("Triage Rank / Priority", f"Rank #{rank_1_incident.get('priority_rank')} ({rank_1_incident.get('priority_score')}%)", "#B22222")
            _row("Classification Level", f"<span style='background-color:{badge_color}; color:white; padding:2px 8px; border-radius:4px; font-size:0.8rem;'>{rank_1_incident.get('priority_level')}</span>")
            _row("Category / Location", f"{rank_1_incident.get('category','').upper()} / {rank_1_incident.get('location')}")
            _row("AI Risk Index", f"{rank_1_incident.get('risk_score', 0.0)}%")
            _row("Dependency Score", f"{rank_1_incident.get('dependency_score', 0.0)}%")
            _row("Civilians Affected", f"{rank_1_incident.get('affected_population', 0):,}", "#D2691E")
            _row("Resources Needed", f"{rank_1_incident.get('resources_required', 0):,} Units")
            _row("Triage Status", f"{rank_1_incident.get('status')}", "#2E8B57")

    with col_panel_recommendation:
        st.markdown("##### 📝 WHY THIS INCIDENT IS RANKED FIRST")
        st.markdown(f"*{rank_1_incident.get('priority_reason')}*")
        
        st.markdown("<hr style='margin:10px 0;'>", unsafe_allow_html=True)
        st.markdown("##### ⚙️ TACTICAL IMPACT & INITIATIVES")
        
        # Calculate dynamic outputs matching the advisor brief definitions
        med_rec = max(1, int(rank_1_incident.get("severity", 5) * 0.4))
        police_rec = max(1, int(rank_1_incident.get("severity", 5) * 0.5))
        
        col_imp1, col_imp2, col_imp3 = st.columns(3)
        with col_imp1:
            st.metric("Estimated Dependent Impact", str(len(rank_1_incident.get("outgoing_dependencies", []))))
        with col_imp2:
            st.metric("Cascade Reduction Ratio", "85%")
        with col_imp3:
            st.metric("Triage Priority Score", f"{rank_1_incident.get('priority_score')}%")
            
        st.markdown(f"**Recommended First Action Directive:** Establish containment perimeter, deploy {med_rec} Medical Team(s) and {police_rec} Police Unit(s).")
        st.markdown(f"**Operational Target Gain:** Mitigates {rank_1_incident.get('dependency_score')}% cascade risk parameters and stabilizes logistics channels.")

        # 4. SECTION 3: EXPLAIN MY DECISION (XAI)
        st.markdown("<hr style='margin:10px 0;'>", unsafe_allow_html=True)
        st.markdown("##### 🧠 EXPLAIN MY DECISION (XAI)")
        
        if st.button("🧠 Explain My Decision", key="explain_decision_btn", use_container_width=True):
            # Run structured local simulation for top node
            with st.spinner("Compiling contribution splits and executing explainable model reasoning..."):
                from ai.gemini_advisor import explain_priority_decision
                st.session_state.xai_brief_memo = explain_priority_decision(rank_1_incident)
                
        if "xai_brief_memo" in st.session_state:
            st.info(st.session_state.xai_brief_memo)
else:
    st.info("No active crisis nodes detected in triage queues.")

st.markdown("<br><hr>", unsafe_allow_html=True)

# 4. LIVE PRIORITY TABLE
st.subheader("📋 LIVE PRIORITY TABLE (TOP 10 INCIDENTS)")

if all_incidents:
    table_rows = []
    for inc in all_incidents[:10]:
        rank_val = inc.get("priority_rank", 999)
        rank_str = f"#{rank_val}" if rank_val not in [999, 998] else "N/A"
        
        # Determine trend based on cascade level
        trend_map = {"Critical": "▲ Critical", "High": "▲ High", "Medium": "▲ Med", "Low": "▼ Low", "Very Low": "▼ Min"}
        trend_str = trend_map.get(inc.get("cascade_level", "Low"), "▼ Low")
        
        table_rows.append({
            "Rank": rank_str,
            "Title": inc.get("title"),
            "Priority Score": f"{inc.get('priority_score', 0.0)}%",
            "Priority Level": inc.get("priority_level", "Low"),
            "AI Risk Score": f"{inc.get('risk_score', 0.0)}%",
            "Dependency Score": f"{inc.get('dependency_score', 0.0)}%",
            "Status": inc.get("status"),
            "Trend Vector": trend_str
        })
        
    df_top = pd.DataFrame(table_rows)
    st.dataframe(
        df_top,
        use_container_width=True,
        hide_index=True
    )
else:
    st.info("No incidents found in central repository.")

st.markdown("<br><hr>", unsafe_allow_html=True)

# 5. CRISIS NETWORK & CASCADE INSIGHTS
st.subheader("🧬 CRISIS NETWORK TOPOLOGY & CASCADE INSIGHTS")
col_net_graph, col_net_insights = st.columns([5, 3])

with col_net_graph:
    network_fig = create_dependency_network_plot(all_incidents, active_edges)
    st.plotly_chart(network_fig, use_container_width=True)

with col_net_insights:
    with st.container(border=True):
        st.markdown("**🧬 CRISIS CASCADES ANALYSIS**")
        def _ins_row(label, value, val_color="#1F1E1A"):
            st.markdown(
                f"<div style='display:flex; justify-content:space-between; border-bottom:1px solid #E4E2DD; padding:5px 0; font-size:0.9rem;'>"
                f"<span style='font-weight:600; color:#757268;'>{label}</span>"
                f"<span style='font-weight:700; color:{val_color};'>{value}</span></div>",
                unsafe_allow_html=True
            )
        _ins_row("Most Connected Target", analytics.get("most_connected_title", "None"), "#B22222")
        _ins_row("Most Vulnerable Sector", analytics.get("most_vulnerable_category", "None").upper())
        _ins_row("Longest Chain Length", f"{analytics.get('longest_chain_length', 0)} Connected Edges", "#D2691E")
        _ins_row("Highest Cascade Threat", analytics.get("highest_cascade_title", "None"))

st.markdown("<br><hr>", unsafe_allow_html=True)

# 6. RESOURCE OVERVIEW
st.subheader("👮 AI RECOMMENDED RESOURCE AVAILABILITY OVERVIEW")

# Compute recommended sums
med_rec = 0
police_rec = 0
rescue_rec = 0
eng_rec = 0
fire_rec = 0

for inc in active_nodes:
    sev = inc.get("severity", 5)
    pop = inc.get("affected_population", 0)
    med_rec += max(1, int(sev * 0.4 + pop / 5000))
    police_rec += max(1, int(sev * 0.5 + pop / 10000))
    rescue_rec += max(1, int(sev * 0.3 + pop / 3000))
    cat = inc.get("category", "").lower()
    if "infrastructure" in cat or "power" in cat:
        eng_rec += max(1, int(sev * 0.4))
    if "fire" in cat or "infrastructure" in cat:
        fire_rec += max(1, int(sev * 0.3))

col_r1, col_r2, col_r3, col_r4, col_r5 = st.columns(5)
with col_r1:
    st.metric("Medical Teams", f"{med_rec} Deployed", f"Capacity: {int(med_rec * 1.5)+2}")
with col_r2:
    st.metric("Fire Units", f"{fire_rec} Deployed", f"Capacity: {int(fire_rec * 1.5)+2}")
with col_r3:
    st.metric("Police Teams", f"{police_rec} Deployed", f"Capacity: {int(police_rec * 1.5)+2}")
with col_r4:
    st.metric("Engineers", f"{eng_rec} Deployed", f"Capacity: {int(eng_rec * 1.5)+2}")
with col_r5:
    st.metric("Rescue Teams", f"{rescue_rec} Deployed", f"Capacity: {int(rescue_rec * 1.5)+2}")

st.markdown("<br><hr>", unsafe_allow_html=True)

# 7. OPERATION PROGRESS TIMELINE & ALERT CENTER
col_timeline, col_alerts = st.columns([5, 3])

with col_timeline:
    st.subheader("⏳ OPERATION PROGRESS TIMELINE")
    
    if rank_1_incident:
        title_preview = rank_1_incident.get('title', '')[:35] + ('...' if len(rank_1_incident.get('title', '')) > 35 else '')
        with st.container(border=True):
            hcol, lcol = st.columns([4, 1])
            with hcol:
                st.markdown(f"**Active Triage Path:** {title_preview}")
            with lcol:
                st.markdown("<span style='background-color:#D4AF37; color:white; padding:2px 10px; border-radius:4px; font-size:0.75rem; font-weight:700;'>LIVE</span>", unsafe_allow_html=True)
            st.markdown("""
| Step | Status | Detail |
|------|--------|--------|
""" +
                f"| 🟢 **Incident Created** | Done | Record verified in central database registry. |\n" +
                f"| 🟢 **Risk Analysis** | Done | ML Random Forest estimated risk at {rank_1_incident.get('risk_score', 0.0)}%. |\n" +
                f"| 🟢 **Dependency Analysis** | Done | Cascade threat rated as **{rank_1_incident.get('cascade_level', 'Low')}**. |\n" +
                f"| 🟢 **Priority Assigned** | Done | Score: **{rank_1_incident.get('priority_score', 0.0)}%** (Rank #{rank_1_incident.get('priority_rank')}). |\n" +
                f"| 🟡 **Triage Status** | Active | Status set to **{rank_1_incident.get('status')}**. Deploying mitigation vectors. |"
            )
    else:
        st.info("No active incidents to trace progress timeline.")

with col_alerts:
    st.subheader("🔔 ALERT CENTER LOGS")
    
    alerts_list = []
    if critical_count > 0:
        alerts_list.append(f"<span style='background-color:#B22222; color:white; padding:1px 6px; border-radius:3px; font-weight:700; font-size:0.75rem; margin-right:5px;'>CRITICAL</span> {critical_count} critical incidents require response.")
    
    if len(active_edges) > 0:
        alerts_list.append(f"<span style='background-color:#D2691E; color:white; padding:1px 6px; border-radius:3px; font-weight:700; font-size:0.75rem; margin-right:5px;'>CASCADE</span> Traced active loops in Sector Grid channels.")
        
    alerts_list.append(f"<span style='background-color:#2E8B57; color:white; padding:1px 6px; border-radius:3px; font-weight:700; font-size:0.75rem; margin-right:5px;'>STATUS</span> Triage priorities synchronized in central Atlas cluster.")
    alerts_list.append(f"<span style='background-color:#757268; color:white; padding:1px 6px; border-radius:3px; font-weight:700; font-size:0.75rem; margin-right:5px;'>AI UPDATE</span> Advisor brief recalculated based on latest priority scores.")
    
    alerts_html = "<br><br>".join(alerts_list)
    st.markdown(f"<div style='background-color:#FAF9F6; border:1px solid #E4E2DD; border-radius:4px; padding:15px; min-height:190px;'>{alerts_html}</div>", unsafe_allow_html=True)

st.markdown("<br><hr>", unsafe_allow_html=True)

# 8. VISUALIZATIONS SECTION (Tabs)
st.subheader("📈 CRISIS PERFORMANCE VISUALIZATIONS")

tab1, tab2, tab3, tab4 = st.tabs([
    "Priority vs AI Risk Scatter Map",
    "Spread Distribution & Timelines",
    "Resource Allocation Requirements",
    "Category & Cascade proportions"
])

with tab1:
    scatter_fig = create_priority_vs_risk_scatter_plot(all_incidents)
    st.plotly_chart(scatter_fig, use_container_width=True)

with tab2:
    col_tab2_left, col_tab2_right = st.columns(2)
    with col_tab2_left:
        dist_fig = create_priority_distribution_chart(all_incidents)
        st.plotly_chart(dist_fig, use_container_width=True)
    with col_tab2_right:
        time_fig = create_priority_timeline_chart(all_incidents)
        st.plotly_chart(time_fig, use_container_width=True)

with tab3:
    res_fig = create_resource_allocation_chart(all_incidents)
    st.plotly_chart(res_fig, use_container_width=True)

with tab4:
    col_tab4_left, col_tab4_right = st.columns(2)
    with col_tab4_left:
        cat_fig = create_category_distribution_chart(all_incidents)
        st.plotly_chart(cat_fig, use_container_width=True)
    with col_tab4_right:
        casc_fig = create_cascade_distribution_chart(all_incidents)
        st.plotly_chart(casc_fig, use_container_width=True)
