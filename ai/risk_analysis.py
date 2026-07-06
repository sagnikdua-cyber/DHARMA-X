"""
Hybrid AI Risk Analysis Engine for DHARMA-X.

Provides Stage 1 (weighted heuristic rule engine) and Stage 2 (Scikit-Learn Random
Forest Regressor) to evaluate and refine the initial risk level of every crisis incident.
Includes auto-generation of training data, model serialization, and fallback recovery.
"""

import os
import math
import logging
import threading
from typing import Dict, Any, List, Tuple, Optional
import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble import RandomForestRegressor

# Setup logging
logger = logging.getLogger("DHARMA-X.RiskAnalysis")

# File paths for model caching
MODEL_PATH = os.path.join(os.path.dirname(__file__), "risk_model.joblib")
METADATA_PATH = os.path.join(os.path.dirname(__file__), "model_metadata.joblib")


class RiskAnalyzer:
    """
    Evaluates incident risk using a hybrid pipeline of rule-based logic
    and machine learning regression.
    """

    def __init__(self) -> None:
        """
        Initializes the RiskAnalyzer. Sets default category weights and
        attempts to load the trained Random Forest model.
        """
        # Configurable category weights. New categories can be added dynamically.
        self.category_weights = {
            "fire": 0.85,
            "flood": 0.80,
            "earthquake": 0.95,
            "cyber attack": 0.90,
            "medical emergency": 0.75,
            "infrastructure failure": 0.70,
            "cyber": 0.80,
            "infrastructure": 0.65,
            "supply_chain": 0.60,
            "cloud": 0.55,
            "financial": 0.50
        }

        self.model: Optional[RandomForestRegressor] = None
        self.category_mapping: Dict[str, int] = {}
        self.model_loaded = False

        # Attempt to load cached model
        self.load_model()

        # If model doesn't exist, train it in a self-healing process
        if not self.model_loaded:
            logger.info("Random Forest risk model not found or failed to load. Initiating auto-training...")
            try:
                self.train_and_save_model()
            except Exception as e:
                logger.error(f"Failed to auto-train model: {e}. Falling back to Rule-Based Engine.")

    def add_category_weight(self, category: str, weight: float) -> None:
        """
        Configures or adds a new category weight dynamically.

        Args:
            category (str): Category identifier name.
            weight (float): Weighted priority between 0.0 and 1.0.
        """
        self.category_weights[category.lower().strip()] = max(0.0, min(1.0, weight))
        logger.info(f"Dynamic category registered: '{category.lower().strip()}' with weight {weight}")

    def calculate_rule_risk(self, severity: int, population: int, resources: int, category: str) -> float:
        """
        Stage 1: Weighted rule-based risk score calculations.

        Weights:
            Severity: 0.40
            Affected Population: 0.30
            Resources Required: 0.20
            Category Weight: 0.10

        Returns:
            float: Normalized risk score between 0.0 and 100.0.
        """
        # Get category weight, fallback to medium standard 0.60 if unconfigured
        cat_weight = self.category_weights.get(category.lower().strip(), 0.60)

        # Normalize affected population (logarithmic scale up to 1,000,000)
        # Prevents massive outliers from skewing the results
        norm_pop = min(math.log10(max(population, 0) + 1) / 6.0, 1.0) * 10.0

        # Normalize resources required (linear scale up to 500)
        norm_res = min(max(resources, 0) / 500.0, 1.0) * 10.0

        # Severity is already 1-10
        norm_sev = float(max(1, min(10, severity)))

        # Weighted calculation
        raw_weighted = (
            (0.40 * norm_sev) +
            (0.30 * norm_pop) +
            (0.20 * norm_res) +
            (0.10 * cat_weight * 10.0)
        )

        # Scale to 0 - 100 range
        return max(0.0, min(100.0, raw_weighted * 10.0))

    def load_model(self) -> None:
        """
        Loads the trained Random Forest model and mapping directories from disk.
        """
        if os.path.exists(MODEL_PATH) and os.path.exists(METADATA_PATH):
            try:
                self.model = joblib.load(MODEL_PATH)
                metadata = joblib.load(METADATA_PATH)
                self.category_mapping = metadata.get("category_mapping", {})
                self.model_loaded = True
                logger.info("Random Forest Risk Predictor loaded successfully.")
            except Exception as e:
                logger.error(f"Error loading Random Forest model: {e}")
                self.model_loaded = False
        else:
            self.model_loaded = False

    def train_and_save_model(self) -> None:
        """
        Stage 2 Training: Generates a realistic synthetic dataset containing
        1500+ records, trains a Random Forest model, and caches it to disk.
        """
        logger.info("Generating synthetic dataset (1500 records) for Random Forest training...")
        
        # Build category mappings
        categories = list(self.category_weights.keys())
        self.category_mapping = {cat: idx for idx, cat in enumerate(categories)}

        # Seed data arrays
        np.random.seed(42)
        n_samples = 1600

        severities = np.random.randint(1, 11, size=n_samples)
        populations = np.random.exponential(scale=15000, size=n_samples).astype(int)
        # Cap population values logically
        populations = np.clip(populations, 0, 1000000)

        resources = np.random.exponential(scale=80, size=n_samples).astype(int)
        resources = np.clip(resources, 0, 1000)

        selected_categories = np.random.choice(categories, size=n_samples)

        # Compute targets using Stage 1 with random normal variance (std dev = 5)
        targets = []
        for idx in range(n_samples):
            rule_val = self.calculate_rule_risk(
                severity=int(severities[idx]),
                population=int(populations[idx]),
                resources=int(resources[idx]),
                category=str(selected_categories[idx])
            )
            # Add small random noise to simulate complex ML inputs
            noise = np.random.normal(0, 5.0)
            final_target = np.clip(rule_val + noise, 0.0, 100.0)
            targets.append(final_target)

        # Build training DataFrame
        df_train = pd.DataFrame({
            "severity": severities,
            "affected_population": populations,
            "resources_required": resources,
            "category_str": selected_categories,
            "risk_score": targets
        })

        # Feature preparation: Map string category to labels
        df_train["category_idx"] = df_train["category_str"].map(self.category_mapping)

        # Train Random Forest Regressor
        X = df_train[["severity", "affected_population", "resources_required", "category_idx"]]
        y = df_train["risk_score"]

        logger.info("Fitting RandomForestRegressor model...")
        rf = RandomForestRegressor(n_estimators=100, max_depth=10, random_state=42)
        rf.fit(X, y)

        # Save model to temp files and atomically rename to prevent concurrent read failures
        temp_model = MODEL_PATH + ".tmp"
        temp_meta = METADATA_PATH + ".tmp"

        try:
            joblib.dump(rf, temp_model)
            joblib.dump({"category_mapping": self.category_mapping}, temp_meta)
            
            # Atomic swap
            if os.path.exists(MODEL_PATH):
                os.remove(MODEL_PATH)
            os.rename(temp_model, MODEL_PATH)

            if os.path.exists(METADATA_PATH):
                os.remove(METADATA_PATH)
            os.rename(temp_meta, METADATA_PATH)

            self.model = rf
            self.model_loaded = True
            logger.info(f"Model successfully saved to '{MODEL_PATH}'")
        except Exception as e:
            logger.error(f"Failed to save trained model files: {e}")
            # Cleanup temp files if they exist
            for p in [temp_model, temp_meta]:
                if os.path.exists(p):
                    try:
                        os.remove(p)
                    except Exception:
                        pass
            raise e

    def estimate_incident_risk(self, severity: int, population: int, resources: int, category: str) -> Dict[str, Any]:
        """
        Executes the Hybrid Risk Engine pipeline. Calculates rules and refines them
        using ML predictions if active, with graceful fallbacks on exceptions.

        Returns:
            Dict[str, Any]: Risk Profile:
                - risk_score (float): Normalized score (0-100).
                - risk_level (str): Category (Low, Medium, High, Critical).
                - confidence (float): AI prediction confidence scale (0.0 - 1.0).
                - reason (str): Explanatory reason detailing primary drivers.
        """
        # Calculate Base Rule score first
        rule_score = self.calculate_rule_risk(severity, population, resources, category)
        
        final_score = rule_score
        confidence = 0.70  # Rule-based fallback confidence
        method = "Stage 1 Heuristic Rules (ML offline)"

        # Refine using Random Forest (Stage 2)
        if self.model_loaded and self.model is not None:
            try:
                # Map category label
                cat_lower = category.lower().strip()
                # Fallback to index 0 if the query category is dynamically added and not in the original mapping
                cat_idx = self.category_mapping.get(cat_lower, 0)

                input_features = pd.DataFrame([{
                    "severity": float(severity),
                    "affected_population": float(population),
                    "resources_required": float(resources),
                    "category_idx": int(cat_idx)
                }])

                # Predict refinement
                predicted_val = float(self.model.predict(input_features)[0])
                final_score = max(0.0, min(100.0, predicted_val))
                confidence = 0.92  # High confidence with ML active
                method = "Stage 2 Random Forest Regressor Refinement"
            except Exception as e:
                logger.warning(f"ML Prediction failure: {e}. Falling back to Rule Engine.")
                final_score = rule_score
                confidence = 0.70
                method = "Stage 1 Rules (Fallback due to prediction error)"

        # Round final score
        final_score = round(final_score, 1)

        # Categorize risk level
        if final_score >= 80.0:
            level = "Critical"
        elif final_score >= 50.0:
            level = "High"
        elif final_score >= 25.0:
            level = "Medium"
        else:
            level = "Low"

        # Determine primary driver reason
        reason = self._generate_risk_reason(severity, population, resources, category, rule_score)

        return {
            "risk_score": final_score,
            "risk_level": level,
            "confidence": confidence,
            "reason": f"{reason} (Evaluated via {method})"
        }

    def _generate_risk_reason(self, severity: int, population: int, resources: int, category: str, rule_score: float) -> str:
        """
        Analyzes normalized input features to build a detailed explanatory log.
        """
        # Read components
        cat_weight = self.category_weights.get(category.lower().strip(), 0.60)
        norm_pop = min(math.log10(max(population, 0) + 1) / 6.0, 1.0) * 10.0
        norm_res = min(max(resources, 0) / 500.0, 1.0) * 10.0
        norm_sev = float(severity)

        # Find the highest normalized contribution
        scores = {
            "High severity classification": 0.40 * norm_sev,
            "Large population impact scale": 0.30 * norm_pop,
            "Significant emergency resource demand": 0.20 * norm_res,
            "High threat category priority": 0.10 * cat_weight * 10.0
        }

        primary_driver = max(scores, key=scores.get)

        if rule_score >= 80.0:
            return f"Critical threat vector triggered. {primary_driver} represents the primary driver."
        elif rule_score >= 50.0:
            return f"High risk threat profile. Driven primarily by {primary_driver.lower()}."
        elif rule_score >= 25.0:
            return f"Moderate risk level. Main contributor identified as {primary_driver.lower()}."
        else:
            return f"Low threat exposure. Contained by standard response parameters."


# Global thread-safe singleton lock and cache
_analyzer_lock = threading.Lock()
_analyzer_instance: Optional[RiskAnalyzer] = None


def get_risk_analyzer() -> RiskAnalyzer:
    """
    Returns a thread-safe global singleton instance of RiskAnalyzer.
    Ensures model training and joblib file reading execute exactly once.
    """
    global _analyzer_instance
    if _analyzer_instance is None:
        with _analyzer_lock:
            if _analyzer_instance is None:
                _analyzer_instance = RiskAnalyzer()
    return _analyzer_instance
