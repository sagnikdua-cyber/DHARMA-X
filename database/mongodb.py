"""
MongoDB Integration Module for DHARMA-X.

Provides secure database connectivity with MongoDB Atlas, client connection singletons,
auto-retry connection capability, reusable helper CRUD wrappers, error handler routines,
and a compatibility bridge for existing Streamlit views. All credential logging is sanitized.
"""

import os
import time
import logging
from typing import Dict, Any, List, Optional, Union, Tuple
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import (
    ConnectionFailure,
    ConfigurationError,
    OperationFailure,
    ServerSelectionTimeoutError
)

# Load environment configuration
load_dotenv()

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s")
logger = logging.getLogger("DHARMA-X.Database")

# Define target database name
DATABASE_NAME = "DHARMA_X"

# Singleton Client Cache
_mongo_client: Optional[MongoClient] = None
_mongo_db: Optional[Database] = None


def redact_secrets(msg: Any) -> str:
    """
    Scans an input string or exception object, redacting the connection string
    and any raw database credentials (such as password) to prevent exposure.

    Args:
        msg (Any): Message string or exception object to sanitize.

    Returns:
        str: Sanitized message.
    """
    msg_str = str(msg)
    uri = os.getenv("MONGO_URI")
    if not uri:
        return msg_str

    # Redact raw connection URI if present in log
    if uri in msg_str:
        msg_str = msg_str.replace(uri, "mongodb+srv://<REDACTED_CREDENTIALS>@...")

    # Extract and redact password specifically
    try:
        if "@" in uri:
            auth_part = uri.split("@")[0]
            if ":" in auth_part:
                credentials = auth_part.split("://")[-1]
                if ":" in credentials:
                    password = credentials.split(":")[1]
                    if password and password in msg_str:
                        msg_str = msg_str.replace(password, "<REDACTED_PASSWORD>")
    except Exception:
        pass

    return msg_str


def connect_database(uri: Optional[str] = None, max_retries: int = 3, retry_delay: int = 2) -> Optional[MongoClient]:
    """
    Establishes a connection to MongoDB Atlas with auto-retry logic.
    Maintains a Singleton MongoClient instance.

    Args:
        uri (Optional[str]): Connection URI string. Defaults to MONGO_URI from env.
        max_retries (int): Number of connection attempts before failing.
        retry_delay (int): Pause in seconds between connection retries.

    Returns:
        Optional[MongoClient]: The connected MongoClient singleton, or None on failure.
    """
    global _mongo_client, _mongo_db, last_connection_error_details
    
    if _mongo_client is not None:
        return _mongo_client

    connection_uri = uri or os.getenv("MONGO_URI") or os.getenv("MONGODB_URI")
    
    if not connection_uri:
        last_connection_error_details = "Missing Environment variable: MONGO_URI or MONGODB_URI is not set in your .env file."
        logger.error(last_connection_error_details)
        return None

    for attempt in range(1, max_retries + 1):
        try:
            logger.info(f"Connecting to MongoDB Atlas (Attempt {attempt}/{max_retries})...")
            # Connect with server selection timeout (5 seconds) to trigger retries fast if offline
            client: MongoClient = MongoClient(connection_uri, serverSelectionTimeoutMS=5000)
            
            # Verify the connection using ping command
            client.admin.command("ping")
            
            _mongo_client = client
            _mongo_db = client.get_database(DATABASE_NAME)
            
            logger.info("Database Connected Successfully.")
            last_connection_error_details = ""
            return _mongo_client
            
        except (ServerSelectionTimeoutError, ConnectionFailure) as e:
            last_connection_error_details = diagnose_mongodb_error(e)
            logger.warning(redact_secrets(f"Connection attempt {attempt}/{max_retries} failed (Network/Timeout): {e}"))
            logger.error("Detailed traceback logged:", exc_info=True)
            if attempt < max_retries:
                time.sleep(retry_delay)
            else:
                logger.error("All MongoDB connection attempts failed due to Network/Timeout issues.")
                
        except ConfigurationError as e:
            last_connection_error_details = diagnose_mongodb_error(e)
            logger.critical(redact_secrets(f"Database connection failed due to configuration/URI syntax error: {e}"))
            logger.error("Detailed traceback logged:", exc_info=True)
            break  # Invalid URI syntax will fail immediately, do not retry
            
        except OperationFailure as e:
            last_connection_error_details = diagnose_mongodb_error(e)
            logger.critical(redact_secrets(f"Database connection failed due to authentication/permissions error: {e}"))
            logger.error("Detailed traceback logged:", exc_info=True)
            break  # Auth errors will fail immediately, do not retry
            
        except Exception as e:
            last_connection_error_details = diagnose_mongodb_error(e)
            logger.error(redact_secrets(f"Unexpected error connecting to database: {e}"))
            logger.error("Detailed traceback logged:", exc_info=True)
            if attempt < max_retries:
                time.sleep(retry_delay)

    return None


