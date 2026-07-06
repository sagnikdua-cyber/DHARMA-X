"""
Charts Utility Module for DHARMA-X.

Generates beautiful, responsive Plotly visualizations matching the Crisis
Command Center theme (warm white backgrounds, charcoal labels, and golden accents).
Contains mock generator methods that return completed Plotly Figure objects.
"""

import math
import networkx as nx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from typing import Dict, Any, List
from utils.helpers import get_theme_colors


def create_priority_bar_chart(ranked_incidents: List[Dict[str, Any]]) -> go.Figure:
    """
    Creates a golden horizontal bar chart showing incident priority scores.

    Args:
        ranked_incidents (List[Dict[str, Any]]): List of incidents with 'title' and 'priority_score'.

    Returns:
        go.Figure: Styled Plotly figure.
    """
    colors = get_theme_colors()
    
    if not ranked_incidents:
        # Return empty placeholder chart
        fig = go.Figure()
        fig.add_annotation(text="No active incidents to plot", showarrow=False, font=dict(size=16))
        return fig

    # Load data into DataFrame
    df = pd.DataFrame(ranked_incidents)
    # Sort for chart presentation (lowest at top, highest at bottom for horizontal bar)
    df = df.sort_values(by="priority_score", ascending=True)

    fig = px.bar(
        df,
        x="priority_score",
        y="title",
        orientation="h",
        text="priority_score",
        labels={"priority_score": "Priority Score", "title": "Crisis Incident"},
        title="Active Incident Priority Rankings"
    )

    # Apply Command Center styling
    fig.update_traces(
        marker_color=colors["gold"],
        marker_line_color=colors["text"],
        marker_line_width=1,
        textposition="outside",
        cliponaxis=False
    )

    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_family="Outfit, sans-serif",
        font_color=colors["text"],
        title_font_size=18,
        title_font_color=colors["text"],
        xaxis=dict(
            showgrid=True,
            gridcolor=colors["border"],
            zeroline=False,
            range=[0, 110]
        ),
        yaxis=dict(
            showgrid=False,
            zeroline=False
        ),
        margin=dict(l=40, r=40, t=60, b=40),
        height=350
    )
    return fig


def create_severity_donut_chart(ranked_incidents: List[Dict[str, Any]]) -> go.Figure:
    """
    Creates a donut chart illustrating severity distribution.

    Args:
        ranked_incidents (List[Dict[str, Any]]): List of incidents.

    Returns:
        go.Figure: Styled Plotly figure.
    """
    colors = get_theme_colors()
    
    if not ranked_incidents:
        fig = go.Figure()
        fig.add_annotation(text="No incident data", showarrow=False)
        return fig

    df = pd.DataFrame(ranked_incidents)
    severity_counts = df["severity"].value_counts().reset_index()
    severity_counts.columns = ["severity", "count"]

    # Map colors
    color_map = {
        "critical": colors["alert_red"],
        "high": colors["alert_orange"],
        "medium": "#E4C052",  # Warm golden yellow
        "low": colors["alert_green"]
    }

    fig = px.pie(
        severity_counts,
        values="count",
        names="severity",
        hole=0.4,
        title="Severity Vector Analysis"
    )

    fig.update_traces(
        marker=dict(colors=[color_map.get(s, colors["gold"]) for s in severity_counts["severity"]]),
        textinfo="percent+label",
        hoverinfo="label+value"
    )

    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_family="Outfit, sans-serif",
        font_color=colors["text"],
        title_font_size=18,
        title_font_color=colors["text"],
        margin=dict(l=20, r=20, t=60, b=20),
        height=350,
        showlegend=False
    )
    return fig


