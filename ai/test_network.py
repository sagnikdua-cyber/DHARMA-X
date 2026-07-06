"""
Verification suite for DHARMA-X Dependency Mapping & Cascade Intelligence.

Seeds custom incident logs in MongoDB Atlas, triggers network analyzer rebuilds,
validates NetworkX graph traversal metrics, circular reference cycle logging,
and database synchronizations.
"""

import os
import sys

# Ensure import paths resolve correctly
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.mongodb import check_health, insert_document, delete_document, find_documents
from ai.dependency_graph import analyze_and_sync_dependencies, get_active_dependency_edges


def run_dependency_tests() -> None:
    print("==================================================")
    print("DHARMA-X CRISIS CASCADE ENGINE TEST SUITE")
    print("==================================================")

    # 1. Check DB Health
    health = check_health()
    if not health["Connected"]:
        print("FAIL: MongoDB Atlas is currently offline. Cannot execute network integration tests.")
        sys.exit(1)
    print("SUCCESS: Connected to database central cluster.")

    # 2. Cleanup existing verification nodes if present
    print("Pruning prior verification test nodes...")
    delete_document("incidents", {"reported_by": "verification-test-network"})

    # Register loop closure rule dynamically
    from ai.dependency_graph import add_dependency_rule
    add_dependency_rule("hospital communication failure", "cyber attack", "Failures trigger recursive security flags", 0.9)

    # 3. Seed active incidents forming a dependency path:
    # A (Flood) -> B (Road Block) -> C (Ambulance Delay) -> D (Hospital Resource Delay)
    # E (Cyber Attack) -> F (Network Failure) -> G (Hospital Communication Failure) -> E [Circular Loop]
    print("\nSeeding dynamic incident nodes...")
    test_docs = [
        {
            "incident_id": "test_net_a",
            "title": "Sector 4 Regional Flood",
            "description": "Rising river waters spill over embankments",
            "category": "infrastructure",
            "location": "Sector 4",
            "severity": 8,
            "affected_population": 5000,
            "resources_required": 120,
            "reported_by": "verification-test-network",
            "status": "New",
            "risk_score": 75.0,
            "risk_level": "High",
            "confidence": 0.92
        },
        {
            "incident_id": "test_net_b",
            "title": "Highway Sector 4 Road Block",
            "description": "Transit routes blocked by water spill",
            "category": "infrastructure",
            "location": "Sector 4",
            "severity": 6,
            "affected_population": 2000,
            "resources_required": 40,
            "reported_by": "verification-test-network",
            "status": "New",
            "risk_score": 58.0,
            "risk_level": "High",
            "confidence": 0.92
        },
        {
            "incident_id": "test_net_c",
            "title": "Dispatch Ambulance Delay",
            "description": "Emergency services experiencing delays on highway",
            "category": "cyber", # Test matching on description/title keyword instead
            "location": "Sector 4",
            "severity": 7,
            "affected_population": 150,
            "resources_required": 15,
            "reported_by": "verification-test-network",
            "status": "New",
            "risk_score": 62.0,
            "risk_level": "High",
            "confidence": 0.92
        },
        {
            "incident_id": "test_net_d",
            "title": "Triage Hospital Resource Delay",
            "description": "Shortage of oxygen and beds",
            "category": "cloud",
            "location": "Sector 4",
            "severity": 9,
            "affected_population": 300,
            "resources_required": 80,
            "reported_by": "verification-test-network",
            "status": "New",
            "risk_score": 85.0,
            "risk_level": "Critical",
            "confidence": 0.92
        },
        # Circular loop test nodes
        {
            "incident_id": "test_net_e",
            "title": "Central Server Cyber Attack",
            "description": "Intruder exploiting router firmware vulnerability",
            "category": "cyber",
            "location": "Sector 1",
            "severity": 8,
            "reported_by": "verification-test-network",
            "affected_population": 1200,
            "resources_required": 50,
            "status": "New",
            "risk_score": 78.0,
            "risk_level": "High",
            "confidence": 0.92
        },
        {
            "incident_id": "test_net_f",
            "title": "Backbone Network Failure",
            "description": "Router failures causing network routing blackouts. Trigger cyber attacks alerts.",
            "category": "cyber",
            "location": "Sector 1",
            "severity": 7,
            "reported_by": "verification-test-network",
            "affected_population": 8000,
            "resources_required": 30,
            "status": "New",
            "risk_score": 68.0,
            "risk_level": "High",
            "confidence": 0.92
        },
        {
            "incident_id": "test_net_g",
            "title": "Emergency Hospital Communication Failure",
            "description": "Primary and backup radios offline.",
            "category": "cyber",
            "location": "Sector 1",
            "severity": 7,
            "reported_by": "verification-test-network",
            "affected_population": 500,
            "resources_required": 10,
            "status": "New",
            "risk_score": 65.0,
            "risk_level": "High",
            "confidence": 0.92
        }
    ]

    for doc in test_docs:
        doc["_id"] = doc["incident_id"]
        insert_document("incidents", doc)
    print("SUCCESS: 7 test incident nodes seeded.")

    # 4. Execute Dependency Graph Analysis
    print("\nExecuting dependency network rebuild and database synchronization...")
    stats = analyze_and_sync_dependencies()

    # 5. Assert global statistics are correct
    print(f"Total dependencies discovered: {stats['total_dependencies']}")
    print(f"Most connected incident: {stats['most_connected_title']}")
    print(f"Highest cascade risk: {stats['highest_cascade_title']}")
    print(f"Longest dependency chain: {stats['longest_chain_length']}")
    print(f"Most vulnerable category: {stats['most_vulnerable_category']}")

    assert stats["total_dependencies"] >= 5, f"Expected at least 5 dependencies, got {stats['total_dependencies']}"
    assert stats["longest_chain_length"] >= 2, f"Expected longest chain length of at least 2, got {stats['longest_chain_length']}"

    # 6. Retrieve modified document fields from MongoDB to assert correct sync updates
    print("\nRetrieving modified documents from MongoDB to assert metrics sync...")
    doc_a = next(d for d in find_documents("incidents", {"incident_id": "test_net_a"}))
    doc_d = next(d for d in find_documents("incidents", {"incident_id": "test_net_d"}))
    doc_e = next(d for d in find_documents("incidents", {"incident_id": "test_net_e"}))

    print(f"\nIncident A ('{doc_a['title']}'):")
    print(f"- Cascade Level: {doc_a['cascade_level']}")
    print(f"- Dependency Score: {doc_a['dependency_score']}%")
    print(f"- Outgoing Dependencies: {doc_a['outgoing_dependencies']}")
    print(f"- Downstream Affected: {doc_a['affected_incidents']}")
    print(f"- Reason: {doc_a['dependency_reason']}")

    print(f"\nIncident D ('{doc_d['title']}'):")
    print(f"- Cascade Level: {doc_d['cascade_level']}")
    print(f"- Incoming Dependencies: {doc_d['incoming_dependencies']}")

    print(f"\nIncident E ('{doc_e['title']}' - Loop node):")
    print(f"- Incoming Dependencies: {doc_e['incoming_dependencies']}")
    print(f"- Outgoing Dependencies: {doc_e['outgoing_dependencies']}")
    
    # Assert A has descendants B, C, D (count = 3)
    assert len(doc_a["affected_incidents"]) == 3, f"Expected 3 affected incidents for node A, got {len(doc_a['affected_incidents'])}"
    assert doc_a["cascade_level"] == "High", f"Expected High cascade risk for A, got {doc_a['cascade_level']}"
    
    # Assert E has circular references (E in incoming and outgoing transitive paths)
    assert "test_net_f" in doc_e["outgoing_dependencies"]
    assert "test_net_g" in doc_e["incoming_dependencies"]

    # 7. Cleanup verification nodes
    print("\nCleaning up verification test nodes...")
    delete_document("incidents", {"reported_by": "verification-test-network"})
    print("SUCCESS: Verification nodes removed.")

    # Re-run analyzer to restore database network to standard state
    analyze_and_sync_dependencies()

    print("\n==================================================")
    print("CRISIS CASCADE ENGINE TEST SUITE PASSED")
    print("==================================================")


if __name__ == "__main__":
    run_dependency_tests()
