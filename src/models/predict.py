
import pandas as pd
import joblib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

MODEL_PATH = BASE_DIR / "models" / "best_churn_model.pkl"
DATA_PATH = BASE_DIR / "data" / "raw" / "Telco-Customer-Churn.csv"

# Load trained model and dataset
model = joblib.load(MODEL_PATH)
df = pd.read_csv(DATA_PATH)

# Preserve customer IDs
customer_ids = df["customerID"]

# Apply same cleaning as training
df["TotalCharges"] = pd.to_numeric(
    df["TotalCharges"], errors="coerce"
)

# Prepare features
X = df.drop(columns=["customerID", "Churn"])

# Predict probabilities
probabilities = model.predict_proba(X)[:, 1]

# Assign risk levels
def get_risk(probability):
    if probability < 0.30:
        return "Low"
    elif probability < 0.60:
        return "Medium"
    return "High"

# Create prediction results
results = pd.DataFrame({
    "customerID": customer_ids,
    "churn_probability": probabilities.round(4),
    "risk_level": [get_risk(p) for p in probabilities],
    "predicted_churn": (probabilities >= 0.5).astype(int)
})

# Save predictions
OUTPUT_PATH = BASE_DIR / "data" / "processed"
OUTPUT_PATH.mkdir(parents=True, exist_ok=True)

results.to_csv(
    OUTPUT_PATH / "churn_predictions.csv",
    index=False
)

print("\nFirst 10 predictions:")
print(results.head(10))

print("\nRisk distribution:")
print(results["risk_level"].value_counts())

print("\nPredictions saved successfully!")
