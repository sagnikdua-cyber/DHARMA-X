"""
Incident Manager Controller for DHARMA-X.

Decouples business logic from Streamlit UI layers. Implements input validation,
UUID/timestamp generation, MongoDB database wrappers, status updates, deletion,
and aggregated metrics for the crisis command center dashboard.
"""

import uuid
import random
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Tuple, Optional
from database.mongodb import (
    check_health,
    insert_document,
    find_documents,
    find_one_document,
    update_document,
    delete_document,
    count_documents
)

# Configure logging
logger = logging.getLogger("DHARMA-X.IncidentManager")


def validate_incident(data: Dict[str, Any]) -> List[str]:
    """
    Validates the attributes of an incident record.

    Args:
        data (Dict[str, Any]): The incident data.

    Returns:
        List[str]: A list of validation error messages. Empty if valid.
    """
    errors = []

    # Title validation
    title = data.get("title", "").strip()
    if not title:
        errors.append("Incident Title cannot be empty.")

    # Severity validation (must be between 1 and 10)
    try:
        severity = int(data.get("severity", 0))
        if severity < 1 or severity > 10:
            errors.append("Severity must be an integer between 1 and 10.")
    except (ValueError, TypeError):
        errors.append("Severity must be a valid integer.")

    # Affected population validation (must be non-negative)
    try:
        population = int(data.get("affected_population", 0))
        if population < 0:
            errors.append("Affected Population cannot be negative.")
    except (ValueError, TypeError):
        errors.append("Affected Population must be a valid integer.")

    # Resources required validation (must be non-negative)
    try:
        resources = int(data.get("resources_required", 0))
        if resources < 0:
            errors.append("Resources Required cannot be negative.")
    except (ValueError, TypeError):
        errors.append("Resources Required must be a valid integer.")

    return errors


def create_incident_record(data: Dict[str, Any]) -> Tuple[Optional[str], List[str]]:
    """
    Validates, assigns UUID and timestamps, and inserts a new incident record in MongoDB.

    Args:
        data (Dict[str, Any]): The raw input details.

    Returns:
        Tuple[Optional[str], List[str]]:
            - str: The generated incident ID if successful, else None.
            - List[str]: The validation error logs if failed.
    """
    # 1. Run schema validation
    validation_errors = validate_incident(data)
    if validation_errors:
        return None, validation_errors

    # 2. Check database connectivity
    health = check_health()
    if not health["Connected"]:
        from database.mongodb import get_last_connection_error
        err_msg = get_last_connection_error() or "Check connectivity details and try again."
        return None, [f"Database is currently unavailable. {err_msg}"]

    # Prevent double-click duplicate submission spikes
    try:
        time_threshold = (datetime.now(timezone.utc) - timedelta(seconds=10)).isoformat()
        duplicate_query = {
            "title": data["title"].strip(),
            "location": data.get("location", "unknown").strip(),
            "timestamp": {"$gte": time_threshold}
        }
        if count_documents("incidents", duplicate_query) > 0:
            return None, ["Duplicate incident report detected. Please wait a moment before resubmitting identical information."]
    except Exception:
        pass

    # 3. Assemble document parameters
    new_uuid = str(uuid.uuid4())
    current_time = datetime.now(timezone.utc).isoformat()

    # Calculate initial AI risk scores before saving
    from ai.risk_analysis import get_risk_analyzer
    analyzer = get_risk_analyzer()
    
    severity = int(data["severity"])
    population = int(data["affected_population"])
    resources = int(data["resources_required"])
    category = data.get("category", "infrastructure")
    
    risk_profile = analyzer.estimate_incident_risk(
        severity=severity,
        population=population,
        resources=resources,
        category=category
    )

    document: Dict[str, Any] = {
        "_id": new_uuid,
        "incident_id": new_uuid,
        "title": data["title"].strip(),
        "description": data.get("description", "").strip(),
        "category": category,
        "location": data.get("location", "unknown").strip(),
        "severity": severity,
        "affected_population": population,
        "resources_required": resources,
        "reported_by": data.get("reported_by", "system").strip(),
        "status": "New",  # Initial default status
        "risk_score": risk_profile["risk_score"],
        "risk_level": risk_profile["risk_level"],
        "confidence": risk_profile["confidence"],
        "timestamp": current_time,
        "last_updated": current_time
    }

    try:
        # 4. Save to MongoDB
        insert_document("incidents", document)
        logger.info(f"Successfully created incident record: {new_uuid}")
        
        # Trigger live dependency and priority calculations
        try:
            from ai.dependency_graph import analyze_and_sync_dependencies
            from ai.priority_engine import recalculate_and_sync_priorities
            analyze_and_sync_dependencies()
            recalculate_and_sync_priorities()
        except Exception as ex:
            logger.error(f"Error rebuilding dependency and priority graph on create: {ex}")

        return new_uuid, []
    except Exception as e:
        logger.error(f"Error saving incident to MongoDB: {e}")
        return None, [f"Failed to record incident: {str(e)}"]