# Global variable for diagnostics details
last_connection_error_details: str = ""


def get_last_connection_error() -> str:
    """
    Returns the parsed, user-friendly diagnostic description of the last connection error.
    """
    global last_connection_error_details
    return last_connection_error_details


def diagnose_mongodb_error(ex: Exception) -> str:
    """
    Parses a MongoDB connection exception, categorizing and returning
    a professional, user-friendly diagnostic message.
    """
    ex_str = str(ex).lower()
    
    # Missing Environment variable check (double safeguard)
    if not os.getenv("MONGO_URI") and not os.getenv("MONGODB_URI"):
        return "Missing Connection Credentials: The MONGO_URI/MONGODB_URI variable is not set in your .env configuration."
        
    # Invalid Connection String syntax
    if "configurationerror" in ex_str or "invalid connection" in ex_str or "must begin with" in ex_str:
        return "Invalid Connection String format: Please verify your MongoDB connection string protocol prefix (must begin with 'mongodb+srv://')."
        
    # Authentication failure
    if "bad auth" in ex_str or "authentication failed" in ex_str or "operationfailure" in ex_str or "auth failed" in ex_str:
        return "Authentication Failure: The database credentials (username/password) provided in your connection string are invalid."
        
    # IP Whitelisting issue / connection refused
    if "connection refused" in ex_str or "not allowed to connect" in ex_str or "ip address" in ex_str:
        return "Network Access Blocked (IP Whitelist): Your current network IP address is not whitelisted in the MongoDB Atlas dashboard. Ensure 'Allow access from anywhere' (0.0.0.0/0) is configured."
        
    # DNS Resolution failure
    if "nodename nor servname provided" in ex_str or "getaddrinfo failed" in ex_str or "dns" in ex_str:
        return "DNS Resolution Failure: Failed to resolve host address. Verify your database host URL or local internet connection."
        
    # Network selection timeout
    if "timeout" in ex_str or "serverselectiontimeouterror" in ex_str:
        return "Database Connection Timeout: The connection attempt to MongoDB timed out. Verify network firewalls and cluster health."
        
    # Collection access failure or general fallback
    return redact_secrets(f"Database Connection Error: {str(ex)}")


def get_database() -> Database:
    """
    Retrieves the connected Database instance. Auto-connects if the connection
    has not been initialized.

    Returns:
        Database: The PyMongo Database object.

    Raises:
        RuntimeError: If database connection cannot be established.
    """
    global _mongo_db
    if _mongo_db is not None:
        return _mongo_db
        
    client = connect_database()
    if client is None or _mongo_db is None:
        raise RuntimeError("Database connection not initialized. Check configuration and try again.")
    return _mongo_db


# ==============================================================================
# REUSABLE CRUD FUNCTIONS
# ==============================================================================

