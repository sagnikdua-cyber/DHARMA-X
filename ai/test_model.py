"""
Verification script for the DHARMA-X AI Risk Analysis Engine.

Triggers automatic model training, checks the presence of model joblib artifacts,
runs a sample prediction, and reports confidence and details.
"""

import os
import sys

# Ensure import paths resolve correctly
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ai.risk_analysis import RiskAnalyzer, MODEL_PATH, METADATA_PATH


def test_risk_analyzer() -> None:
    print("==================================================")
    print("DHARMA-X AI RISK ENGINE TEST SUITE")
    print("==================================================")

    # 1. Clean up old model files if any exist to verify clean training boot
    if os.path.exists(MODEL_PATH):
        try:
            os.remove(MODEL_PATH)
            print("Removed existing model file to test clean boot training.")
        except Exception as e:
            print(f"Note: Could not remove old model file: {e}")
            
    if os.path.exists(METADATA_PATH):
        try:
            os.remove(METADATA_PATH)
        except Exception:
            pass

    # 2. Instantiate RiskAnalyzer (triggers training on missing files)
    print("\nInstantiating RiskAnalyzer (training should execute)...")
    analyzer = RiskAnalyzer()

    # 3. Assert model files were created
    if not os.path.exists(MODEL_PATH) or not os.path.exists(METADATA_PATH):
        print("FAIL: Model or metadata files were not generated on disk.")
        sys.exit(1)
    print("SUCCESS: Model files successfully created and cached in ai/ directory.")

    # 4. Assert model loaded successfully
    if not analyzer.model_loaded:
        print("FAIL: Analyzer reports model_loaded = False.")
        sys.exit(1)
    print("SUCCESS: Analyzer successfully initialized and loaded random forest.")

    # 5. Run test predictions (Critical incident scenario)
    print("\nEstimating Risk Profile 1 (Critical Case)...")
    risk_critical = analyzer.estimate_incident_risk(
        severity=10,
        population=150000,
        resources=450,
        category="cyber attack"
    )
    print(f"Risk Score: {risk_critical['risk_score']}%")
    print(f"Risk Level: {risk_critical['risk_level']}")
    print(f"Model Confidence: {int(risk_critical['confidence'] * 100)}%")
    print(f"AI Reason: {risk_critical['reason']}")

    assert risk_critical["risk_level"] == "Critical"
    assert risk_critical["confidence"] == 0.92

    # 6. Run test predictions (Low incident scenario)
    print("\nEstimating Risk Profile 2 (Low Case)...")
    risk_low = analyzer.estimate_incident_risk(
        severity=1,
        population=0,
        resources=0,
        category="financial"
    )
    print(f"Risk Score: {risk_low['risk_score']}%")
    print(f"Risk Level: {risk_low['risk_level']}")
    print(f"Model Confidence: {int(risk_low['confidence'] * 100)}%")
    print(f"AI Reason: {risk_low['reason']}")

    assert risk_low["risk_level"] == "Low"

    # 7. Test model loading from pre-existing file (does not retrain)
    print("\nInstantiating second RiskAnalyzer (should load directly from cached files)...")
    import time
    start_time = time.time()
    analyzer_cached = RiskAnalyzer()
    duration = time.time() - start_time
    
    print(f"Load duration: {duration:.4f} seconds.")
    if duration > 1.0:
        print("WARNING: Model load took longer than expected (should not retrain).")
    else:
        print("SUCCESS: Fast load confirmed (retraining bypassed).")

    print("\n==================================================")
    print("AI RISK ENGINE TEST SUITE PASSED")
    print("==================================================")


if __name__ == "__main__":
    test_risk_analyzer()