def get_filtered_incidents(
    category: str = "All",
    severity: Optional[int] = None,
    status: str = "All",
    location: str = "All",
    search_query: str = ""
) -> List[Dict[str, Any]]:
    """
    Queries MongoDB for incident logs matching user filtering constraints,
    sorted with the latest reports appearing first.

    Returns:
        List[Dict[str, Any]]: The formatted incidents list.
    """
    try:
        import streamlit as st
        if st.session_state.get("demo_mode", False):
            return get_demo_filtered_incidents(category, severity, status, location, search_query)
    except Exception:
        pass

    health = check_health()
    if not health["Connected"]:
        logger.warning("Database offline. Returning empty query.")
        return []

    # Build Mongo query dictionary
    query: Dict[str, Any] = {}

    if category and category != "All":
        query["category"] = category

    if severity is not None:
        query["severity"] = severity

    if status and status != "All":
        query["status"] = status

    if location and location != "All":
        query["location"] = location

    if search_query:
        # Regex search title, location, or description
        query["$or"] = [
            {"title": {"$regex": search_query, "$options": "i"}},
            {"location": {"$regex": search_query, "$options": "i"}},
            {"description": {"$regex": search_query, "$options": "i"}}
        ]

    try:
        # Sort by timestamp descending
        return find_documents("incidents", query, sort=[("timestamp", -1)])
    except Exception as e:
        logger.error(f"Error querying incidents: {e}")
        return []


def update_incident_status(incident_id: str, new_status: str) -> bool:
    """
    Updates the status and last_updated timestamp of an incident record in MongoDB.

    Args:
        incident_id (str): Target incident identifier.
        new_status (str): The target status ('New', 'In Progress', 'Resolved', 'Closed').

    Returns:
        bool: True on successful database update, False otherwise.
    """
    valid_statuses = ["New", "In Progress", "Resolved", "Closed"]
    if new_status not in valid_statuses:
        logger.error(f"Invalid status modification requested: {new_status}")
        return False

    health = check_health()
    if not health["Connected"]:
        logger.error("Cannot modify status: Database is offline.")
        return False

    current_time = datetime.now(timezone.utc).isoformat()
    update_payload = {
        "status": new_status,
        "last_updated": current_time
    }

    try:
        modified_count = update_document("incidents", {"incident_id": incident_id}, update_payload)
        if modified_count > 0:
            logger.info(f"Updated incident {incident_id} status to: {new_status}")
            
            # Rebuild dependency and priority network
            try:
                from ai.dependency_graph import analyze_and_sync_dependencies
                from ai.priority_engine import recalculate_and_sync_priorities
                analyze_and_sync_dependencies()
                recalculate_and_sync_priorities()
            except Exception as ex:
                logger.error(f"Error rebuilding dependency and priority graph on status change: {ex}")

            return True
        return False
    except Exception as e:
        logger.error(f"Error modifying status on {incident_id}: {e}")
        return False


def delete_incident_record(incident_id: str) -> bool:
    """
    Deletes an incident record from MongoDB.

    Args:
        incident_id (str): Target incident ID.

    Returns:
        bool: True on successful removal, False otherwise.
    """
    health = check_health()
    if not health["Connected"]:
        logger.error("Cannot delete record: Database is offline.")
        return False

    try:
        deleted_count = delete_document("incidents", {"incident_id": incident_id})
        if deleted_count > 0:
            logger.info(f"Successfully deleted incident record: {incident_id}")
            
            # Rebuild dependency and priority network
            try:
                from ai.dependency_graph import analyze_and_sync_dependencies
                from ai.priority_engine import recalculate_and_sync_priorities
                analyze_and_sync_dependencies()
                recalculate_and_sync_priorities()
            except Exception as ex:
                logger.error(f"Error rebuilding dependency and priority graph on delete: {ex}")

            return True
        return False
    except Exception as e:
        logger.error(f"Error deleting incident {incident_id}: {e}")
        return False