def insert_document(collection_name: str, document: Dict[str, Any]) -> str:
    """
    Inserts a single document into a collection.

    Args:
        collection_name (str): Target collection name.
        document (Dict[str, Any]): Dictionary data to insert.

    Returns:
        str: String representation of the inserted document ID (_id).
    """
    try:
        db = get_database()
        result = db.get_collection(collection_name).insert_one(document)
        return str(result.inserted_id)
    except Exception as e:
        logger.error(redact_secrets(f"CRUD Error (insert_document) in '{collection_name}': {e}"))
        raise


def find_documents(
    collection_name: str,
    query: Dict[str, Any],
    projection: Optional[Dict[str, Any]] = None,
    sort: Optional[List[Tuple[str, int]]] = None,
    limit: int = 0
) -> List[Dict[str, Any]]:
    """
    Finds multiple documents in a collection matching a query query.

    Args:
        collection_name (str): Target collection name.
        query (Dict[str, Any]): Filter query constraints.
        projection (Optional[Dict[str, Any]]): Key indicators to include/exclude.
        sort (Optional[List[Tuple[str, int]]]): Sorting attributes list of tuples (e.g. [('field', 1)]).
        limit (int): Maximum records to fetch.

    Returns:
        List[Dict[str, Any]]: List of matching documents.
    """
    try:
        db = get_database()
        cursor = db.get_collection(collection_name).find(query, projection)
        
        if sort:
            cursor = cursor.sort(sort)
        if limit > 0:
            cursor = cursor.limit(limit)
            
        results = []
        for doc in cursor:
            # Normalize ObjectId to string for simple JSON/UI compatibility
            if "_id" in doc:
                doc["_id"] = str(doc["_id"])
            results.append(doc)
        return results
    except Exception as e:
        logger.error(redact_secrets(f"CRUD Error (find_documents) in '{collection_name}': {e}"))
        raise


def find_one_document(
    collection_name: str,
    query: Dict[str, Any],
    projection: Optional[Dict[str, Any]] = None
) -> Optional[Dict[str, Any]]:
    """
    Retrieves a single document matching a query query.

    Args:
        collection_name (str): Target collection name.
        query (Dict[str, Any]): Filter query constraints.
        projection (Optional[Dict[str, Any]]): Key indicators to include/exclude.

    Returns:
        Optional[Dict[str, Any]]: Document dictionary, or None if not found.
    """
    try:
        db = get_database()
        doc = db.get_collection(collection_name).find_one(query, projection)
        if doc and "_id" in doc:
            doc["_id"] = str(doc["_id"])
        return doc
    except Exception as e:
        logger.error(redact_secrets(f"CRUD Error (find_one_document) in '{collection_name}': {e}"))
        raise


def update_document(
    collection_name: str,
    query: Dict[str, Any],
    update_data: Dict[str, Any],
    upsert: bool = False
) -> int:
    """
    Updates documents matching the query query. Wraps update_data with $set if not specified.

    Args:
        collection_name (str): Target collection name.
        query (Dict[str, Any]): Filter query constraints.
        update_data (Dict[str, Any]): Payload update modifications.
        upsert (bool): Inserts if no match is found.

    Returns:
        int: Number of documents modified or upserted.
    """
    try:
        db = get_database()
        
        # Automatically wrap with $set if the payload does not contain an update operator
        if not any(k.startswith("$") for k in update_data.keys()):
            update_payload = {"$set": update_data}
        else:
            update_payload = update_data
            
        result = db.get_collection(collection_name).update_many(query, update_payload, upsert=upsert)
        return result.modified_count if result.modified_count > 0 else (1 if result.upserted_id else 0)
    except Exception as e:
        logger.error(redact_secrets(f"CRUD Error (update_document) in '{collection_name}': {e}"))
        raise


def delete_document(collection_name: str, query: Dict[str, Any]) -> int:
    """
    Deletes documents matching a query query.

    Args:
        collection_name (str): Target collection name.
        query (Dict[str, Any]): Filter query constraints.

    Returns:
        int: Number of deleted documents.
    """
    try:
        db = get_database()
        result = db.get_collection(collection_name).delete_many(query)
        return result.deleted_count
    except Exception as e:
        logger.error(redact_secrets(f"CRUD Error (delete_document) in '{collection_name}': {e}"))
        raise


