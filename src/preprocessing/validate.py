import pandas as pd
import json
import re
from pathlib import Path


# Required columns for Telco Customer Churn dataset
REQUIRED_COLUMNS = [
    "customerID", "gender", "SeniorCitizen", "Partner", "Dependents",
    "tenure", "PhoneService", "MultipleLines", "InternetService",
    "OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport",
    "StreamingTV", "StreamingMovies", "Contract", "PaperlessBilling",
    "PaymentMethod", "MonthlyCharges", "TotalCharges", "Churn"
]


# Numeric columns
NUMERIC_COLUMNS = [
    "SeniorCitizen",
    "tenure",
    "MonthlyCharges",
    "TotalCharges"
]


# Alternative column names
COLUMN_ALIASES = {
    "customerID": ["customer_id", "customer id"],
    "gender": ["sex"],
    "SeniorCitizen": ["senior_citizen", "senior citizen"],
    "Partner": ["has_partner"],
    "Dependents": ["has_dependents"],
    "tenure": ["months", "customer_tenure"],
    "MonthlyCharges": ["monthly_charges", "monthly_charge"],
    "TotalCharges": ["total_charges", "total_charge"],
    "Churn": ["exited", "attrition", "churn_status"]
}


# Allowed categorical values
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
        "Electronic check",
        "Mailed check",
        "Bank transfer (automatic)",
        "Credit card (automatic)"
    ],
    "Churn": ["Yes", "No"]
}


# Normalize column names
def normalize_column_name(column):
    return re.sub(r"[^a-z0-9]", "", str(column).lower())


# Automatically detect columns
def detect_columns(columns):

    detected = {}

    normalized_columns = {
        normalize_column_name(column): column
        for column in columns
    }

    for required in REQUIRED_COLUMNS:

        candidates = [required] + COLUMN_ALIASES.get(required, [])

        for candidate in candidates:

            normalized = normalize_column_name(candidate)

            if normalized in normalized_columns:

                detected[required] = normalized_columns[normalized]
                break

    return detected


# Apply automatic and custom column mapping
def apply_column_mapping(df, custom_mapping=None):

    detected = detect_columns(df.columns)

    if custom_mapping:

        for target, source in custom_mapping.items():

            if source in df.columns and target in REQUIRED_COLUMNS:
                detected[target] = source

    rename_mapping = {}

    for target, source in detected.items():

        if source in df.columns and source != target:
            rename_mapping[source] = target

    df = df.rename(columns=rename_mapping)

    return df, detected


# Main CSV validation function
def validate_csv(file_path, custom_mapping=None):

    path = Path(file_path)

    report = {
        "filename": path.name,
        "total_rows": 0,
        "total_columns": 0,
        "missing_required_columns": [],
        "detected_columns": {},
        "missing_values": 0,
        "duplicate_rows": 0,
        "invalid_values": 0,
        "invalid_data_types": 0,
        "validation_errors": [],
        "validation_warnings": []
    }

    # Check file existence
    if not path.exists():

        report["validation_errors"].append("CSV file not found.")
        report["validation_status"] = "failed"

        return report, None

    # Check file extension
    if path.suffix.lower() != ".csv":

        report["validation_errors"].append(
            "Only CSV files are supported."
        )

        report["validation_status"] = "failed"

        return report, None

    # Read CSV
    try:

        df = pd.read_csv(path)

    except Exception as error:

        report["validation_errors"].append(
            f"CSV reading error: {error}"
        )

        report["validation_status"] = "failed"

        return report, None

    # Clean column names
    df.columns = df.columns.astype(str).str.strip()

    report["total_rows"], report["total_columns"] = df.shape

    # Check empty dataset
    if df.empty:

        report["validation_errors"].append(
            "Dataset is empty."
        )

    # Automatic and custom column detection
    df, detected = apply_column_mapping(df, custom_mapping)

    report["detected_columns"] = detected

    # Find missing required columns
    report["missing_required_columns"] = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if report["missing_required_columns"]:

        report["validation_errors"].append(
            "Required columns are missing."
        )

        report["validation_status"] = "failed"

        return report, df

    # Trim text values
    for column in df.select_dtypes(include=["object"]).columns:

        df[column] = df[column].map(
            lambda value: value.strip()
            if isinstance(value, str)
            else value
        )

        df[column] = df[column].replace("", pd.NA)

    # Missing values
    report["missing_values"] = int(
        df.isna().sum().sum()
    )

    # Duplicate rows
    report["duplicate_rows"] = int(
        df.duplicated().sum()
    )

    # Numeric data validation
    for column in NUMERIC_COLUMNS:

        converted = pd.to_numeric(
            df[column],
            errors="coerce"
        )

        invalid = (
            df[column].notna()
            & converted.isna()
        )

        report["invalid_data_types"] += int(
            invalid.sum()
        )

        df[column] = converted

    # Categorical data validation
    for column, allowed in ALLOWED_VALUES.items():

        invalid = (
            df[column].notna()
            & ~df[column].isin(allowed)
        )

        report["invalid_values"] += int(
            invalid.sum()
        )

    # Validation warnings
    if report["missing_values"] > 0:

        report["validation_warnings"].append(
            "Missing values found."
        )

    if report["duplicate_rows"] > 0:

        report["validation_warnings"].append(
            "Duplicate rows found."
        )

    # Validation errors
    if report["invalid_data_types"] > 0:

        report["validation_errors"].append(
            "Invalid data types found."
        )

    if report["invalid_values"] > 0:

        report["validation_errors"].append(
            "Invalid categorical values found."
        )

    # Final validation status
    report["validation_status"] = (
        "failed"
        if report["validation_errors"]
        else "passed"
    )

    return report, df


# Run validation directly
if __name__ == "__main__":

    file_path = "data/raw/Telco-Customer-Churn.csv"

    report, df = validate_csv(file_path)

    output_path = Path(
        "data/processed/validation_report.json"
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with open(
        output_path,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            report,
            file,
            indent=4,
            default=str
        )

    print(json.dumps(report, indent=4))