def get_dashboard_analytics() -> Dict[str, Any]:
    """
    Aggregates analytical metrics for the Crisis Command Dashboard.

    Returns:
        Dict[str, Any]: Consolidated metrics mapping:
            - total_incidents (int)
            - open_incidents (int)  -- New, In Progress, or Resolved
            - resolved_incidents (int) -- Resolved or Closed
            - average_severity (float)
            - recent_incidents (List[Dict[str, Any]])
    """
    try:
        import streamlit as st
        if st.session_state.get("demo_mode", False):
            return get_demo_dashboard_analytics()
    except Exception:
        pass

    health = check_health()
    
    # Default values for offline/empty status
    metrics: Dict[str, Any] = {
        "total_incidents": 0,
        "open_incidents": 0,
        "resolved_incidents": 0,
        "average_severity": 0.0,
        "average_risk": 0.0,
        "high_risk_count": 0,
        "critical_risk_count": 0,
        "recent_incidents": [],
        "total_dependencies": 0,
        "most_connected_title": "None",
        "highest_cascade_title": "None",
        "longest_chain_length": 0,
        "most_vulnerable_category": "None",
        "highest_priority_title": "None",
        "highest_priority_rank": "N/A",
        "highest_priority_score": 0.0,
        "highest_priority_level": "None",
        "critical_priorities_count": 0,
        "average_priority_score": 0.0
    }

    if not health["Connected"]:
        return metrics

    try:
        # Fetch all incidents from MongoDB
        all_incidents = find_documents("incidents", {}, sort=[("timestamp", -1)])
        
        if not all_incidents:
            return metrics

        total = len(all_incidents)
        open_count = sum(1 for i in all_incidents if i.get("status") in ["New", "In Progress"])
        resolved_count = sum(1 for i in all_incidents if i.get("status") in ["Resolved", "Closed"])
        
        # Calculate average severity
        severities = [i.get("severity", 1) for i in all_incidents]
        avg_severity = sum(severities) / len(severities) if severities else 0.0

        # Calculate average risk score
        risk_scores = [i.get("risk_score", 0.0) for i in all_incidents if "risk_score" in i]
        avg_risk = sum(risk_scores) / len(risk_scores) if risk_scores else 0.0
        
        # Count risk levels
        high_risk = sum(1 for i in all_incidents if i.get("risk_level") == "High")
        critical_risk = sum(1 for i in all_incidents if i.get("risk_level") == "Critical")

        # Calculate dependency statistics dynamically
        dep_stats = {
            "total_dependencies": 0,
            "most_connected_title": "None",
            "highest_cascade_title": "None",
            "longest_chain_length": 0,
            "most_vulnerable_category": "None"
        }
        try:
            from ai.dependency_graph import analyze_and_sync_dependencies
            dep_stats = analyze_and_sync_dependencies()
        except Exception as ex:
            logger.error(f"Failed to calculate dependency stats during dashboard analytics: {ex}")

        # Calculate priority statistics dynamically
        priority_stats = {
            "highest_priority_title": "None",
            "highest_priority_rank": "N/A",
            "highest_priority_score": 0.0,
            "highest_priority_level": "None",
            "critical_priorities_count": 0,
            "average_priority_score": 0.0
        }
        try:
            from ai.priority_engine import recalculate_and_sync_priorities
            priority_stats = recalculate_and_sync_priorities()
        except Exception as ex:
            logger.error(f"Failed to calculate priority stats during dashboard analytics: {ex}")

        # Recent 5 incidents
        recent = all_incidents[:5]

        return {
            "total_incidents": total,
            "open_incidents": open_count,
            "resolved_incidents": resolved_count,
            "average_severity": round(avg_severity, 1),
            "average_risk": round(avg_risk, 1),
            "high_risk_count": high_risk,
            "critical_risk_count": critical_risk,
            "recent_incidents": recent,
            "total_dependencies": dep_stats.get("total_dependencies", 0),
            "most_connected_title": dep_stats.get("most_connected_title", "None"),
            "highest_cascade_title": dep_stats.get("highest_cascade_title", "None"),
            "longest_chain_length": dep_stats.get("longest_chain_length", 0),
            "most_vulnerable_category": dep_stats.get("most_vulnerable_category", "None"),
            "highest_priority_title": priority_stats.get("highest_priority_title", "None"),
            "highest_priority_rank": priority_stats.get("highest_priority_rank", "N/A"),
            "highest_priority_score": priority_stats.get("highest_priority_score", 0.0),
            "highest_priority_level": priority_stats.get("highest_priority_level", "None"),
            "critical_priorities_count": priority_stats.get("critical_priorities_count", 0),
            "average_priority_score": priority_stats.get("average_priority_score", 0.0)
        }
    except Exception as e:
        logger.error(f"Error computing dashboard analytics: {e}")
        return metrics


