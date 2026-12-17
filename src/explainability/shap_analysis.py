
import pandas as pd
import joblib
import shap

from pathlib import Path
from sklearn.model_selection import train_test_split

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_PATH = BASE_DIR / "data/raw/Telco-Customer-Churn.csv"
MODEL_PATH = BASE_DIR / "models/best_churn_model.pkl"
OUTPUT_DIR = BASE_DIR / "data/processed"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Load dataset and model
df = pd.read_csv(DATA_PATH)

df["TotalCharges"] = pd.to_numeric(
    df["TotalCharges"], errors="coerce"
)

df = df.drop(columns=["customerID"])

X = df.drop(columns=["Churn"])
y = df["Churn"].map({"No": 0, "Yes": 1})

# Same train-test split
X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

# Load trained pipeline
model = joblib.load(MODEL_PATH)

# Extract preprocessing and classifier
preprocessor = model.named_steps["preprocessor"]
classifier = model.named_steps["classifier"]

# Convert raw data into numerical features
X_train_processed = preprocessor.transform(X_train)
X_test_processed = preprocessor.transform(X_test)

# Get transformed feature names
feature_names = preprocessor.get_feature_names_out()

# Convert to DataFrames
background = pd.DataFrame(
    X_train_processed[:50],
    columns=feature_names
)

samples = pd.DataFrame(
    X_test_processed[:10],
    columns=feature_names
)

# SHAP TreeExplainer for XGBoost
explainer = shap.TreeExplainer(classifier)

shap_values = explainer(samples)

# Extract churn class explanations
values = shap_values.values

if values.ndim == 3:
    values = values[:, :, 1]

# Global feature importance
importance = pd.DataFrame({
    "feature": feature_names,
    "mean_absolute_shap": abs(values).mean(axis=0)
}).sort_values(
    "mean_absolute_shap",
    ascending=False
)

importance.to_csv(
    OUTPUT_DIR / "shap_feature_importance.csv",
    index=False
)

# Individual customer explanation
individual = pd.DataFrame({
    "feature": feature_names,
    "shap_value": values[0]
}).sort_values(
    "shap_value",
    key=abs,
    ascending=False
)

individual.to_csv(
    OUTPUT_DIR / "shap_customer_explanation.csv",
    index=False
)

print("\nTop 10 Churn Influencing Features:")
print(importance.head(10).to_string(index=False))

print("\nFirst Customer Explanation:")
print(individual.head(10).to_string(index=False))

print("\nSHAP analysis completed successfully!")
