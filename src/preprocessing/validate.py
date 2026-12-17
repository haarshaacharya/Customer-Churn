
import pandas as pd
import json
from pathlib import Path

REQUIRED_COLUMNS = [
    "customerID", "gender", "SeniorCitizen", "Partner", "Dependents",
    "tenure", "PhoneService", "MultipleLines", "InternetService",
    "OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport",
    "StreamingTV", "StreamingMovies", "Contract", "PaperlessBilling",
    "PaymentMethod", "MonthlyCharges", "TotalCharges", "Churn"
]

NUMERIC_COLUMNS = [
    "SeniorCitizen", "tenure", "MonthlyCharges", "TotalCharges"
]

ALLOWED_VALUES = {
    "gender": ["Male", "Female"],
    "SeniorCitizen": [0, 1],
    "Partner": ["Yes", "No"],
    "Dependents": ["Yes", "No"],
    "PhoneService": ["Yes", "No"],
    "MultipleLines": ["Yes", "No", "No phone service"],
    "InternetService": ["DSL", "Fiber optic", "No"],
    "OnlineSecurity": ["Yes", "No", "No internet service"],
    "OnlineBackup": ["Yes", "No", "No internet service"],
    "DeviceProtection": ["Yes", "No", "No internet service"],
    "TechSupport": ["Yes", "No", "No internet service"],
    "StreamingTV": ["Yes", "No", "No internet service"],
    "StreamingMovies": ["Yes", "No", "No internet service"],
    "Contract": ["Month-to-month", "One year", "Two year"],
    "PaperlessBilling": ["Yes", "No"],
    "PaymentMethod": [
        "Electronic check", "Mailed check",
        "Bank transfer (automatic)", "Credit card (automatic)"
    ],
    "Churn": ["Yes", "No"]
}


def validate_csv(file_path):
    path = Path(file_path)

    report = {
        "filename": path.name,
        "total_rows": 0,
        "total_columns": 0,
        "missing_required_columns": [],
        "missing_values": 0,
        "duplicate_rows": 0,
        "invalid_values": 0,
        "invalid_data_types": 0,
        "validation_errors": [],
        "validation_warnings": []
    }

    if not path.exists():
        report["validation_errors"].append("CSV file not found.")
        report["validation_status"] = "failed"
        return report, None

    if path.suffix.lower() != ".csv":
        report["validation_errors"].append("Only CSV files are supported.")
        report["validation_status"] = "failed"
        return report, None

    try:
        df = pd.read_csv(path)
    except Exception as error:
        report["validation_errors"].append(f"CSV reading error: {error}")
        report["validation_status"] = "failed"
        return report, None

    df.columns = df.columns.str.strip()
    report["total_rows"], report["total_columns"] = df.shape

    if df.empty:
        report["validation_errors"].append("Dataset is empty.")

    report["missing_required_columns"] = [
        col for col in REQUIRED_COLUMNS if col not in df.columns
    ]

    if report["missing_required_columns"]:
        report["validation_errors"].append(
            "Required columns are missing."
        )
        report["validation_status"] = "failed"
        return report, df

    # Normalize text and whitespace-only cells
    for column in df.select_dtypes(include=["object"]).columns:
        df[column] = df[column].map(
            lambda value: value.strip() if isinstance(value, str) else value
        )
        df[column] = df[column].replace("", pd.NA)

    report["missing_values"] = int(df.isna().sum().sum())
    report["duplicate_rows"] = int(df.duplicated().sum())

    for column in NUMERIC_COLUMNS:
        converted = pd.to_numeric(df[column], errors="coerce")
        invalid = df[column].notna() & converted.isna()
        report["invalid_data_types"] += int(invalid.sum())
        df[column] = converted

    for column, allowed in ALLOWED_VALUES.items():
        invalid = df[column].notna() & ~df[column].isin(allowed)
        report["invalid_values"] += int(invalid.sum())

    if report["missing_values"] > 0:
        report["validation_warnings"].append("Missing values found.")

    if report["duplicate_rows"] > 0:
        report["validation_warnings"].append("Duplicate rows found.")

    if report["invalid_data_types"] > 0:
        report["validation_errors"].append("Invalid data types found.")

    if report["invalid_values"] > 0:
        report["validation_errors"].append("Invalid categorical values found.")

    report["validation_status"] = (
        "failed" if report["validation_errors"] else "passed"
    )

    return report, df


if __name__ == "__main__":
    file_path = "data/raw/Telco-Customer-Churn.csv"

    report, df = validate_csv(file_path)

    output_path = Path("data/processed/validation_report.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as file:
        json.dump(report, file, indent=4, default=str)

    print(json.dumps(report, indent=4))