def get_distinct_locations() -> List[str]:
    """
    Retrieves all unique locations currently recorded in incidents to populate filters.

    Returns:
        List[str]: List of unique locations, sorted alphabetically.
    """
    try:
        import streamlit as st
        if st.session_state.get("demo_mode", False):
            return ["Sector 1", "Sector 2", "Sector 3", "Sector 4", "Sector A", "Sector B"]
    except Exception:
        pass

    try:
        health = check_health()
        if not health["Connected"]:
            return []
        
        incidents = find_documents("incidents", {}, projection={"location": 1})
        locations = {i.get("location", "unknown").strip() for i in incidents if i.get("location")}
        return sorted(list(locations))
    except Exception as e:
        logger.error(f"Error fetching distinct locations: {e}")
        return []


def _generate_random_hackathon_incidents() -> List[Dict[str, Any]]:
    """
    Generates a fresh, randomized batch of city-wide emergency incidents for
    each hackathon mode page load. Every field (severity, population, risk
    scores, dependency links, priority ranks) is computed stochastically so
    that judges see a genuinely different scenario on every browser refresh.
    """
    # ── Candidate incident templates ──────────────────────────────────────────
    templates = [
        # (title_template, category, location_pool)
        ("Primary Grid Blackout ({station})",         "infrastructure",  ["Sector 1", "Sector 2", "Sector 3", "Sector 4"]),
        ("Water Treatment Shutdown ({zone} Pumps)",    "infrastructure",  ["Sector A", "Sector B", "Sector 3"]),
        ("Bridge Structural Crack ({area} Expressway)","infrastructure",  ["Sector 1", "Sector 2"]),
        ("ICU Ventilator Grid Drop ({hospital})",      "medical",         ["Sector A", "Sector 2", "Sector 3"]),
        ("Ambulance Response Roadblock ({road})",      "medical",         ["Sector A", "Sector 4"]),
        ("Mass Casualty Surge ({district} Hospital)",  "medical",         ["Sector B", "Sector 1"]),
        ("Chemical Depot Fire ({depot})",              "fire",            ["Sector 2", "Sector B", "Sector 4"]),
        ("Gas Pipeline Pressure Leak ({junction})",    "fire",            ["Sector 3", "Sector B"]),
        ("Substation Transformer Explosion ({node})",  "fire",            ["Sector 2", "Sector 4"]),
        ("Telecom Tower Relay Failure ({hub})",        "communication",   ["Sector B", "Sector 3", "Sector 1"]),
        ("Cyber Payload Breach ({server})",            "communication",   ["Sector A", "Sector 2"]),
        ("Coastal Flooding Warning ({area})",          "infrastructure",  ["Sector 4", "Sector 1"]),
        ("Tunnel Drainage Pump Blockage ({route})",    "infrastructure",  ["Sector 1", "Sector 3"]),
        ("Rail Transit Line Blockage ({track})",       "infrastructure",  ["Sector B", "Sector 2"]),
        ("Dispatch Coordination Failure ({post})",     "communication",   ["Sector 4", "Sector A"]),
        ("Medical Supply Depot Fire ({depot})",        "fire",            ["Sector A", "Sector 1"]),
        ("Fuel Reserve Depletion ({site})",            "infrastructure",  ["Sector 4", "Sector 3"]),
        ("Database Server Index Crash ({node})",       "communication",   ["Sector 2", "Sector A"]),
        ("Refugee Camp Overflow ({camp})",             "medical",         ["Sector 3", "Sector B"]),
        ("Power Station Generator Fault ({unit})",     "infrastructure",  ["Sector 2", "Sector 1"]),
    ]

    # Filler name tokens for title placeholders
    station_names  = ["Alpha", "Beta", "Delta", "Gamma", "Zeta", "Omega"]
    zone_names     = ["North", "South", "East", "West", "Central"]
    road_names     = ["A12", "B47", "C3", "Ring Road", "Main Artery"]
    depot_names    = ["Depot C", "Depot X", "Industrial Park", "Warehouse 7"]
    hospital_names = ["St. Jude", "City General", "Mercy Cross", "HealthCore"]
    hub_names      = ["Hub Alpha", "Hub B", "Central Node", "Grid Hub"]
    server_names   = ["Server 02", "Relay DB", "Core Stack", "Edge Node"]
    misc_names     = ["Zone 5", "Block D", "Unit 3", "Post Alpha", "Grid Point"]

    def _fill(tmpl: str) -> str:
        return (
            tmpl
            .replace("{station}",  random.choice(station_names))
            .replace("{zone}",     random.choice(zone_names))
            .replace("{area}",     random.choice(zone_names))
            .replace("{hospital}", random.choice(hospital_names))
            .replace("{road}",     random.choice(road_names))
            .replace("{depot}",    random.choice(depot_names))
            .replace("{hub}",      random.choice(hub_names))
            .replace("{server}",   random.choice(server_names))
            .replace("{junction}", random.choice(misc_names))
            .replace("{route}",    random.choice(misc_names))
            .replace("{track}",    random.choice(misc_names))
            .replace("{post}",     random.choice(misc_names))
            .replace("{camp}",     random.choice(misc_names))
            .replace("{unit}",     random.choice(misc_names))
            .replace("{node}",     random.choice(misc_names))
            .replace("{district}", random.choice(zone_names))
            .replace("{site}",     random.choice(misc_names))
        )

    priority_reasons = {
        "infrastructure": [
            "Critical grid failure triggers cascading losses across dependent sectors and transport hubs.",
            "Structural damage compromises regional logistics channels and emergency access routes.",
            "Resource depletion at key nodes amplifies downstream cascade risk indices.",
        ],
        "medical": [
            "ICU life-support systems at elevated risk; immediate containment protocols required.",
            "Mass casualty management exceeds current resource allocation thresholds.",
            "Supply interruptions threaten critical medical response within triage windows.",
        ],
        "fire": [
            "Active fire propagation threatens adjacent high-pressure gas infrastructure.",
            "Thermal expansion risk at transformer nodes elevates regional blackout probability.",
            "Chemical exposure perimeter requires immediate evacuation sweeps.",
        ],
        "communication": [
            "Relay outages disable emergency coordination broadcasts across command channels.",
            "Cyber breach compromises real-time triage decision pipelines.",
            "Dispatch failures amplify response delays in high-density incident zones.",
        ],
    }

    # ── Select and shuffle 8 distinct templates ────────────────────────────────
    count = random.randint(7, 10)
    chosen = random.sample(templates, count)

    now_utc   = datetime.now(timezone.utc)
    incidents = []
    used_locations: set = set()

    for idx, (title_tmpl, category, loc_pool) in enumerate(chosen):
        # Pick a location (prefer unique, fallback to any)
        avail = [l for l in loc_pool if l not in used_locations] or loc_pool
        location = random.choice(avail)
        used_locations.add(location)

        title     = _fill(title_tmpl)
        severity  = random.randint(4, 10)
        pop       = random.randint(3000, 130000)
        resources = random.randint(40, 500)

        # Risk score: severity-weighted + random noise
        risk_score = round(min(100.0, severity * 8.5 + random.uniform(-5, 10) + pop / 15000), 1)

        # Dependency score: random but correlated to severity
        dep_score  = round(random.uniform(0, min(95.0, severity * 9.0)), 1)

        # Priority score: composite of risk + dependency + population factor
        pop_factor  = min(15.0, pop / 10000)
        pri_score   = round(min(100.0, risk_score * 0.45 + dep_score * 0.30 + pop_factor + random.uniform(-3, 3)), 1)

        # Level classification
        def _lvl(score: float, thresholds=(80, 65, 50, 35)):
            if score >= thresholds[0]: return "Critical"
            if score >= thresholds[1]: return "Very High"
            if score >= thresholds[2]: return "High"
            if score >= thresholds[3]: return "Medium"
            return "Low"

        risk_level     = _lvl(risk_score)
        cascade_level  = _lvl(severity * 10.0)
        priority_level = _lvl(pri_score)

        # Timestamps: spread incidents across the last 48 hours
        hours_ago = random.uniform(0, 47)
        ts = (now_utc - timedelta(hours=hours_ago)).isoformat()

        # Status: mostly active, last incident resolved
        status = "Resolved" if idx == count - 1 else random.choice(
            ["In Progress", "In Progress", "In Progress", "New", "New"]
        )

        reason = random.choice(priority_reasons.get(category, priority_reasons["infrastructure"]))

        # Priority breakdown (totals ~100 conceptually)
        risk_contrib  = round(risk_score  * 0.35, 2)
        dep_contrib   = round(dep_score   * 0.25, 2)
        pop_contrib   = round(pop_factor,          2)
        res_contrib   = round(random.uniform(5, 10), 2)
        age_contrib   = round(random.uniform(6, 10), 2)
        cat_contrib   = round(random.uniform(3, 5),  2)

        incidents.append({
            "incident_id":          f"inc_demo_{100 + idx:03d}",
            "title":                title,
            "severity":             severity,
            "category":             category,
            "location":             location,
            "status":               status,
            "affected_population":  pop,
            "resources_required":   resources,
            "risk_score":           risk_score,
            "risk_level":           risk_level,
            "dependency_score":     dep_score,
            "cascade_level":        cascade_level,
            "priority_score":       pri_score,
            "priority_level":       priority_level,
            "priority_rank":        0,   # assigned below after sorting
            "priority_reason":      reason,
            "confidence":           round(random.uniform(0.70, 0.98), 2),
            "timestamp":            ts,
            "reported_at":          ts,
            "financial_impact":     float(severity * random.randint(3000, 8000)),
            "reported_by":          random.choice(["NOC Operator", "Field Commander", "AI Sentinel", "Dispatch Control"]),
            "outgoing_dependencies": [],
            "incoming_dependencies": [],
            "affected_incidents":   [],
            "priority_breakdown": {
                "risk_contribution":       risk_contrib,
                "dependency_contribution": dep_contrib,
                "population_contribution": pop_contrib,
                "resources_contribution":  res_contrib,
                "age_contribution":        age_contrib,
                "category_contribution":   cat_contrib,
            },
            "description": reason,
        })

    # ── Assign dependency links (1–2 cross-incident links) ────────────────────
    active_ids = [i["incident_id"] for i in incidents if i["status"] != "Resolved"]
    if len(active_ids) >= 2:
        src = active_ids[0]
        tgt = active_ids[1]
        for inc in incidents:
            if inc["incident_id"] == src:
                inc["outgoing_dependencies"] = [tgt]
                inc["affected_incidents"]    = [incidents[1]["title"]]
                inc["dependency_score"]      = round(min(95.0, inc["dependency_score"] + 15), 1)
            elif inc["incident_id"] == tgt:
                inc["incoming_dependencies"] = [src]

    # ── Sort by priority_score descending and assign ranks ───────────────────
    incidents.sort(key=lambda x: x["priority_score"], reverse=True)
    for rank, inc in enumerate(incidents, start=1):
        inc["priority_rank"] = rank

    return incidents


