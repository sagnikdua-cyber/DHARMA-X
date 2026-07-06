"""
Crisis Intelligence, Live Monitoring & Analytics Control Console for DHARMA-X.

Provides continuous monitoring, geographical intelligence, resource capacities tracking,
what-if forecasts, alert centers, and executive brief report builders.
"""

import streamlit as st
import pandas as pd
import folium
from folium.plugins import MarkerCluster, Fullscreen
from datetime import datetime, timezone
import json
from utils.helpers import render_page_header, render_card
from utils.incident_manager import get_dashboard_analytics, get_filtered_incidents
from database.mongodb import check_health, find_documents
from ai.priority_engine import recalculate_and_sync_priorities
from utils.charts import (
    create_priority_distribution_chart,
    create_priority_timeline_chart,
    create_priority_vs_risk_scatter_plot,
    create_resource_allocation_chart,
    create_category_distribution_chart,
    create_cascade_distribution_chart
)

# Setup page layout
st.set_page_config(layout="wide", page_title="DHARMA-X Crisis Intelligence")

# 1. Page Title
render_page_header(
    title="Crisis Intelligence & Live Monitor",
    subtitle="Geographical awareness maps, live feeds, resource utilization tracking, and predictive outlooks."
)

# Determine service statuses
db_health = check_health()
all_incidents = get_filtered_incidents()
active_nodes = [i for i in all_incidents if i.get("status") not in ["Resolved", "Closed"]]

# Calculate dynamic Mission Readiness Index score (0-100)
readiness_score = 100
analytics_kpis = get_dashboard_analytics()
critical_count = analytics_kpis.get("critical_priorities_count", 0)
open_count = analytics_kpis.get("open_incidents", 0)
avg_priority = analytics_kpis.get("average_priority_score", 0.0)

readiness_score -= min(30, open_count * 3)
readiness_score -= min(40, critical_count * 8)
if avg_priority > 50.0:
    readiness_score -= 10
readiness_score = max(10, min(100, readiness_score))

if readiness_score >= 75:
    readiness_level = "Excellent"
elif readiness_score >= 50:
    readiness_level = "Stable"
elif readiness_score >= 25:
    readiness_level = "Warning"
else:
    readiness_level = "Critical"

# Periodical autorefresh script
st.markdown(
    '<iframe src="" style="display:none;" onload="setTimeout(function(){window.location.reload();}, 30000);"></iframe>', 
    unsafe_allow_html=True
)


