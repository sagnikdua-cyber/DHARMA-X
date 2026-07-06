"""
Verification suite for DHARMA-X Dynamic Priority Engine.

Seeds mock crisis logs with varying weights in MongoDB Atlas, triggers priority 
recalculations, asserts mathematical weights spreads, validates 1-indexed rankings, 
and sweeps temporary nodes.
"""

import os
import sys
from datetime import datetime, timezone

# Ensure import paths resolve correctly
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.mongodb import check_health, insert_document, delete_document, find_documents
from ai.priority_engine import recalculate_and_sync_priorities


def run_priority_tests() -> None:
    print("==================================================")
    print("DHARMA-X PRIORITY TRIAGE ENGINE TEST SUITE")
    print("==================================================")

    # 1. Check DB Health
    health = check_health()
    if not health["Connected"]:
        print("FAIL: MongoDB Atlas is currently offline. Cannot execute priority engine tests.")
        sys.exit(1)
    print("SUCCESS: Connected to database central cluster.")

    # 2. Cleanup existing verification nodes if present
    print("Pruning prior verification test nodes...")
    delete_document("incidents", {"reported_by": "verification-test-priority"})

    # 3. Seed active incidents with structured values:
    # A: Critical cyber attack with massive affected population, severe dependency score
    # B: Low risk cloud incident with minimal details
    print("\nSeeding dynamic incident nodes...")
    current_iso = datetime.now(timezone.utc).isoformat()
    test_docs = [
        {
            "incident_id": "test_pri_a",
            "title": "Critical Grid Network Cyber Breach",
            "description": "System-wide blackout warning caused by router buffer attacks.",
            "category": "cyber attack",
            "location": "Sector 1",
            "severity": 10,
            "affected_population": 80000,
            "resources_required": 450,
            "reported_by": "verification-test-priority",
            "status": "New",
            "risk_score": 95.0,
            "risk_level": "Critical",
            "confidence": 0.92,
            "dependency_score": 95.0,
            "incoming_dependencies": [],
            "outgoing_dependencies": ["test_pri_c"],
            "cascade_level": "High",
            "timestamp": current_iso
        },
        {
            "incident_id": "test_pri_b",
            "title": "Minor Cloud Storage Alert",
            "description": "A single bucket access warning logged.",
            "category": "cloud",
            "location": "Sector 2",
            "severity": 1,
            "affected_population": 0,
            "resources_required": 0,
            "reported_by": "verification-test-priority",
            "status": "New",
            "risk_score": 10.0,
            "risk_level": "Low",
            "confidence": 0.92,
            "dependency_score": 0.0,
            "incoming_dependencies": [],
            "outgoing_dependencies": [],
            "cascade_level": "Very Low",
            "timestamp": current_iso
        }
    ]

    for doc in test_docs:
        doc["_id"] = doc["incident_id"]
        insert_document("incidents", doc)
    print("SUCCESS: 2 test incident nodes seeded.")

    # 4. Execute Priority Recalculation
    print("\nExecuting priority triage recalculation and database synchronization...")
    stats = recalculate_and_sync_priorities()

    # 5. Assert global statistics are correct
    print(f"Highest priority node title: {stats['highest_priority_title']}")
    print(f"Highest priority node score: {stats['highest_priority_score']}%")
    print(f"Highest priority node level: {stats['highest_priority_level']}")
    print(f"Critical priority count: {stats['critical_priorities_count']}")
    print(f"Average priority score: {stats['average_priority_score']}%")

    assert "Breach" in stats["highest_priority_title"], "Expected breach incident to be ranked #1"
    assert stats["highest_priority_score"] >= 75.0, f"Expected highest priority score of at least 75%, got {stats['highest_priority_score']}"

    # 6. Retrieve modified document fields from MongoDB to assert correct sync updates
    print("\nRetrieving modified documents from MongoDB to assert metrics sync...")
    doc_a = next(d for d in find_documents("incidents", {"incident_id": "test_pri_a"}))
    doc_b = next(d for d in find_documents("incidents", {"incident_id": "test_pri_b"}))

    print(f"\nIncident A ('{doc_a['title']}'):")
    print(f"- Rank: #{doc_a['priority_rank']}")
    print(f"- Priority Score: {doc_a['priority_score']}%")
    print(f"- Priority Level: {doc_a['priority_level']}")
    print(f"- Reason: {doc_a['priority_reason']}")
    print(f"- Breakdown: {doc_a['priority_breakdown']}")

    print(f"\nIncident B ('{doc_b['title']}'):")
    print(f"- Rank: #{doc_b['priority_rank']}")
    print(f"- Priority Score: {doc_b['priority_score']}%")
    print(f"- Priority Level: {doc_b['priority_level']}")

    assert doc_a["priority_rank"] == 1, f"Expected node A rank = 1, got {doc_a['priority_rank']}"
    assert doc_b["priority_rank"] == 2, f"Expected node B rank = 2, got {doc_b['priority_rank']}"
    assert doc_a["priority_level"] == "Critical", f"Expected Critical priority level for A, got {doc_a['priority_level']}"
    assert doc_b["priority_level"] == "Medium" or doc_b["priority_level"] == "Low", f"Expected low/medium level for B, got {doc_b['priority_level']}"

    # 7. Cleanup verification nodes
    print("\nCleaning up verification test nodes...")
    delete_document("incidents", {"reported_by": "verification-test-priority"})
    print("SUCCESS: Verification nodes removed.")

    # Re-run priority analyzer to restore database network to standard state
    recalculate_and_sync_priorities()

    print("\n==================================================")
    print("PRIORITY TRIAGE ENGINE TEST SUITE PASSED")
    print("==================================================")


if __name__ == "__main__":
    run_priority_tests()