def get_demo_incidents() -> List[Dict[str, Any]]:
    """
    Returns the hackathon demo incidents for this browser session.

    On a full page refresh the Streamlit session_state is wiped, so a fresh
    randomized dataset is automatically generated.  Within the same session
    (reruns triggered by widget interactions) the cached copy is returned so
    all charts and KPIs stay internally consistent.

    Available ONLY in Hackathon Mode (caller-controlled via demo_mode flag).
    """
    try:
        import streamlit as st
        if "hackathon_demo_incidents" not in st.session_state:
            st.session_state.hackathon_demo_incidents = _generate_random_hackathon_incidents()
        return st.session_state.hackathon_demo_incidents
    except Exception:
        # Fallback if session_state is unavailable (e.g. unit tests)
        return _generate_random_hackathon_incidents()


def get_demo_filtered_incidents(
    category: str = "All",
    severity: Optional[int] = None,
    status: str = "All",
    location: str = "All",
    search_query: str = ""
) -> List[Dict[str, Any]]:
    """
    Returns filtered hackathon demo incidents matching user-supplied constraints.
    """
    results = get_demo_incidents()
    filtered = []
    for inc in results:
        if category and category != "All" and inc.get("category", "").lower() != category.lower():
            continue
        if severity is not None and inc.get("severity") != severity:
            continue
        if status and status != "All" and inc.get("status", "").lower() != status.lower():
            continue
        if location and location != "All" and inc.get("location", "").lower() != location.lower():
            continue
        if search_query:
            q = search_query.lower()
            match = (
                q in inc.get("title", "").lower() or
                q in inc.get("location", "").lower() or
                q in inc.get("category", "").lower() or
                q in inc.get("priority_reason", "").lower()
            )
            if not match:
                continue
        filtered.append(inc)
    return filtered


