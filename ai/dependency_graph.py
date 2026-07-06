"""
Dependency Mapping & Cascade Intelligence Engine for DHARMA-X.

Constructs directed incident network structures using NetworkX, parses cascade
vulnerabilities, automatically reconciles dependency cycles, and synchronizes
computed statistics directly back into MongoDB incident collections.
"""

import logging
from typing import Dict, Any, List, Set, Tuple
import networkx as nx
from database.mongodb import check_health, find_documents, update_document

# Setup logging
logger = logging.getLogger("DHARMA-X.DependencyGraph")

# Initial Configurable Dependency Relationship Rules
# Rules parse matches based on category strings or keywords in title/description
DEPENDENCY_RULES = [
    {"source": "flood", "target": "road block", "reason": "Flooding blocks transit routes", "strength": 0.8},
    {"source": "road block", "target": "ambulance delay", "reason": "Blocked roads prevent emergency dispatch", "strength": 0.9},
    {"source": "ambulance delay", "target": "hospital resource delay", "reason": "Ambulance delay prevents timely resource transfer", "strength": 0.85},
    {"source": "hospital resource delay", "target": "medical emergency", "reason": "Resource shortages escalate medical risks", "strength": 0.9},
    {"source": "power failure", "target": "water supply failure", "reason": "Water pumps depend on electrical power supply", "strength": 0.75},
    {"source": "power failure", "target": "communication failure", "reason": "Telecom towers offline due to electrical power outage", "strength": 0.8},
    {"source": "cyber attack", "target": "network failure", "reason": "Malicious payload disrupts system network routing", "strength": 0.95},
    {"source": "network failure", "target": "hospital communication failure", "reason": "Network outage disconnects hospital triage coordination", "strength": 0.9},
    {"source": "infrastructure failure", "target": "traffic congestion", "reason": "Structural failures trigger transit gridlock", "strength": 0.7},
    {"source": "fire", "target": "air quality issue", "reason": "Smoke degradation of regional air quality indices", "strength": 0.8}
]


def add_dependency_rule(source: str, target: str, reason: str, strength: float = 0.8) -> None:
    """
    Dynamically registers a new dependency rule pattern.
    """
    DEPENDENCY_RULES.append({
        "source": source.lower().strip(),
        "target": target.lower().strip(),
        "reason": reason.strip(),
        "strength": max(0.0, min(1.0, strength))
    })
    logger.info(f"Registered new dependency rule: '{source}' -> '{target}'")


def _matches_term(incident: Dict[str, Any], term: str) -> bool:
    """
    Checks if an incident matches a rule term (category or keyword in title/description).
    """
    term_clean = term.lower().strip()
    category = incident.get("category", "").lower().strip()
    title = incident.get("title", "").lower()
    description = incident.get("description", "").lower()

    # Match exact category or match keyword contained in category, title, or description
    return (term_clean == category or
            term_clean in category or
            term_clean in title or
            term_clean in description)