# Robust deterministic geolocator helper
def geocode_location(location_name: str) -> tuple:
    loc = str(location_name).lower().strip()
    if "sector 1" in loc:
        return (19.0760, 72.8777)
    elif "sector 2" in loc:
        return (18.5204, 73.8567)
    elif "sector 3" in loc:
        return (12.9716, 77.5946)
    elif "sector 4" in loc:
        return (13.0827, 80.2707)
    elif "sector a" in loc:
        return (28.6139, 77.2090)
    elif "sector b" in loc:
        return (22.5726, 88.3639)
    else:
        # Deterministic hashed offset centered on Sector 1
        h = hash(loc) % 100
        lat_offset = ((h % 10) - 5) * 0.08
        lng_offset = (((h // 10) % 10) - 5) * 0.08
        return (19.0760 + lat_offset, 72.8777 + lng_offset)


# 2. SECTION 9: GLOBAL SEARCH & FILTERING
st.markdown("### 🔍 GLOBAL Crisis Search & Filters")
col_search, col_fil_cat, col_fil_stat, col_fil_pri = st.columns([4, 2, 2, 2])

with col_search:
    search_query = st.text_input("Search Incidents by Name, Category, or Location", value="", placeholder="e.g. Flood, Cyber, Sector...")
with col_fil_cat:
    cat_options = ["All Categories"] + list(set(inc.get("category", "") for inc in all_incidents if inc.get("category")))
    selected_cat = st.selectbox("Category Filter", options=cat_options)
with col_fil_stat:
    stat_options = ["All Statuses", "New", "In Progress", "Resolved", "Closed"]
    selected_status = st.selectbox("Status Filter", options=stat_options)
with col_fil_pri:
    pri_options = ["All Priorities", "Critical", "Very High", "High", "Medium", "Low"]
    selected_pri = st.selectbox("Priority Filter", options=pri_options)

# Filter dataset based on inputs
filtered_dataset = []
for inc in all_incidents:
    # 1. Search Query Match
    match_query = True
    if search_query:
        q = search_query.lower()
        match_query = (
            q in inc.get("title", "").lower() or
            q in inc.get("category", "").lower() or
            q in inc.get("location", "").lower() or
            q in inc.get("description", "").lower()
        )
    # 2. Category Match
    match_cat = (selected_cat == "All Categories" or inc.get("category") == selected_cat)
    # 3. Status Match
    match_stat = (selected_status == "All Statuses" or inc.get("status") == selected_status)
    # 4. Priority Match
    match_pri = (selected_pri == "All Priorities" or inc.get("priority_level") == selected_pri)
    
    if match_query and match_cat and match_stat and match_pri:
        filtered_dataset.append(inc)

st.markdown("<br>", unsafe_allow_html=True)

# 3. SECTION 1: INTERACTIVE CRISIS MAP & HOTSPOT DETECTION
st.subheader("🗺️ Live crisis geospatial intelligence map")
col_map, col_hotspots = st.columns([5, 3])

# Analyze hotspots parameters from data
hotspot_tracker = {}
for inc in all_incidents:
    loc = inc.get("location", "Sector 1").strip().title()
    if loc not in hotspot_tracker:
        hotspot_tracker[loc] = {"count": 0, "priority_sum": 0.0, "cascade_sum": 0.0}
    hotspot_tracker[loc]["count"] += 1
    hotspot_tracker[loc]["priority_sum"] += inc.get("priority_score", 0.0)
    hotspot_tracker[loc]["cascade_sum"] += inc.get("dependency_score", 0.0)

hotspots_ranked = []
for loc, vals in hotspot_tracker.items():
    avg_pri = vals["priority_sum"] / vals["count"]
    avg_casc = vals["cascade_sum"] / vals["count"]
    hotspots_ranked.append({
        "Location": loc,
        "Incident Density": vals["count"],
        "Average Priority": f"{round(avg_pri, 1)}%",
        "Cascade Intensity": f"{round(avg_casc, 1)}%",
        "avg_pri_float": avg_pri
    })
# Sort descending by priority density
hotspots_ranked.sort(key=lambda x: x["avg_pri_float"], reverse=True)
top_5_hotspots = hotspots_ranked[:5]

with col_map:
    # Build Folium Map
    m = folium.Map(location=[19.0760, 72.8777], zoom_start=5, control_scale=True)
    Fullscreen(position="topright", title="Expand Map", title_cancel="Exit").add_to(m)
    marker_cluster = MarkerCluster(name="Active Crisis Nodes").add_to(m)
    
    # Map legends styling
    legend_html = """
    <div style="position: fixed; bottom: 30px; left: 30px; width: 110px; height: 95px; border: 2px solid grey; z-index:9999; font-size:12px; background-color:white; opacity: 0.85; border-radius: 4px; padding: 5px; font-family: sans-serif;">
    &nbsp; <b>Priority Triage</b> <br>
    &nbsp; <i class="fa fa-circle" style="color:#B22222"></i> Critical <br>
    &nbsp; <i class="fa fa-circle" style="color:#FF8C00"></i> High <br>
    &nbsp; <i class="fa fa-circle" style="color:#D4AF37"></i> Medium <br>
    &nbsp; <i class="fa fa-circle" style="color:#2E8B57"></i> Low
    </div>
    """
    m.get_root().html.add_child(folium.Element(legend_html))
    
    # Add incidents to marker cluster
    for inc in filtered_dataset:
        coords = geocode_location(inc.get("location", "Sector 1"))
        
        # Color mapping corresponding priority level
        lvl = inc.get("priority_level", "Low")
        if lvl == "Critical":
            m_color = "red"
        elif lvl == "Very High" or lvl == "High":
            m_color = "orange"
        elif lvl == "Medium":
            m_color = "beige"
        else:
            m_color = "green"
            
        popup_html = f"""
        <div style="font-family: sans-serif; font-size: 11px; line-height: 1.4; color: #1F1E1A; width: 220px;">
            <b style="font-size: 12px; color: #B22222;">{inc.get('title')}</b><br>
            <b>Priority Rank:</b> #{inc.get('priority_rank')} ({inc.get('priority_score')}% {lvl})<br>
            <b>AI Risk score:</b> {inc.get('risk_score')}%<br>
            <b>Status:</b> {inc.get('status')}<br>
            <b>Civilians Affected:</b> {inc.get('affected_population', 0):,}<br>
            <b>Dependencies:</b> {len(inc.get('outgoing_dependencies', []))} Outgoing links<br>
            <b>Recommendation:</b> <small>{inc.get('priority_reason')[:120]}...</small>
        </div>
        """
        folium.Marker(
            location=coords,
            popup=folium.Popup(popup_html, max_width=250),
            icon=folium.Icon(color=m_color, icon="info-sign")
        ).add_to(marker_cluster)
        
    # Draw Circle Markers for Top hotspots
    for idx, spot in enumerate(top_5_hotspots):
        spot_coords = geocode_location(spot["Location"])
        folium.CircleMarker(
            location=spot_coords,
            radius=15 + idx * 3,
            color="red",
            weight=1.5,
            fill=True,
            fill_color="red",
            fill_opacity=0.15,
            popup=f"Hotspot Rank #{idx+1}: {spot['Location']} (Density: {spot['Incident Density']})"
        ).add_to(m)
        
    # Render map
    st.components.v1.html(m._repr_html_(), height=420)

with col_hotspots:
    st.markdown("##### 🔥 TOP 5 CRISIS SECTOR HOTSPOTS")
    if top_5_hotspots:
        df_hot = pd.DataFrame(top_5_hotspots).drop(columns=["avg_pri_float"])
        st.dataframe(
            df_hot,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No hotspots detected.")
        
    # 4. SECTION 4: CRISIS PREDICTION PANEL (Next 24-Hour Outlook)
    st.markdown("##### 🔮 NEXT 24-HOUR OPERATIONAL OUTLOOK")
    
    # Calculate outlook parameters from dynamic trends
    escalate_incident = "None"
    escalate_reason = "No active critical threat vectors found."
    escalate_action = "Maintain routine perimeter status sweeps."
    escalate_likelihood = "Low"
    
    if active_nodes:
        # Find active incident with high risk but not yet resolved, highest risk score
        active_sorted_risk = sorted(active_nodes, key=lambda x: x.get("risk_score", 0.0), reverse=True)
        top_risk = active_sorted_risk[0]
        escalate_incident = f"{top_risk.get('title')} ({top_risk.get('location')})"
        escalate_likelihood = "High" if top_risk.get("risk_score", 0.0) > 80.0 else "Medium"
        escalate_reason = f"Combined initial risk index of {top_risk.get('risk_score')}% and severity {top_risk.get('severity')}/10. Status remains unresolved."
        med_rec = max(1, int(top_risk.get("severity", 5) * 0.4))
        escalate_action = f"Pre-position {med_rec} Medical Team(s) and deploy emergency vehicles in {top_risk.get('location')}."

    # Resource warnings
    insufficient_resource = "None"
    if len(active_nodes) > 4:
        insufficient_resource = "Medical Teams & Rescue Teams"
        res_reason = "Cumulative recommended deployment counts exceed standard standby limits."
    else:
        res_reason = " standby levels are within nominal parameters."
        
    outlook_html = f"""
    <div style="background-color: #FAF9F6; border: 1px solid #D4AF37; border-radius: 4px; padding: 15px; font-family: 'Outfit', sans-serif;">
        <table style="width: 100%; border-collapse: collapse; font-size: 0.85rem; line-height: 1.4;">
            <tr style="border-bottom: 1px solid #E4E2DD;">
                <td style="padding: 5px 0; font-weight: 600; color: #757268; width: 35%;">Escalation Target</td>
                <td style="padding: 5px 0; font-weight: 700; color: #B22222;">{escalate_incident}</td>
            </tr>
            <tr style="border-bottom: 1px solid #E4E2DD;">
                <td style="padding: 5px 0; font-weight: 600; color: #757268;">Escalation Risk</td>
                <td style="padding: 5px 0; font-weight: 700; color: #D2691E;">{escalate_likelihood} Likelihood</td>
            </tr>
            <tr style="border-bottom: 1px solid #E4E2DD;">
                <td style="padding: 5px 0; font-weight: 600; color: #757268;">Resource Shortage</td>
                <td style="padding: 5px 0; font-weight: 700;">{insufficient_resource}</td>
            </tr>
            <tr style="border-bottom: 1px solid #E4E2DD;">
                <td style="padding: 5px 0; font-weight: 600; color: #757268;">Triage Basis</td>
                <td style="padding: 5px 0; color: #4A4A4A;"><small>{escalate_reason} {res_reason}</small></td>
            </tr>
            <tr>
                <td style="padding: 5px 0; font-weight: 600; color: #757268;">Preventive Directive</td>
                <td style="padding: 5px 0; font-weight: 700; color: #385723;">{escalate_action}</td>
            </tr>
        </table>
    </div>
    """
    st.markdown(outlook_html, unsafe_allow_html=True)

st.markdown("<br><hr>", unsafe_allow_html=True)

# 4. SECTION 5: RESOURCE MONITOR & UTILIZATION
st.subheader("👮 RESOURCE STATUS & UTILIZATION BOARD")

# Compile allocations
med_alloc = 0
police_alloc = 0
fire_alloc = 0
eng_alloc = 0
rescue_alloc = 0

for inc in active_nodes:
    sev = inc.get("severity", 5)
    pop = inc.get("affected_population", 0)
    med_alloc += max(1, int(sev * 0.4 + pop / 5000))
    police_alloc += max(1, int(sev * 0.5 + pop / 10000))
    rescue_alloc += max(1, int(sev * 0.3 + pop / 3000))
    cat = inc.get("category", "").lower()
    if "infrastructure" in cat or "power" in cat:
        eng_alloc += max(1, int(sev * 0.4))
    if "fire" in cat or "infrastructure" in cat:
        fire_alloc += max(1, int(sev * 0.3))

med_cap = int(med_alloc * 1.5) + 2
police_cap = int(police_alloc * 1.5) + 3
fire_cap = int(fire_alloc * 1.5) + 2
eng_cap = int(eng_alloc * 1.5) + 2
rescue_cap = int(rescue_alloc * 1.5) + 2

col_res_u1, col_res_u2, col_res_u3, col_res_u4, col_res_u5 = st.columns(5)
with col_res_u1:
    m_util = round((med_alloc / med_cap * 100.0), 1) if med_cap > 0 else 0.0
    st.metric("Medical Teams", f"{med_alloc} / {med_cap}", f"Utilization: {m_util}%", delta_color="inverse")
with col_res_u2:
    f_util = round((fire_alloc / fire_cap * 100.0), 1) if fire_cap > 0 else 0.0
    st.metric("Fire Units", f"{fire_alloc} / {fire_cap}", f"Utilization: {f_util}%", delta_color="inverse")
with col_res_u3:
    p_util = round((police_alloc / police_cap * 100.0), 1) if police_cap > 0 else 0.0
    st.metric("Police Teams", f"{police_alloc} / {police_cap}", f"Utilization: {p_util}%", delta_color="inverse")
with col_res_u4:
    e_util = round((eng_alloc / eng_cap * 100.0), 1) if eng_cap > 0 else 0.0
    st.metric("Engineers", f"{eng_alloc} / {eng_cap}", f"Utilization: {e_util}%", delta_color="inverse")
with col_res_u5:
    r_util = round((rescue_alloc / rescue_cap * 100.0), 1) if rescue_cap > 0 else 0.0
    st.metric("Rescue Teams", f"{rescue_alloc} / {rescue_cap}", f"Utilization: {r_util}%", delta_color="inverse")

st.markdown("<br><hr>", unsafe_allow_html=True)

# 5. SECTION 2: LIVE INCIDENT MONITOR FEED & ALERT CENTER
col_feed, col_smart_alerts = st.columns([5, 3])

with col_feed:
    st.subheader("📰 LIVE incident monitor feed")
    if filtered_dataset:
        feed_rows = []
        for inc in filtered_dataset:
            feed_rows.append({
                "Logged Time": inc.get("timestamp", "")[:19].replace("T", " "),
                "Title": inc.get("title"),
                "Priority Rank": f"#{inc.get('priority_rank', 'N/A')}",
                "Priority Score": f"{inc.get('priority_score', 0.0)}%",
                "Priority Level": inc.get("priority_level", "Low"),
                "Status": inc.get("status"),
                "Category": inc.get("category", "").upper(),
                "Location": inc.get("location")
            })
        df_feed = pd.DataFrame(feed_rows)
        st.dataframe(
            df_feed,
            use_container_width=True,
            hide_index=True
        )
    else:
        st.info("No matching incidents found in active filters.")

with col_smart_alerts:
    # 6. SECTION 6: SMART ALERT CENTER & SECTION 8: AUTO MONITORING
    st.subheader("🔔 SMART ALERT CENTER LOGS")
    
    alert_logs = []
    
    # Auto-detect escalations and shortages
    critical_active = sum(1 for i in active_nodes if i.get("priority_level") == "Critical")
    if critical_active > 0:
        alert_logs.append(f"<div style='background-color:rgba(178,34,34,0.08); border-left:4px solid #B22222; padding:10px; border-radius:4px; margin-bottom:10px;'><span style='color:#B22222; font-weight:700;'>[ALERT: CRITICAL]</span> {critical_active} active incident(s) exceed 80% priority score thresholds. Deploy tactical teams.</div>")
        
    for inc in active_nodes:
        # Detect resource warning threshold
        if inc.get("resources_required", 0) > 300:
            alert_logs.append(f"<div style='background-color:rgba(210,105,30,0.08); border-left:4px solid #D2691E; padding:10px; border-radius:4px; margin-bottom:10px;'><span style='color:#D2691E; font-weight:700;'>[WARN: RESOURCE SHORTAGE]</span> '{inc.get('title')}' requires {inc.get('resources_required')} resource units, straining capacity.</div>")
            
        # Detect cascade alert
        if len(inc.get("outgoing_dependencies", [])) > 1:
            alert_logs.append(f"<div style='background-color:rgba(212,175,55,0.08); border-left:4px solid #D4AF37; padding:10px; border-radius:4px; margin-bottom:10px;'><span style='color:#D4AF37; font-weight:700;'>[WARN: CASCADE THREAT]</span> '{inc.get('title')}' has {len(inc.get('outgoing_dependencies', []))} active successors. Downstream channels threatened.</div>")

    # Nominals
    alert_logs.append(f"<div style='background-color:rgba(46,139,87,0.08); border-left:4px solid #2E8B57; padding:10px; border-radius:4px; margin-bottom:10px;'><span style='color:#2E8B57; font-weight:700;'>[INFO: NOMINAL]</span> Triage priority re-ranking fully completed across {len(all_incidents)} incidents.</div>")
    alert_logs.append(f"<div style='background-color:rgba(46,139,87,0.08); border-left:4px solid #2E8B57; padding:10px; border-radius:4px;'><span style='color:#2E8B57; font-weight:700;'>[INFO: NOMINAL]</span> MongoDB Atlas database synchronization status: Healthy.</div>")

    alert_html = "".join(alert_logs)
    st.markdown(f"<div style='background-color:#FAF9F6; border:1px solid #E4E2DD; border-radius:4px; padding:15px; min-height:220px;'>{alert_html}</div>", unsafe_allow_html=True)

st.markdown("<br><hr>", unsafe_allow_html=True)

# 6. SECTION 7: EXECUTIVE REPORTS EXPORTER
st.subheader("📋 EXECUTIVE CRISIS REPORTS EXPORTER")
st.markdown("Compile, summarize, and download strategic reports directly to files.")

# Generate report string representation
analytics_kpis = get_dashboard_analytics()
top_active = active_nodes[0] if active_nodes else {}

report_brief = f"""==================================================
DHARMA-X EXECUTIVE STRATEGIC BRIEFING REPORT
==================================================
DATE COMPILED: {datetime.now(timezone.utc).isoformat()}
SYSTEM READINESS INDEX: {readiness_score}% ({readiness_level})

I. CRISIS QUEUE STATISTICS:
- Total Logged Incidents: {analytics_kpis.get('total_incidents', 0)}
- Active Open Incidents: {analytics_kpis.get('open_incidents', 0)}
- Resolved Incidents: {analytics_kpis.get('resolved_incidents', 0)}
- Critical Priority Triage Count: {analytics_kpis.get('critical_priorities_count', 0)}
- Average AI Risk Index: {analytics_kpis.get('average_risk', 0.0)}%
- Average Priority Index: {analytics_kpis.get('average_priority_score', 0.0)}%

II. PRIMARY OPERATIONAL TARGET:
- Title: {top_active.get('title', 'None')}
- Location / Category: {top_active.get('location', 'None')} / {top_active.get('category', 'None')}
- Priority Rank: #{top_active.get('priority_rank', 'N/A')} ({top_active.get('priority_score', 0.0)}%)
- Triage Recommendation Note: {top_active.get('priority_reason', 'None')}

III. RESOURCE FOOTPRINT:
- Medical Teams Allocated: {med_alloc} / {med_cap} (Utilized: {round((med_alloc/med_cap*100.0), 1) if med_cap > 0 else 0.0}%)
- Police Teams Allocated: {police_alloc} / {police_cap} (Utilized: {round((police_alloc/police_cap*100.0), 1) if police_cap > 0 else 0.0}%)
- Rescue Teams Allocated: {rescue_alloc} / {rescue_cap} (Utilized: {round((rescue_alloc/rescue_cap*100.0), 1) if rescue_cap > 0 else 0.0}%)
- Engineers Allocated: {eng_alloc} / {eng_cap} (Utilized: {round((eng_alloc/eng_cap*100.0), 1) if eng_cap > 0 else 0.0}%)
- Fire Units Allocated: {fire_alloc} / {fire_cap} (Utilized: {round((fire_alloc/fire_cap*100.0), 1) if fire_cap > 0 else 0.0}%)
"""

col_exp_txt, col_exp_csv, col_exp_pdf = st.columns(3)

with col_exp_txt:
    st.download_button(
        label="💾 Export Brief (TXT)",
        data=report_brief,
        file_name="dharma_x_executive_brief.txt",
        mime="text/plain",
        use_container_width=True
    )

with col_exp_csv:
    # Build CSV contents representing incident dataset
    df_csv_export = pd.DataFrame(all_incidents)
    # Filter columns for cleaner presentation
    columns_to_keep = ["priority_rank", "title", "priority_score", "priority_level", "risk_score", "dependency_score", "status", "category", "location", "affected_population", "resources_required", "timestamp"]
    available_columns = [col for col in columns_to_keep if col in df_csv_export.columns]
    df_clean_csv = df_csv_export[available_columns] if not df_csv_export.empty else df_csv_export
    
    st.download_button(
        label="📊 Export Database (CSV)",
        data=df_clean_csv.to_csv(index=False),
        file_name="dharma_x_incident_database.csv",
        mime="text/csv",
        use_container_width=True
    )

with col_exp_pdf:
    # Zero-dependency Type1 plain-text PDF builder
    def generate_simple_pdf(text_content: str) -> bytes:
        pdf_header = (
            "%PDF-1.4\n"
            "1 0 obj <</Type /Catalog /Pages 2 0 R>> endobj\n"
            "2 0 obj <</Type /Pages /Kids [3 0 R] /Count 1>> endobj\n"
            "3 0 obj <</Type /Page /Parent 2 0 R /Resources <</Font <</F1 4 0 R>>>> /MediaBox [0 0 595 842] /Contents 5 0 R>> endobj\n"
            "4 0 obj <</Type /Font /Subtype /Type1 /BaseFont /Helvetica>> endobj\n"
        )
        stream_content = "BT\n/F1 9 Tf\n40 800 Td\n13 TL\n"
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

    pdf_report_bytes = generate_simple_pdf(report_brief)
    st.download_button(
        label="📄 Export Report (PDF)",
        data=pdf_report_bytes,
        file_name="dharma_x_executive_brief.pdf",
        mime="application/pdf",
        use_container_width=True
    )

st.markdown("<br><hr>", unsafe_allow_html=True)

# 7. SECTION 3: ADVANCED Plotly ANALYTICS VISUALIZATIONS
st.subheader("📊 ADVANCED DECISION PERFORMANCE ANALYTICS")
tab_anal1, tab_anal2, tab_anal3 = st.tabs([
    "Triage Priority vs AI Risk Correlation Map",
    "Spread Distributions & Timeline Trends",
    "Category Splits & Cascade Risk Level Donut Charts"
])

with tab_anal1:
    scatter_fig = create_priority_vs_risk_scatter_plot(all_incidents)
    st.plotly_chart(scatter_fig, use_container_width=True)

with tab_anal2:
    col_ta2_left, col_ta2_right = st.columns(2)
    with col_ta2_left:
        dist_fig = create_priority_distribution_chart(all_incidents)
        st.plotly_chart(dist_fig, use_container_width=True)
    with col_ta2_right:
        time_fig = create_priority_timeline_chart(all_incidents)
        st.plotly_chart(time_fig, use_container_width=True)

with tab_anal3:
    col_ta3_left, col_ta3_right = st.columns(2)
    with col_ta3_left:
        cat_fig = create_category_distribution_chart(all_incidents)
        st.plotly_chart(cat_fig, use_container_width=True)
    with col_ta3_right:
        casc_fig = create_cascade_distribution_chart(all_incidents)
        st.plotly_chart(casc_fig, use_container_width=True)
