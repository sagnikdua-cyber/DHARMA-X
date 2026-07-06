"""
MongoDB Connection and CRUD Verification Script for DHARMA-X.

Securely loads credentials via environment variables, tests connections, runs pings,
and executes a complete insert-find-delete cycle on the incidents collection.
"""

import os
import sys
from typing import Dict, Any

# Adjust path to resolve imports from root level
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from database.mongodb import (
    connect_database,
    check_health,
    insert_document,
    find_one_document,
    delete_document,
    count_documents
)


def run_test_suite() -> None:
    """
    Executes automated CRUD tests against the configured MongoDB Atlas collection.
    """
    print("==================================================")
    print("DHARMA-X DATABASE INTEGRATION TEST SUITE")
    print("==================================================")

    # 1. MongoDB Connection & Status Verification
    client = connect_database(max_retries=2, retry_delay=1)
    if client is None:
        print("FAIL: Unable to initialize connection. Review environment configuration.")
        sys.exit(1)

    print("Database Connected Successfully")

    # Diagnostic inspection
    diagnostics = check_health()
    print(f"Diagnostic Name: {diagnostics.get('Database Name')}")
    print(f"Diagnostic Collections: {diagnostics.get('Collections')}")
    print(f"Diagnostic Status: {diagnostics.get('Connection Status')}")
    print("--------------------------------------------------")

    # 2. Insert test document
    test_id = "inc_test_verify_999"
    sample_incident: Dict[str, Any] = {
        "_id": test_id,
        "incident_id": test_id,
        "title": "Pipeline Integration Verification Mock",
        "severity": "low",
        "category": "cloud",
        "status": "active",
        "affected_systems": ["Storage Broker"],
        "financial_impact": 0.0,
        "reported_at": "2026-06-29T12:00:00Z",
        "description": "Temporary document created by automation for pipeline integrity checks."
    }

    try:
        print("Running INSERT validation...")
        inserted_id = insert_document("incidents", sample_incident)
        print(f"Successfully inserted test document ID: {inserted_id}")
        
        # 3. Read document back and print details
        print("Running FIND validation...")
        record = find_one_document("incidents", {"incident_id": test_id})
        
        if not record:
            print("FAIL: Inserted document could not be retrieved from collection.")
            sys.exit(1)
            
        print(f"Successfully retrieved record: {record}")
        
        # 4. Clean up and delete
        print("Running DELETE validation...")
        deleted_count = delete_document("incidents", {"incident_id": test_id})
        print(f"Documents deleted: {deleted_count}")
        
        # 5. Verify deletion
        residual_count = count_documents("incidents", {"incident_id": test_id})
        if residual_count != 0:
            print("FAIL: Document deletion verification failed. Residual record remains.")
            sys.exit(1)

        print("--------------------------------------------------")
        print("CRUD Test Passed")
        print("==================================================")
        
    except Exception as e:
        print(f"FAIL: Integration testing crashed with error: {e}")
        # Emergency deletion clean-up
        try:
            delete_document("incidents", {"incident_id": test_id})
        except Exception:
            pass
        sys.exit(1)


if __name__ == "__main__":
    run_test_suite()
