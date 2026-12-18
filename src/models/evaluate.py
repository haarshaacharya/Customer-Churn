
import pandas as pd
import joblib
import json

from pathlib import Path

from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
    classification_report
)

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_PATH = BASE_DIR / "data/processed/cleaned_data.csv"
MODEL_PATH = BASE_DIR / "models/best_churn_model.pkl"
OUTPUT_DIR = BASE_DIR / "data/processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Load cleaned dataset and trained model
df = pd.read_csv(DATA_PATH)
model = joblib.load(MODEL_PATH)

# Prepare features and target
df = df.dropna(subset=["Churn"]).copy()
df = df.drop(columns=["customerID"], errors="ignore")

X = df.drop(columns=["Churn"])
y = df["Churn"].map({"No": 0, "Yes": 1})

if y.isna().any():
    raise ValueError("Unexpected values found in Churn column.")

# Recreate exact 60/20/20 split from train.py
X_dev, X_test, y_dev, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=42,
    stratify=y
)

X_train, X_val, y_train, y_val = train_test_split(
    X_dev,
    y_dev,
    test_size=0.25,
    random_state=42,
    stratify=y_dev
)

# Final test predictions
y_pred = model.predict(X_test)
y_prob = model.predict_proba(X_test)[:, 1]

# Calculate metrics
metrics = {
    "model_name": joblib.load(
        BASE_DIR / "models/model_info.pkl"
    )["model_name"],
    "test_rows": len(X_test),
    "accuracy": float(accuracy_score(y_test, y_pred)),
    "precision": float(
        precision_score(y_test, y_pred, zero_division=0)
    ),
    "recall": float(
        recall_score(y_test, y_pred, zero_division=0)
    ),
    "f1_score": float(
        f1_score(y_test, y_pred, zero_division=0)
    ),
    "roc_auc": float(roc_auc_score(y_test, y_prob)),
    "confusion_matrix": confusion_matrix(
        y_test, y_pred
    ).tolist()
}

# Classification report
report = classification_report(
    y_test,
    y_pred,
    output_dict=True,
    zero_division=0
)

metrics["classification_report"] = report

# Save evaluation results
output_path = OUTPUT_DIR / "evaluation_report.json"

with open(output_path, "w", encoding="utf-8") as file:
    json.dump(metrics, file, indent=4)

# Display results
print("\nMODEL EVALUATION")
print("--------------------------")
print("Model:", metrics["model_name"])
print("Test rows:", metrics["test_rows"])

print("Accuracy:", round(metrics["accuracy"], 4))
print("Precision:", round(metrics["precision"], 4))
print("Recall:", round(metrics["recall"], 4))
print("F1 Score:", round(metrics["f1_score"], 4))
print("ROC-AUC:", round(metrics["roc_auc"], 4))

print("\nConfusion Matrix:")
print(confusion_matrix(y_test, y_pred))

print("\nClassification Report:")
print(classification_report(
    y_test, y_pred, zero_division=0
))

print("\nEvaluation report saved:", output_path)
print("Evaluation completed!")