def create_dependency_network_plot(incidents: List[Dict[str, Any]], dependencies: List[Dict[str, Any]]) -> go.Figure:
    """
    Generates a Plotly directed node-link network visualization using NetworkX spring layout.
    Node sizes represent dependency scores, and colors represent cascade levels.
    """
    colors = get_theme_colors()
    
    # Filter active incidents to construct layout
    active_incidents = [i for i in incidents if i.get("status") not in ["Resolved", "Closed"]]
    if not active_incidents:
        fig = go.Figure()
        fig.add_annotation(text="No active incidents in command queue.", showarrow=False, font=dict(size=16))
        # Style empty chart background
        fig.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_family="Outfit, sans-serif",
            font_color=colors["text"]
        )
        return fig

    # Build NetworkX DiGraph
    G = nx.DiGraph()
    for inc in active_incidents:
        G.add_node(inc["incident_id"], title=inc["title"], score=inc.get("dependency_score", 0.0))

    for edge in dependencies:
        G.add_edge(edge["source"], edge["target"], reason=edge["reason"], strength=edge["strength"])

    # Compute positions in 2D space using spring layout
    try:
        pos = nx.spring_layout(G, k=1.0/max(1, math.sqrt(len(G.nodes()))), seed=42)
    except Exception:
        # Fallback to circular layout if spring fails
        num_nodes = len(G.nodes())
        pos = {}
        for idx, node_id in enumerate(G.nodes()):
            angle = 2 * math.pi * idx / max(num_nodes, 1)
            pos[node_id] = (math.cos(angle), math.sin(angle))

    # 1. Edge Line Traces
    edge_x = []
    edge_y = []
    for edge in dependencies:
        src, tgt = edge["source"], edge["target"]
        if src in pos and tgt in pos:
            x0, y0 = pos[src]
            x1, y1 = pos[tgt]
            edge_x.extend([x0, x1, None])
            edge_y.extend([y0, y1, None])

    edge_trace = go.Scatter(
        x=edge_x, y=edge_y,
        line=dict(width=1.5, color="#D4AF37", dash="solid"),
        hoverinfo='none',
        mode='lines',
        showlegend=False
    )

    # 2. Edge Midpoints for hover labels
    mid_x = []
    mid_y = []
    mid_hover = []
    for edge in dependencies:
        src, tgt = edge["source"], edge["target"]
        if src in pos and tgt in pos:
            x0, y0 = pos[src]
            x1, y1 = pos[tgt]
            mid_x.append((x0 + x1) / 2.0)
            mid_y.append((y0 + y1) / 2.0)
            mid_hover.append(
                f"➔ {edge.get('reason')}<br>"
                f"From: {edge.get('source_title')} (Strength: {edge.get('strength')})<br>"
                f"To: {edge.get('target_title')}"
            )

    mid_edge_trace = go.Scatter(
        x=mid_x, y=mid_y,
        mode='markers',
        hoverinfo='text',
        hovertext=mid_hover,
        marker=dict(
            symbol='triangle-right',
            size=10,
            color="#D4AF37",
            line=dict(width=1, color=colors["text"])
        ),
        name="Cascades",
        showlegend=False
    )

    # 3. Node Traces (Group by Cascade Level to build Legend)
    node_groups = {
        "Critical": {"x": [], "y": [], "text": [], "size": [], "hover": [], "color": "#B22222"},
        "High": {"x": [], "y": [], "text": [], "size": [], "hover": [], "color": "#D2691E"},
        "Medium": {"x": [], "y": [], "text": [], "size": [], "hover": [], "color": "#D4AF37"},
        "Low": {"x": [], "y": [], "text": [], "size": [], "hover": [], "color": "#2E8B57"},
        "Very Low": {"x": [], "y": [], "text": [], "size": [], "hover": [], "color": "#2E8B57"}
    }

    for inc in active_incidents:
        n_id = inc["incident_id"]
        if n_id in pos:
            x, y = pos[n_id]
            score = inc.get("dependency_score", 0.0)
            level = inc.get("cascade_level", "Very Low")
            
            # Map size: base 16 + score scaling
            node_size = 18 + int(score * 0.35)
            
            group = level if level in node_groups else "Very Low"
            node_groups[group]["x"].append(x)
            node_groups[group]["y"].append(y)
            node_groups[group]["text"].append(inc["title"][:15] + "..." if len(inc["title"]) > 15 else inc["title"])
            node_groups[group]["size"].append(node_size)
            
            hover_details = (
                f"<b>{inc['title']}</b><br>"
                f"ID: <code>{n_id[:8]}</code><br>"
                f"Category: {inc.get('category', '').upper()}<br>"
                f"Cascade Risk: <b>{level}</b><br>"
                f"Dependency Score: {score}%<br>"
                f"Status: {inc.get('status')}"
            )
            node_groups[group]["hover"].append(hover_details)

    traces = [edge_trace, mid_edge_trace]
    
    # Add scatter trace for each level group to establish legend
    for level, group_data in node_groups.items():
        if not group_data["x"]:
            continue
            
        traces.append(go.Scatter(
            x=group_data["x"],
            y=group_data["y"],
            mode='markers+text',
            text=group_data["text"],
            textposition="bottom center",
            hoverinfo='text',
            hovertext=group_data["hover"],
            name=f"{level} Cascade",
            marker=dict(
                size=group_data["size"],
                color=group_data["color"],
                line=dict(width=1.5, color=colors["text"])
            ),
            showlegend=True
        ))

    fig = go.Figure(
        data=traces,
        layout=go.Layout(
            title=dict(
                text="Crisis Cascade Network Topology",
                font=dict(size=18, family="Outfit, sans-serif", color=colors["text"])
            ),
            showlegend=True,
            legend=dict(
                font=dict(family="Outfit, sans-serif", size=11, color=colors["text"]),
                bgcolor="rgba(250, 249, 246, 0.8)",
                bordercolor=colors["border"],
                borderwidth=1,
                orientation="h",
                yanchor="bottom",
                y=1.02,
                xanchor="right",
                x=1
            ),
            hovermode='closest',
            margin=dict(b=20, l=20, r=20, t=65),
            xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_family="Outfit, sans-serif",
            font_color=colors["text"]
        )
    )
    return fig


