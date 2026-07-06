"""
Dynamic Priority Engine for DHARMA-X.

Evaluates operational triaging priority by blending risk analysis, dependency cascade 
topography, population threat scale, resource limits, category significance, and incident age.
Maintains 1-indexed rankings and batch updates documents inside MongoDB.
"""

import math
import logging
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple, Optional
from database.mongodb import check_health, find_documents, update_document

# Setup logging
logger = logging.getLogger("DHARMA-X.PriorityEngine")

# Configurable Category Importance weights
CATEGORY_IMPORTANCE = {
    "medical emergency": 1.0,
    "cyber attack": 0.9,
    "infrastructure failure": 0.8,
    "fire": 0.7,
    "flood": 0.6,
    "power failure": 0.5,
    "cyber": 0.85,
    "infrastructure": 0.75,
    "supply_chain": 0.70,
    "cloud": 0.60,
    "financial": 0.50
}

# Configurable Factor Weights (Must sum to 1.0 / 100%)
PRIORITY_WEIGHTS = {
    "risk": 0.35,
    "dependency": 0.25,
    "population": 0.15,
    "resources": 0.10,
    "age": 0.10,
    "category": 0.05
}


def add_category_importance(category: str, importance: float) -> None:
    """
    Dynamically registers or updates category importance mapping.
    """
    CATEGORY_IMPORTANCE[category.lower().strip()] = max(0.0, min(1.0, importance))
    logger.info(f"Dynamic Category Importance set: '{category.lower().strip()}' = {importance}")


def calculate_priority_score(incident: Dict[str, Any], current_time: datetime) -> Tuple[float, Dict[str, float]]:
    """
    Calculates the normalized priority score (0-100) and factor contributions.

    Args:
        incident (Dict[str, Any]): The incident metadata.
        current_time (datetime): Current UTC timezone-aware reference.

    Returns:
        Tuple[float, Dict[str, float]]:
            - float: Consolidated priority score.
            - Dict[str, float]: Contribution breakdown.
    """
    # 1. Normalize Risk (0-100 -> 0-1)
    norm_risk = float(incident.get("risk_score") or 0.0) / 100.0

    # 2. Normalize Dependency Cascade Score (0-100 -> 0-1)
    norm_dep = float(incident.get("dependency_score") or 0.0) / 100.0

    # 3. Normalize Affected Population (Logarithmic scale, max log at 100,000)
    pop = max(0, int(incident.get("affected_population") or 0))
    norm_pop = min(math.log10(pop + 1) / 5.0, 1.0)

    # 4. Normalize Resources Required (Linear scale, capped at 500)
    res = max(0, int(incident.get("resources_required") or 0))
    norm_res = min(float(res) / 500.0, 1.0)

    # 5. Normalize Incident Age (Linear scale up to 48 hours)
    norm_age = 0.0
    time_str = incident.get("timestamp")
    if time_str:
        try:
            # Format spaces for ISO parsed compatibility
            if " " in time_str and "T" not in time_str:
                time_str = time_str.replace(" ", "T")
            clean_time_str = time_str.replace("Z", "+00:00")
            incident_time = datetime.fromisoformat(clean_time_str)
            if incident_time.tzinfo is None:
                incident_time = incident_time.replace(tzinfo=timezone.utc)
            
            age_seconds = (current_time - incident_time).total_seconds()
            age_hours = max(0.0, age_seconds / 3600.0)
            norm_age = min(age_hours / 48.0, 1.0)
        except Exception as e:
            logger.error(f"Error parsing timestamp {time_str} in priority age: {e}")
            norm_age = 0.0

    # 6. Normalize Category Importance
    cat = (incident.get("category") or "").lower().strip()
    norm_cat = CATEGORY_IMPORTANCE.get(cat, 0.60)

    # Calculate contribution values (rounded to 1 decimal place)
    risk_contrib = round(PRIORITY_WEIGHTS["risk"] * norm_risk * 100.0, 1)
    dep_contrib = round(PRIORITY_WEIGHTS["dependency"] * norm_dep * 100.0, 1)
    pop_contrib = round(PRIORITY_WEIGHTS["population"] * norm_pop * 100.0, 1)
    res_contrib = round(PRIORITY_WEIGHTS["resources"] * norm_res * 100.0, 1)
    age_contrib = round(PRIORITY_WEIGHTS["age"] * norm_age * 100.0, 1)
    cat_contrib = round(PRIORITY_WEIGHTS["category"] * norm_cat * 100.0, 1)

    # Consolidated priority score equals sum of rounded contributions (prevents float mismatch)
    score = round(risk_contrib + dep_contrib + pop_contrib + res_contrib + age_contrib + cat_contrib, 1)

    breakdown = {
        "risk_contribution": risk_contrib,
        "dependency_contribution": dep_contrib,
        "population_contribution": pop_contrib,
        "resources_contribution": res_contrib,
        "age_contribution": age_contrib,
        "category_contribution": cat_contrib
    }

    return max(0.0, min(100.0, score)), breakdown


def _map_priority_level(score: float) -> str:
    """
    Maps the numerical priority score to structural level definitions.
    """
    if score >= 81.0:
        return "Critical"
    elif score >= 61.0:
        return "Very High"
    elif score >= 41.0:
        return "High"
    elif score >= 21.0:
        return "Medium"
    else:
        return "Low"