def get_demo_dashboard_analytics() -> Dict[str, Any]:
    """
    Computes all dashboard KPI metrics dynamically from the current session's
    randomly-generated hackathon incidents.  Ensures every chart and metric
    tile reflects the same fresh dataset generated at page load.
    """
    incidents  = get_demo_incidents()
    total      = len(incidents)
    active     = [i for i in incidents if i.get("status") not in ["Resolved", "Closed"]]
    resolved   = [i for i in incidents if i.get("status") in ["Resolved", "Closed"]]

    avg_risk   = sum(i.get("risk_score", 0.0) for i in incidents) / total if total > 0 else 0.0
    avg_pri    = sum(i.get("priority_score", 0.0) for i in active)  / len(active) if active else 0.0

    # Most-connected: incident with most outgoing dependencies
    most_connected = max(incidents, key=lambda x: len(x.get("outgoing_dependencies", [])), default=None)
    most_connected_title = most_connected["title"] if most_connected else "None"

    # Highest cascade / priority
    top_priority = incidents[0] if incidents else None   # already sorted desc
    highest_cascade_title  = top_priority["title"] if top_priority else "None"
    highest_priority_title = top_priority["title"] if top_priority else "None"
    highest_priority_rank  = top_priority["priority_rank"] if top_priority else "N/A"
    highest_priority_score = top_priority["priority_score"] if top_priority else 0.0
    highest_priority_level = top_priority["priority_level"] if top_priority else "None"

    # Most vulnerable category
    from collections import Counter
    cat_counts = Counter(i.get("category", "unknown") for i in incidents)
    most_vuln_cat = cat_counts.most_common(1)[0][0].upper() if cat_counts else "None"

    # Dependency chain length
    longest_chain = max(
        len(i.get("outgoing_dependencies", [])) + len(i.get("incoming_dependencies", []))
        for i in incidents
    ) if incidents else 0

    total_deps = sum(len(i.get("outgoing_dependencies", [])) for i in incidents)

    critical_count = sum(
        1 for i in active
        if i.get("priority_level") in ["Critical", "Very High"]
    )

    return {
        "total_incidents":         total,
        "open_incidents":          len(active),
        "resolved_incidents":      len(resolved),
        "average_severity":        round(sum(i.get("severity", 0) for i in incidents) / total, 1) if total > 0 else 0.0,
        "average_risk":            round(avg_risk, 1),
        "high_risk_count":         sum(1 for i in incidents if 50 <= i.get("risk_score", 0.0) < 80),
        "critical_risk_count":     sum(1 for i in incidents if i.get("risk_score", 0.0) >= 80),
        "recent_incidents":        incidents[:5],
        "total_dependencies":      total_deps,
        "most_connected_title":    most_connected_title,
        "highest_cascade_title":   highest_cascade_title,
        "longest_chain_length":    longest_chain,
        "most_vulnerable_category":most_vuln_cat,
        "highest_priority_title":  highest_priority_title,
        "highest_priority_rank":   highest_priority_rank,
        "highest_priority_score":  highest_priority_score,
        "highest_priority_level":  highest_priority_level,
        "critical_priorities_count": critical_count,
        "average_priority_score":  round(avg_pri, 1),
    }