def create_risk_donut_chart(incidents: List[Dict[str, Any]]) -> go.Figure:
    """
    Creates a donut chart illustrating AI Risk Level distribution.

    Args:
        incidents (List[Dict[str, Any]]): List of incidents.

    Returns:
        go.Figure: Styled Plotly figure.
    """
    colors = get_theme_colors()
    
    if not incidents:
        fig = go.Figure()
        fig.add_annotation(text="No risk data", showarrow=False)
        return fig

    # Read risk levels. Default to "Unknown" if missing
    levels = [inc.get("risk_level", "Unknown") for inc in incidents]
    
    # Put in DataFrame
    df = pd.DataFrame({"risk_level": levels})
    level_counts = df["risk_level"].value_counts().reset_index()
    level_counts.columns = ["risk_level", "count"]

    # Map colors
    color_map = {
        "Critical": colors["alert_red"],
        "High": colors["alert_orange"],
        "Medium": "#E4C052",  # Warm golden yellow
        "Low": colors["alert_green"],
        "Unknown": "#757268"
    }

    fig = px.pie(
        level_counts,
        values="count",
        names="risk_level",
        hole=0.4,
        title="AI Risk Level Distribution"
    )

    fig.update_traces(
        marker=dict(colors=[color_map.get(l, colors["gold"]) for l in level_counts["risk_level"]]),
        textinfo="percent+label",
        hoverinfo="label+value"
    )

    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_family="Outfit, sans-serif",
        font_color=colors["text"],
        title_font_size=18,
        title_font_color=colors["text"],
        margin=dict(l=20, r=20, t=60, b=20),
        height=350,
        showlegend=False
    )
    return fig


def create_priority_distribution_chart(incidents: List[Dict[str, Any]]) -> go.Figure:
    """
    Creates a box/distribution plot illustrating Priority Score spreads.
    """
    colors = get_theme_colors()
    active_incidents = [i for i in incidents if i.get("status") not in ["Resolved", "Closed"]]

    if not active_incidents:
        fig = go.Figure()
        fig.add_annotation(text="No active priority data to distribute", showarrow=False)
        return fig

    df = pd.DataFrame(active_incidents)
    
    fig = px.box(
        df,
        y="priority_score",
        points="all",
        title="Priority Score Range Spread",
        labels={"priority_score": "Priority Triage Score (%)"}
    )

    fig.update_traces(
        marker_color=colors["gold"],
        line_color=colors["text"]
    )

    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_family="Outfit, sans-serif",
        font_color=colors["text"],
        title_font_size=18,
        margin=dict(l=40, r=20, t=60, b=40),
        height=350
    )
    return fig


def create_priority_timeline_chart(incidents: List[Dict[str, Any]]) -> go.Figure:
    """
    Creates a scatter trend timeline mapping Incident Priorities over logged dates.
    """
    colors = get_theme_colors()
    active_incidents = [i for i in incidents if i.get("status") not in ["Resolved", "Closed"]]

    if not active_incidents:
        fig = go.Figure()
        fig.add_annotation(text="No active timeline tracking data", showarrow=False)
        return fig

    df = pd.DataFrame(active_incidents)
    # Parse datetimes and sort chronological
    df["parsed_time"] = pd.to_datetime(df["timestamp"].str.replace("Z", ""))
    df = df.sort_values(by="parsed_time")

    fig = px.scatter(
        df,
        x="parsed_time",
        y="priority_score",
        text="title",
        title="Triage Priority Timeline Trend",
        labels={"parsed_time": "Logged Time", "priority_score": "Priority Score (%)"}
    )

    fig.update_traces(
        mode='lines+markers',
        marker=dict(size=10, color=colors["gold"], line=dict(width=1, color=colors["text"])),
        line=dict(width=2, color=colors["text"]),
        textposition="top center"
    )

    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_family="Outfit, sans-serif",
        font_color=colors["text"],
        title_font_size=18,
        xaxis=dict(showgrid=True, gridcolor=colors["border"]),
        yaxis=dict(showgrid=True, gridcolor=colors["border"]),
        margin=dict(l=40, r=20, t=60, b=40),
        height=350
    )
    return fig