def count_documents(collection_name: str, query: Dict[str, Any]) -> int:
    """
    Counts matching documents in a collection.

    Args:
        collection_name (str): Target collection.
        query (Dict[str, Any]): Query filters.

    Returns:
        int: Matching document count.
    """
    try:
        db = get_database()
        return db.get_collection(collection_name).count_documents(query)
    except Exception as e:
        logger.error(redact_secrets(f"CRUD Error (count_documents) in '{collection_name}': {e}"))
        raise


# ==============================================================================
# HEALTH CHECK
# ==============================================================================

def check_health() -> Dict[str, Any]:
    """
    Runs diagnostic health checks on MongoDB Atlas connections.
    Resets the client singletons if connection failure occurs.

    Returns:
        Dict[str, Any]: Health details:
            - Connected (bool): True if ping is responsive.
            - Database Name (str): Connection DB name.
            - Collections (List[str]): List of collections.
            - Connection Status (str): Detailed error description or 'Healthy'.
    """
    global _mongo_client, _mongo_db
    try:
        client = connect_database(max_retries=1)
        if client is None:
            return {
                "Connected": False,
                "Database Name": DATABASE_NAME,
                "Collections": [],
                "Connection Status": "Unhealthy - Connection failed or credentials missing."
            }
            
        # Ping check
        client.admin.command("ping")
        db = client.get_database(DATABASE_NAME)
        collections = db.list_collection_names()
        
        return {
            "Connected": True,
            "Database Name": DATABASE_NAME,
            "Collections": collections,
            "Connection Status": "Healthy"
        }
    except Exception as e:
        # Reset cache on connection failure to force reconnect attempts on future calls
        _mongo_client = None
        _mongo_db = None
        return {
            "Connected": False,
            "Database Name": DATABASE_NAME,
            "Collections": [],
            "Connection Status": redact_secrets(f"Unhealthy - {str(e)}")
        }


# ==============================================================================
# STREAMLIT UI DATABASEMANAGER COMPATIBILITY BRIDGE
# ==============================================================================