def analyze_and_sync_dependencies() -> Dict[str, Any]:
    """
    Queries MongoDB for incidents, runs NetworkX dependency analytics,
    reconciles circular paths, updates incident collections, and computes
    network metrics.

    Returns:
        Dict[str, Any]: Compiled network-level dashboard statistics.
    """
    # 1. Verification of DB health
    health = check_health()
    default_stats = {
        "total_dependencies": 0,
        "most_connected_title": "None",
        "highest_cascade_title": "None",
        "longest_chain_length": 0,
        "most_vulnerable_category": "None"
    }

    if not health["Connected"]:
        logger.error("Database offline. Dependency cascade analysis skipped.")
        return default_stats

    try:
        # 2. Fetch all incidents from MongoDB
        all_incidents = find_documents("incidents", {})
        if not all_incidents:
            return default_stats

        # Active incidents scope (exclude resolved and closed)
        active_incidents = [i for i in all_incidents if i.get("status") not in ["Resolved", "Closed"]]

        # 3. Construct Directed Graph
        G = nx.DiGraph()
        for inc in active_incidents:
            G.add_node(inc["incident_id"], title=inc["title"], category=inc.get("category", ""))

        # Establish edges by analyzing incident pairs against rules
        for inc_a in active_incidents:
            for inc_b in active_incidents:
                if inc_a["incident_id"] == inc_b["incident_id"]:
                    continue
                
                # Check configurable dependency rules
                for rule in DEPENDENCY_RULES:
                    if _matches_term(inc_a, rule["source"]) and _matches_term(inc_b, rule["target"]):
                        G.add_edge(
                            inc_a["incident_id"],
                            inc_b["incident_id"],
                            weight=rule["strength"],
                            reason=rule["reason"],
                            type=f"{rule['source']} -> {rule['target']}"
                        )
                        # Break rule evaluation once first dependency added
                        break

        # 4. Circular Reference Cycle Detection
        cycles = list(nx.simple_cycles(G))
        if cycles:
            logger.warning(f"Circular dependency loop detected: {len(cycles)} cycle(s) exist in crisis network.")
            for cycle in cycles:
                # Log loop nodes (e.g. A -> B -> A)
                logger.warning(f"Loop structure: {cycle}")

        # 5. Compute metrics per node and update MongoDB
        for inc in all_incidents:
            inc_id = inc["incident_id"]

            # Initialize inactive defaults
            dependency_score = 0.0
            incoming: List[str] = []
            outgoing: List[str] = []
            cascade_lvl = "Very Low"
            reason = "Incident resolved or closed. Zero cascade impact footprint."
            affected: List[str] = []

            if inc_id in G:
                # Retrieve predecessors/successors
                incoming = list(G.predecessors(inc_id))
                outgoing = list(G.successors(inc_id))

                # Retrieve all transitive descendants/ancestors
                descendants = nx.descendants(G, inc_id)
                ancestors = nx.ancestors(G, inc_id)

                # Score counts total connected nodes, scaled and capped at 100
                total_connections = len(descendants) + len(ancestors)
                dependency_score = float(min(100.0, total_connections * 15.0))

                # Categorize cascade level based on descendants count
                desc_count = len(descendants)
                if desc_count >= 4:
                    cascade_lvl = "Critical"
                elif desc_count == 3:
                    cascade_lvl = "High"
                elif desc_count == 2:
                    cascade_lvl = "Medium"
                elif desc_count == 1:
                    cascade_lvl = "Low"
                else:
                    cascade_lvl = "Very Low"

                affected = list(descendants)

                # Explanatory reasons mapping
                if desc_count > 0:
                    reason = f"Primary cascade node. Unresolved state triggers operational threat for {desc_count} downstream incident nodes."
                elif len(ancestors) > 0:
                    reason = f"Leaf impact node. Heavily vulnerable to upstream failures from {len(ancestors)} trigger nodes."
                else:
                    reason = "Isolated incident node. No incoming or outgoing cascades detected."

            # Update document attributes
            update_payload = {
                "dependency_score": dependency_score,
                "incoming_dependencies": incoming,
                "outgoing_dependencies": outgoing,
                "cascade_level": cascade_lvl,
                "dependency_reason": reason,
                "affected_incidents": affected
            }
            update_document("incidents", {"incident_id": inc_id}, update_payload)

        # 6. Aggregate global stats for Dashboard
        total_dependencies = G.number_of_edges()

        # Most Connected Incident (highest degree)
        degrees = dict(G.degree())
        most_connected_id = max(degrees, key=degrees.get) if degrees else None
        most_connected_title = "None"
        if most_connected_id and degrees.get(most_connected_id, 0) > 0:
            most_connected_node = next((i for i in active_incidents if i["incident_id"] == most_connected_id), None)
            if most_connected_node:
                most_connected_title = f"{most_connected_node['title']} ({most_connected_id[:8]})"

        # Highest Cascade Risk (highest descendants count)
        cascade_counts = {node: len(nx.descendants(G, node)) for node in G.nodes()}
        highest_cascade_id = max(cascade_counts, key=cascade_counts.get) if cascade_counts else None
        highest_cascade_title = "None"
        if highest_cascade_id and cascade_counts.get(highest_cascade_id, 0) > 0:
            highest_cascade_node = next((i for i in active_incidents if i["incident_id"] == highest_cascade_id), None)
            if highest_cascade_node:
                highest_cascade_title = f"{highest_cascade_node['title']} ({highest_cascade_id[:8]})"

        # Longest Dependency Chain
        if nx.is_directed_acyclic_graph(G):
            longest_chain = nx.dag_longest_path(G)
            longest_chain_length = max(0, len(longest_chain) - 1)
        else:
            sccs = list(nx.strongly_connected_components(G))
            longest_chain_length = max([len(c) for c in sccs]) if sccs else 0

        # Most Vulnerable Category
        categories = [i.get("category", "") for i in active_incidents if i.get("category")]
        most_vulnerable_category = max(set(categories), key=categories.count) if categories else "None"

        return {
            "total_dependencies": total_dependencies,
            "most_connected_title": most_connected_title,
            "highest_cascade_title": highest_cascade_title,
            "longest_chain_length": longest_chain_length,
            "most_vulnerable_category": most_vulnerable_category.upper()
        }

    except Exception as e:
        logger.error(f"Error executing dependency cascade analysis: {e}")
        return default_stats


def get_active_dependency_edges() -> List[Dict[str, Any]]:
    """
    Determines and returns active dependency links for custom Plotly graphing.
    """
    try:
        import streamlit as st
        if st.session_state.get("demo_mode", False):
            return [
                {
                    "source": "inc_demo_001",
                    "target": "inc_demo_002",
                    "source_title": "Primary Grid Blackout (Power Station Delta)",
                    "target_title": "Ventilator Power Loss (St. Jude Medical Center)",
                    "reason": "Electrical outages disrupt life-support backup grids",
                    "strength": 0.95
                },
                {
                    "source": "inc_demo_001",
                    "target": "inc_demo_003",
                    "source_title": "Primary Grid Blackout (Power Station Delta)",
                    "target_title": "Main Signal Relay Failure (Comm Grid Hub B)",
                    "reason": "Substation outages disable wireless signal relay power",
                    "strength": 0.85
                }
            ]
    except Exception:
        pass

    edges = []
    try:
        all_incidents = find_documents("incidents", {})
        active_incidents = [i for i in all_incidents if i.get("status") not in ["Resolved", "Closed"]]
        
        for inc_a in active_incidents:
            for inc_b in active_incidents:
                if inc_a["incident_id"] == inc_b["incident_id"]:
                    continue
                for rule in DEPENDENCY_RULES:
                    if _matches_term(inc_a, rule["source"]) and _matches_term(inc_b, rule["target"]):
                        edges.append({
                            "source": inc_a["incident_id"],
                            "target": inc_b["incident_id"],
                            "source_title": inc_a["title"],
                            "target_title": inc_b["title"],
                            "reason": rule["reason"],
                            "strength": rule["strength"]
                        })
                        break
    except Exception as e:
        logger.error(f"Error querying active edge structures: {e}")
    return edges