def create_priority_vs_risk_scatter_plot(incidents: List[Dict[str, Any]]) -> go.Figure:
    """
    Scatter correlation plot mapping AI Risk Score against Priority Score.
    """
    colors = get_theme_colors()
    active_incidents = [i for i in incidents if i.get("status") not in ["Resolved", "Closed"]]

    if not active_incidents:
        fig = go.Figure()
        fig.add_annotation(text="No correlation parameters available", showarrow=False)
        return fig

    df = pd.DataFrame(active_incidents)

    # Defensively fill any missing columns so the chart never crashes on old/partial records
    if "risk_score" not in df.columns:
        df["risk_score"] = df.get("severity", pd.Series([5] * len(df))) * 9.5
    if "priority_score" not in df.columns:
        df["priority_score"] = 0.0
    if "cascade_level" not in df.columns:
        df["cascade_level"] = "Low"
    if "severity" not in df.columns:
        df["severity"] = 5
    df["risk_score"] = pd.to_numeric(df["risk_score"], errors="coerce").fillna(0.0)
    df["priority_score"] = pd.to_numeric(df["priority_score"], errors="coerce").fillna(0.0)
    df["severity"] = pd.to_numeric(df["severity"], errors="coerce").fillna(5).clip(lower=1)

    # Color mapping for legends
    color_map = {
        "Critical": colors["alert_red"],
        "High": colors["alert_orange"],
        "Medium": "#E4C052",
        "Low": colors["alert_green"],
        "Very Low": colors["alert_green"]
    }

    fig = px.scatter(
        df,
        x="risk_score",
        y="priority_score",
        size="severity",
        color="cascade_level",
        hover_name="title",
        color_discrete_map=color_map,
        title="Priority vs AI Risk Correlation Map",
        labels={
            "risk_score": "AI Risk Score (%)",
            "priority_score": "Consolidated Priority Score (%)",
            "cascade_level": "Cascade Risk"
        }
    )

    fig.update_traces(
        marker=dict(line=dict(width=1.5, color=colors["text"])),
        textposition="bottom center"
    )

    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_family="Outfit, sans-serif",
        font_color=colors["text"],
        title_font_size=18,
        xaxis=dict(showgrid=True, gridcolor=colors["border"], range=[0, 105]),
        yaxis=dict(showgrid=True, gridcolor=colors["border"], range=[0, 105]),
        margin=dict(l=40, r=20, t=60, b=40),
        height=350
    )
    return fig


def create_mission_readiness_gauge(score: float, level: str) -> go.Figure:
    """
    Creates a speedometer/gauge representing the Mission Readiness Index.
    """
    colors = get_theme_colors()
    
    # Map speedometer colors
    level_color_map = {
        "Excellent": colors["alert_green"],
        "Stable": "#D4AF37",
        "Warning": colors["alert_orange"],
        "Critical": colors["alert_red"]
    }
    needle_color = level_color_map.get(level, colors["gold"])

    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        domain={'x': [0, 1], 'y': [0, 1]},
        gauge={
            'axis': {'range': [0, 100], 'tickwidth': 1, 'tickcolor': colors["text"]},
            'bar': {'color': needle_color},
            'bgcolor': "white",
            'borderwidth': 2,
            'bordercolor': colors["border"],
            'steps': [
                {'range': [0, 25], 'color': 'rgba(178, 34, 34, 0.15)'},     # Red range
                {'range': [25, 50], 'color': 'rgba(210, 105, 30, 0.15)'},    # Orange range
                {'range': [50, 75], 'color': 'rgba(212, 175, 55, 0.15)'},    # Yellow range
                {'range': [75, 100], 'color': 'rgba(46, 139, 87, 0.15)'}     # Green range
            ],
            'threshold': {
                'line': {'color': "red", 'width': 4},
                'thickness': 0.75,
                'value': score
            }
        }
    ))

    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_family="Outfit, sans-serif",
        font_color=colors["text"],
        height=320,
        margin=dict(l=30, r=30, t=50, b=20)
    )
    return fig