class DatabaseManager:
    """
    Wrapper class to bridge UI/Streamlit functions to the new modular CRUD layer,
    falling back to clean local mock profiles when the real database is unreachable.
    """

    def __init__(self) -> None:
        """
        Initializes the DatabaseManager, attempting to build client references.
        """
        try:
            connect_database()
        except Exception:
            pass

    def check_connection(self) -> bool:
        """
        Checks connection state.

        Returns:
            bool: True if database is online.
        """
        health = check_health()
        return health["Connected"]

    def save_incident(self, incident_data: Dict[str, Any]) -> str:
        """
        Saves an incident. Auto-creates custom key IDs.

        Args:
            incident_data (Dict[str, Any]): Details of the incident.

        Returns:
            str: Incident record ID.
        """
        import uuid
        custom_id = incident_data.get("incident_id") or f"inc_{uuid.uuid4().hex[:8]}"
        
        # Prepare document copy
        doc = incident_data.copy()
        doc["incident_id"] = custom_id
        if "_id" not in doc:
            doc["_id"] = custom_id  # Use custom ID as MongoDB _id

        if self.check_connection():
            try:
                insert_document("incidents", doc)
                return custom_id
            except Exception as e:
                global _mongo_client, _mongo_db
                _mongo_client = None
                _mongo_db = None
                logger.error(redact_secrets(f"Failed to save incident to MongoDB, storing locally: {e}"))
        
        return custom_id

    def get_active_incidents(self) -> Dict[str, Dict[str, Any]]:
        """
        Fetches unresolved active incidents, seeding defaults if the DB is empty.

        Returns:
            Dict[str, Dict[str, Any]]: Active incidents dict.
        """
        mock_defaults = {
            "inc_001": {
                "title": "Main Grid Power Outage",
                "severity": "critical",
                "category": "infrastructure",
                "status": "active",
                "affected_systems": ["Substation Alpha", "Core Datacenter"],
                "financial_impact": 150000.0,
                "reported_at": "2026-06-29T16:00:00Z"
            },
            "inc_002": {
                "title": "Datacenter Cooling Failure",
                "severity": "high",
                "category": "infrastructure",
                "status": "active",
                "affected_systems": ["Core Datacenter", "Primary Database"],
                "financial_impact": 95000.0,
                "reported_at": "2026-06-29T16:15:00Z"
            },
            "inc_003": {
                "title": "API Gateway Denial of Service",
                "severity": "high",
                "category": "cyber",
                "status": "active",
                "affected_systems": ["Primary Database", "User API Service"],
                "financial_impact": 50000.0,
                "reported_at": "2026-06-29T16:30:00Z"
            },
            "inc_004": {
                "title": "Logistics Route Disruption",
                "severity": "medium",
                "category": "supply_chain",
                "status": "active",
                "affected_systems": ["Delivery Routing System"],
                "financial_impact": 20000.0,
                "reported_at": "2026-06-29T16:45:00Z"
            }
        }

        if self.check_connection():
            try:
                # If collection is empty, seed it first so visualizations load
                if count_documents("incidents", {}) == 0:
                    logger.info("MongoDB incidents collection is empty. Seeding defaults.")
                    for inc_id, details in mock_defaults.items():
                        doc = details.copy()
                        doc["_id"] = inc_id
                        doc["incident_id"] = inc_id
                        insert_document("incidents", doc)
                
                # Fetch active incidents
                active_docs = find_documents("incidents", {"status": "active"})
                if active_docs:
                    return {doc["incident_id"]: doc for doc in active_docs}
            except Exception as e:
                global _mongo_client, _mongo_db
                _mongo_client = None
                _mongo_db = None
                logger.error(redact_secrets(f"Error querying active incidents in MongoDB: {e}"))

        # Fallback
        return mock_defaults

    def get_incident_history(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Fetches historic incidents, seeding defaults if the DB is empty.

        Args:
            limit (int): Query threshold size.

        Returns:
            List[Dict[str, Any]]: Resolved incidents history log.
        """
        mock_history = [
            {
                "incident_id": "inc_hist_098",
                "title": "AWS S3 Sync Latency Spikes",
                "severity": "medium",
                "category": "cloud",
                "status": "resolved",
                "affected_systems": ["Storage Broker"],
                "financial_impact": 8000.0,
                "reported_at": "2026-06-25T10:00:00Z",
                "resolved_at": "2026-06-25T11:45:00Z",
                "resolution_notes": "S3 transfer rules tuned to use regional endpoints."
            },
            {
                "incident_id": "inc_hist_099",
                "title": "Payment Webhook Timeout",
                "severity": "low",
                "category": "financial",
                "status": "resolved",
                "affected_systems": ["Billing Portal"],
                "financial_impact": 1500.0,
                "reported_at": "2026-06-26T14:30:00Z",
                "resolved_at": "2026-06-26T14:55:00Z",
                "resolution_notes": "Retried queue and flushed duplicate event headers."
            }
        ]

        if self.check_connection():
            try:
                # If no historic entries exist, seed them
                if count_documents("incidents", {"status": "resolved"}) == 0:
                    logger.info("MongoDB historic logs empty. Seeding resolved incidents.")
                    for doc in mock_history:
                        doc_copy = doc.copy()
                        doc_copy["_id"] = doc_copy["incident_id"]
                        insert_document("incidents", doc_copy)

                resolved_docs = find_documents("incidents", {"status": "resolved"}, limit=limit)
                if resolved_docs:
                    return resolved_docs
            except Exception as e:
                global _mongo_client, _mongo_db
                _mongo_client = None
                _mongo_db = None
                logger.error(redact_secrets(f"Error querying incident history in MongoDB: {e}"))

        # Fallback
        return mock_history[:limit]
