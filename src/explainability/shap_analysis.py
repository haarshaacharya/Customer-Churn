
import pandas as pd
import joblib
import shap

from pathlib import Path
from sklearn.model_selection import train_test_split

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_PATH = BASE_DIR / "data/processed/cleaned_data.csv"
MODEL_PATH = BASE_DIR / "models/best_churn_model.pkl"
OUTPUT_DIR = BASE_DIR / "data/processed"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Load cleaned dataset and trained model
df = pd.read_csv(DATA_PATH)

df = df.drop(columns=["customerID"], errors="ignore")

X = df.drop(columns=["Churn"])
y = df["Churn"].map({"No": 0, "Yes": 1})

# Recreate the exact 60/20/20 split used during training
X_train, X_temp, y_train, y_temp = train_test_split(
    X, y,
    test_size=0.4,
    random_state=42,
    stratify=y
)

X_validation, X_test, y_validation, y_test = train_test_split(
    X_temp, y_temp,
    test_size=0.5,
    random_state=42,
    stratify=y_temp
)

# Load trained pipeline
model = joblib.load(MODEL_PATH)

preprocessor = model.named_steps["preprocessor"]
classifier = model.named_steps["classifier"]

# Transform training and test data
X_train_processed = preprocessor.transform(X_train)
X_test_processed = preprocessor.transform(X_test)

# Convert sparse matrices to dense arrays
if hasattr(X_train_processed, "toarray"):
    X_train_processed = X_train_processed.toarray()

if hasattr(X_test_processed, "toarray"):
    X_test_processed = X_test_processed.toarray()

feature_names = preprocessor.get_feature_names_out()

# SHAP background and test samples
background = X_train_processed[:100]
samples = X_test_processed[:10]

# Logistic Regression SHAP explainer
explainer = shap.LinearExplainer(
    classifier,
    background
)

shap_values = explainer(samples)

# Extract churn class explanations
values = shap_values.values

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