def seed_incident_database() -> bool:
    """
    Seeds 20 realistic crisis incidents directly into MongoDB to populate a clean showcase cluster.
    """
    health = check_health()
    if not health["Connected"]:
        logger.error("Seeder failed: Database connection is offline.")
        return False

    try:
        from database.mongodb import get_database
        db = get_database()
        # Clean current database incidents collection
        db.get_collection("incidents").delete_many({})
        
        # 20 diverse realistic incident nodes
        now_iso = datetime.now(timezone.utc).isoformat()
        
        raw_seeds = [
            # Infrastructure
            ("Primary Grid Blackout (Power Station Delta)", 10, "infrastructure", "Sector 4", 85000, 450, "Total substation grid failure at Station Delta, knocking out regional relays.", "New"),
            ("Water Treatment shutdown (Sector A pumps)", 8, "infrastructure", "Sector A", 32000, 150, "Pump shutdown threatens clean water containment distribution feeds.", "New"),
            ("Bridge structural crack (Sector 1 Expressway)", 7, "infrastructure", "Sector 1", 12000, 100, "Expressway bridge expansion joints showing hazardous fatigue fractures.", "In Progress"),
            ("Tunnel drainage pump blockage (Sector 1 Route)", 6, "infrastructure", "Sector 1", 5000, 80, "Pumps blocked by silt storm debris, threatening route water levels.", "New"),
            ("Rail transit line blockage (Sector B track crossing)", 5, "infrastructure", "Sector B", 18000, 50, "Freight derailment blockades standard sector cargo routes.", "New"),
            
            # Medical
            ("ICU ventilator grid drop (Sector 2 Hospital)", 9, "medical", "Sector A", 15000, 200, "ICU generator fails to trigger automatically during grid blackout.", "In Progress"),
            ("Medical shipping delay (Sector B transit depot)", 7, "medical", "Sector B", 6000, 60, "Depot blockades delay crucial vaccine shipments.", "In Progress"),
            ("Ambulance response roadblock delay (Sector A expressway)", 7, "medical", "Sector A", 9000, 90, "Accident roadblock prevents emergency ambulances from crossing sectors.", "New"),
            ("Regional health center overflow (Sector A medical post)", 6, "medical", "Sector A", 4000, 80, "Clinic capacities compromised by sudden regional heat stress patients.", "New"),
            ("Water distribution toxins warning (Sector 3 reservoir)", 8, "medical", "Sector 3", 25000, 110, "Contamination run-off warning triggers temporary sector water bans.", "New"),
            
            # Fire
            ("Chemical depot warehouse fire (Sector B depot)", 8, "fire", "Sector B", 8000, 180, "Industrial fire near active high-pressure pipeline feeds.", "In Progress"),
            ("Gas pipeline valve pressure leak (Sector B junction)", 8, "fire", "Sector B", 14000, 140, "Pressures dropping due to valve seal failures, high ignition risk.", "New"),
            ("Substation transformer explosion (Sector 3 station)", 8, "fire", "Sector 3", 45000, 190, "Electrical fires compromise primary power grid transformers.", "New"),
            
            # Communication
            ("Telecom tower relay failure (Sector 3 central hub)", 8, "communication", "Sector B", 120000, 150, "Relay outages disable wireless signal relay power, blocking emergency communication relays.", "In Progress"),
            ("Municipal network cyber payload breach (Sector 2 server)", 8, "communication", "Sector A", 55000, 120, "DDoS payload spikes disrupt emergency coordination panels.", "New"),
            ("Database server index crash (Sector 2 database relay)", 6, "communication", "Sector A", 35000, 70, "Index failures disconnect live database tracking feeds.", "New"),
            ("Dispatch communication coordination delay (Sector 4 post)", 6, "communication", "Sector 4", 25000, 60, "Microwave relays offline due to grid blackouts.", "New"),
            
            # General Emergencies
            ("Lowland coastal flooding warning (Sector 4 lowlands)", 7, "infrastructure", "Sector 4", 65000, 220, "Flash tides compromise coastal protection dikes.", "In Progress"),
            ("Standby backup generator fuel drop (Sector 4 post)", 5, "infrastructure", "Sector 4", 3000, 40, "Fuel reserves dropping below safety guidelines.", "New"),
            ("Sector 1 central routing server nominal", 3, "communication", "Sector 1", 50000, 0, "Standby server backups successfully initialized and synchronized.", "Resolved")
        ]
        
        for idx, (title, sev, cat, loc, pop, res, desc, stat) in enumerate(raw_seeds):
            inc_id = f"inc_seed_{100 + idx}"
            # Derive sensible defaults so chart columns always exist
            base_risk = round(min(100.0, sev * 9.5 + pop / 10000), 1)
            risk_lvl = "Critical" if base_risk >= 85 else ("High" if base_risk >= 65 else ("Medium" if base_risk >= 40 else "Low"))
            cascade_lvl = "Critical" if sev >= 9 else ("High" if sev >= 7 else ("Medium" if sev >= 5 else "Low"))
            doc = {
                "incident_id": inc_id,
                "title": title,
                "severity": sev,
                "category": cat,
                "location": loc,
                "affected_population": pop,
                "resources_required": res,
                "description": desc,
                "status": stat,
                "timestamp": now_iso,
                "reported_at": now_iso,
                "financial_impact": float(sev * 5000.0),
                # AI-computed fields (will be overwritten by priority engine after seeding)
                "risk_score": base_risk,
                "risk_level": risk_lvl,
                "confidence": 0.75,
                "dependency_score": 0.0,
                "cascade_level": cascade_lvl,
                "priority_score": 0.0,
                "priority_level": "Low",
                "priority_rank": 999,
                "priority_reason": "Pending priority engine recalculation.",
                "incoming_dependencies": [],
                "outgoing_dependencies": [],
                "affected_incidents": [],
                "priority_breakdown": {}
            }
            # Write record to collection
            db.get_collection("incidents").insert_one(doc)
            
        logger.info("Successfully seeded 20 mock incidents to MongoDB.")
        
        # Trigger live dependency and priority recalculations to build graphs
        try:
            from ai.dependency_graph import analyze_and_sync_dependencies
            from ai.priority_engine import recalculate_and_sync_priorities
            analyze_and_sync_dependencies()
            recalculate_and_sync_priorities()
        except Exception as graph_ex:
            logger.error(f"Seeder graph calculation trigger error: {graph_ex}")
            
        return True
    except Exception as e:
        logger.error(f"Seeder failed to execute: {e}")
        return False