def _generate_priority_reason(
    score: float, level: str, rank: int, breakdown: Dict[str, float], incident: Dict[str, Any]
) -> str:
    """
    Formulates a descriptive natural language explanation summarizing the priority rankings.
    """
    title = incident.get("title", "")
    
    # Sort contributions to find top drivers
    sorted_factors = sorted(breakdown.items(), key=lambda x: x[1], reverse=True)
    top_factor, val = sorted_factors[0]

    factor_labels = {
        "risk_contribution": "critical AI classified risk exposure",
        "dependency_contribution": "extensive downstream cascade network footprint",
        "population_contribution": "critical threat profile to the local population",
        "resources_contribution": "severe resource consumption and logistics strain",
        "age_contribution": "prolonged response delays and node stagnation",
        "category_contribution": "critical operational category importance"
    }

    driver_desc = factor_labels.get(top_factor, "general threat factors")

    if rank == 1:
        return (
            f"This incident requires immediate response and is ranked #1 because it combines "
            f"critical operational risk, extensive dependency impact, and threatens the largest affected population. "
            f"The primary driver is identified as {driver_desc}."
        )
    else:
        return (
            f"Classified as {level} priority (Ranked #{rank}) in the command queues. "
            f"Triage parameters identify {driver_desc} as the primary priority escalation driver."
        )


def recalculate_and_sync_priorities() -> Dict[str, Any]:
    """
    Queries MongoDB for all incidents, recalculates priority scores and ranks
    for active logs, updates MongoDB databases, and compiles dashboard stats.

    Returns:
        Dict[str, Any]: Compiled priority-level dashboard stats.
    """
    health = check_health()
    default_stats = {
        "highest_priority_title": "None",
        "highest_priority_rank": "N/A",
        "highest_priority_score": 0.0,
        "highest_priority_level": "None",
        "critical_priorities_count": 0,
        "average_priority_score": 0.0
    }

    if not health["Connected"]:
        logger.error("Database offline. Priority recalculation bypassed.")
        return default_stats

    try:
        # Fetch all incidents from MongoDB
        all_incidents = find_documents("incidents", {})
        if not all_incidents:
            return default_stats

        current_time = datetime.now(timezone.utc)
        iso_now = current_time.isoformat()

        # Separate active and inactive incidents
        active_incidents = [i for i in all_incidents if i.get("status") not in ["Resolved", "Closed"]]
        inactive_incidents = [i for i in all_incidents if i.get("status") in ["Resolved", "Closed"]]

        # 1. Recalculate scores for active incidents
        active_scores: List[Tuple[Dict[str, Any], float, Dict[str, float]]] = []
        for inc in active_incidents:
            score, breakdown = calculate_priority_score(inc, current_time)
            active_scores.append((inc, score, breakdown))

        # 2. Sort active descending by priority score to assign ranks
        active_scores.sort(key=lambda x: x[1], reverse=True)

        critical_count = 0
        sum_priority = 0.0
        rank_1_node = None

        # 3. Batch Update Active Incidents in MongoDB
        for idx, (inc, score, breakdown) in enumerate(active_scores):
            rank = idx + 1
            level = _map_priority_level(score)
            reason = _generate_priority_reason(score, level, rank, breakdown, inc)

            update_payload = {
                "priority_score": score,
                "priority_rank": rank,
                "priority_level": level,
                "priority_reason": reason,
                "priority_breakdown": breakdown,
                "last_priority_update": iso_now
            }
            update_document("incidents", {"incident_id": inc["incident_id"]}, update_payload)

            # Analytics accumulation
            if level == "Critical":
                critical_count += 1
            sum_priority += score

            if rank == 1:
                rank_1_node = (inc, score, level)

        # 4. Reset/Zero-out Inactive Incidents
        for inc in inactive_incidents:
            reset_payload = {
                "priority_score": 0.0,
                "priority_rank": 999,  # Send to back of ranks
                "priority_level": "Low",
                "priority_reason": "Incident is resolved/closed. Zero priority triage requirement.",
                "priority_breakdown": {
                    "risk_contribution": 0.0,
                    "dependency_contribution": 0.0,
                    "population_contribution": 0.0,
                    "resources_contribution": 0.0,
                    "age_contribution": 0.0,
                    "category_contribution": 0.0
                },
                "last_priority_update": iso_now
            }
            update_document("incidents", {"incident_id": inc["incident_id"]}, reset_payload)

        # 5. Compile Dashboard Metrics
        avg_priority = sum_priority / len(active_incidents) if active_incidents else 0.0
        
        highest_title = "None"
        highest_score = 0.0
        highest_level = "None"
        
        if rank_1_node:
            inc_obj, score, lvl = rank_1_node
            highest_title = f"{inc_obj['title']} ({inc_obj['incident_id'][:8]})"
            highest_score = score
            highest_level = lvl

        return {
            "highest_priority_title": highest_title,
            "highest_priority_rank": "1" if rank_1_node else "N/A",
            "highest_priority_score": highest_score,
            "highest_priority_level": highest_level,
            "critical_priorities_count": critical_count,
            "average_priority_score": round(avg_priority, 1)
        }

    except Exception as e:
        logger.error(f"Error recalculating and syncing priority scores: {e}")
        return default_stats