def create_resource_allocation_chart(incidents: List[Dict[str, Any]]) -> go.Figure:
    """
    Contrasts total AI-Recommended vs Deployed Resource counts.
    """
    colors = get_theme_colors()
    active_incidents = [i for i in incidents if i.get("status") not in ["Resolved", "Closed"]]

    if not active_incidents:
        fig = go.Figure()
        fig.add_annotation(text="No active resource allocations", showarrow=False)
        return fig

    # Compute resource aggregates
    # For demo stability, we mock a reasonable baseline availability vs current recommended
    med_total = 0
    police_total = 0
    rescue_total = 0
    eng_total = 0
    fire_total = 0
    
    for inc in active_incidents:
        # Calculate mock recommended resources dynamically (consistent with AI Advisor)
        severity = inc.get("severity", 5)
        pop = inc.get("affected_population", 0)
        med_total += max(1, int(severity * 0.4 + pop / 5000))
        police_total += max(1, int(severity * 0.5 + pop / 10000))
        rescue_total += max(1, int(severity * 0.3 + pop / 3000))
        cat = inc.get("category", "").lower()
        if "infrastructure" in cat or "power" in cat:
            eng_total += max(1, int(severity * 0.4))
        if "fire" in cat or "infrastructure" in cat:
            fire_total += max(1, int(severity * 0.3))

    categories = ["Medical Teams", "Police Units", "Rescue Teams", "Engineers", "Fire Units"]
    recommended = [med_total, police_total, rescue_total, eng_total, fire_total]
    # Assume 1.5x availability capacity for visual contrast
    available = [int(r * 1.5) + 2 for r in recommended]

    fig = go.Figure(data=[
        go.Bar(name="Allocated / Recommended", x=categories, y=recommended, marker_color=colors["gold"]),
        go.Bar(name="Available Capacity", x=categories, y=available, marker_color="#C0C0C0")
    ])

    fig.update_layout(
        barmode='group',
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_family="Outfit, sans-serif",
        font_color=colors["text"],
        title="Resource Requirements Triage Chart",
        title_font_size=18,
        margin=dict(l=40, r=20, t=60, b=40),
        height=350,
        xaxis=dict(showgrid=True, gridcolor=colors["border"]),
        yaxis=dict(showgrid=True, gridcolor=colors["border"])
    )
    return fig


def create_category_distribution_chart(incidents: List[Dict[str, Any]]) -> go.Figure:
    """
    Renders a donut chart illustrating Incident Category splits.
    """
    colors = get_theme_colors()
    
    if not incidents:
        fig = go.Figure()
        fig.add_annotation(text="No incidents recorded", showarrow=False)
        return fig

    cats = [inc.get("category", "Other").title() for inc in incidents]
    df = pd.DataFrame({"category": cats})
    counts = df["category"].value_counts().reset_index()
    counts.columns = ["category", "count"]

    fig = px.pie(
        counts,
        values="count",
        names="category",
        hole=0.4,
        title="Crisis Category Distribution"
    )

    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_family="Outfit, sans-serif",
        font_color=colors["text"],
        title_font_size=18,
        margin=dict(l=20, r=20, t=60, b=20),
        height=350
    )
    return fig


def create_cascade_distribution_chart(incidents: List[Dict[str, Any]]) -> go.Figure:
    """
    Renders a donut chart illustrating Cascade Level proportions.
    """
    colors = get_theme_colors()
    
    if not incidents:
        fig = go.Figure()
        fig.add_annotation(text="No cascade data available", showarrow=False)
        return fig

    levels = [inc.get("cascade_level", "Very Low") for inc in incidents]
    df = pd.DataFrame({"cascade_level": levels})
    counts = df["cascade_level"].value_counts().reset_index()
    counts.columns = ["cascade_level", "count"]

    color_map = {
        "Critical": colors["alert_red"],
        "High": colors["alert_orange"],
        "Medium": "#E4C052",
        "Low": colors["alert_green"],
        "Very Low": "#757268"
    }

    fig = px.pie(
        counts,
        values="count",
        names="cascade_level",
        hole=0.4,
        title="Cascade Threat Level Proportions"
    )

    fig.update_traces(
        marker=dict(colors=[color_map.get(l, colors["gold"]) for l in counts["cascade_level"]]),
        textinfo="percent+label"
    )

    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_family="Outfit, sans-serif",
        font_color=colors["text"],
        title_font_size=18,
        margin=dict(l=20, r=20, t=60, b=20),
        height=350,
        showlegend=False
    )
    return fig
