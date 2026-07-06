"""
Verification suite for DHARMA-X Strategic AI Advisor.

Ensures that the Gemini API keys resolve, executes structured prompts,
verifies that fallback briefing calculations match JSON schema structures,
and tests What-If scenario simulator responses.
"""

import os
import sys

# Ensure import paths resolve correctly
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.mongodb import check_health, insert_document, delete_document
from ai.gemini_advisor import generate_strategic_advisor_brief, simulate_what_if_scenario


def run_advisor_tests() -> None:
    print("==================================================")
    print("DHARMA-X STRATEGIC AI ADVISOR TEST SUITE")
    print("==================================================")

    # 1. Check DB Health
    health = check_health()
    if not health["Connected"]:
        print("FAIL: MongoDB Atlas is currently offline. Cannot execute AI advisor integration tests.")
        sys.exit(1)
    print("SUCCESS: Connected to database central cluster.")

    # 2. Cleanup existing verification nodes if present
    print("Pruning prior verification test nodes...")
    delete_document("incidents", {"reported_by": "verification-test-advisor"})

    # 3. Seed active incidents to build context
    print("Seeding temporary mock incident...")
    doc = {
        "incident_id": "test_adv_a",
        "title": "Sector 3 Heavy Gas Leak Pipeline",
        "description": "Pressure builds up in primary supply line warning of leaks.",
        "category": "infrastructure failure",
        "location": "Sector 3",
        "severity": 8,
        "affected_population": 4000,
        "resources_required": 150,
        "reported_by": "verification-test-advisor",
        "status": "New",
        "risk_score": 82.0,
        "risk_level": "High",
        "confidence": 0.88,
        "dependency_score": 60.0,
        "cascade_level": "High",
        "priority_score": 75.0,
        "priority_rank": 1,
        "priority_level": "Very High",
        "priority_reason": "High cascade score and threat to local residential zones.",
        "timestamp": "2026-06-29T12:00:00.000Z"
    }
    doc["_id"] = doc["incident_id"]
    insert_document("incidents", doc)
    print("SUCCESS: Mock incident seeded.")

    # 4. Execute Briefing Generation
    print("\nExecuting Strategic Advisor Briefing generator...")
    briefing = generate_strategic_advisor_brief()

    # 5. Assert all required JSON keys are present
    required_keys = [
        "executive_summary",
        "immediate_actions",
        "recommended_resource_allocation",
        "priority_justification",
        "operational_risks",
        "predicted_cascading_effects",
        "next_6_hours_outlook",
        "next_24_hours_outlook",
        "long_term_recommendations",
        "confidence_level",
        "commanders_brief"
    ]

    print("\nValidating JSON schema elements:")
    for key in required_keys:
        assert key in briefing, f"Missing required JSON key: {key}"
        print(f"- Checked: '{key}' is present.")

    # Assert nested Commander's Brief keys
    cmd_keys = [
        "mission_overview",
        "highest_priority_incident",
        "why_it_matters",
        "recommended_first_action",
        "estimated_operational_gain",
        "estimated_lives_assets_protected",
        "recommended_resource_deployment",
        "estimated_cascade_reduction",
        "overall_situation_assessment"
    ]
    
    print("\nValidating nested Commander's Brief schema:")
    cmd_brief = briefing["commanders_brief"]
    for key in cmd_keys:
        assert key in cmd_brief, f"Missing Commander's Brief key: {key}"
        print(f"- Checked: commanders_brief -> '{key}' is present.")

    # 6. Verify What-If Scenario Projections
    print("\nExecuting What-If scenario simulations...")
    sim_delay = simulate_what_if_scenario("What happens if this incident is delayed?")
    sim_resources = simulate_what_if_scenario("What if more resources are allocated?")
    
    print(f"\nSimulated Delay response length: {len(sim_delay)} chars.")
    print(f"Simulated Resources response length: {len(sim_resources)} chars.")
    
    assert len(sim_delay) > 10, "Expected descriptive delay simulation report"
    assert len(sim_resources) > 10, "Expected descriptive resources simulation report"

    # 7. Cleanup verification nodes
    print("\nCleaning up verification test nodes...")
    delete_document("incidents", {"reported_by": "verification-test-advisor"})
    print("SUCCESS: Verification nodes removed.")

    print("\n==================================================")
    print("STRATEGIC AI ADVISOR TEST SUITE PASSED")
    print("==================================================")


if __name__ == "__main__":
    run_advisor_tests()
