from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pandas as pd

# Telco Customer Churn canonical columns
TELCO_REQUIRED_COLUMNS = [
    "customerID", "gender", "SeniorCitizen", "Partner", "Dependents",
    "tenure", "PhoneService", "MultipleLines", "InternetService",
    "OnlineSecurity", "OnlineBackup", "DeviceProtection", "TechSupport",
    "StreamingTV", "StreamingMovies", "Contract", "PaperlessBilling",
    "PaymentMethod", "MonthlyCharges", "TotalCharges", "Churn",
]

TELCO_FEATURE_COLUMNS = [c for c in TELCO_REQUIRED_COLUMNS if c != "Churn"]

TELCO_NUMERIC_COLUMNS = [
    "SeniorCitizen",
    "tenure",
    "MonthlyCharges",
    "TotalCharges",
]

TELCO_ALLOWED_VALUES = {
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
        "Credit card (automatic)",
    ],
    "Churn": ["Yes", "No"],
}

# Bank Customer Churn canonical columns
BANK_REQUIRED_COLUMNS = [
    "CustomerId", "CreditScore", "Geography", "Gender", "Age",
    "Tenure", "Balance", "NumOfProducts", "HasCrCard",
    "IsActiveMember", "EstimatedSalary", "Exited",
]

BANK_FEATURE_COLUMNS = [c for c in BANK_REQUIRED_COLUMNS if c != "Exited"]

BANK_NUMERIC_COLUMNS = [
    "CreditScore",
    "Age",
    "Tenure",
    "Balance",
    "NumOfProducts",
    "HasCrCard",
    "IsActiveMember",
    "EstimatedSalary",
]

BANK_ALLOWED_VALUES = {
    "Gender": ["Male", "Female"],
    "HasCrCard": [0, 1],
    "IsActiveMember": [0, 1],
    "Exited": [0, 1, "0", "1", "Yes", "No"],
}

# Backward-compatible module constants
REQUIRED_COLUMNS = TELCO_REQUIRED_COLUMNS
NUMERIC_COLUMNS = TELCO_NUMERIC_COLUMNS
ALLOWED_VALUES = TELCO_ALLOWED_VALUES

COLUMN_ALIASES: dict[str, list[str]] = {
    "customerID": ["customer_id", "customer id", "cust_id", "account_id", "client_id"],
    "CustomerId": ["customer_id", "customer id", "customerid", "cust_id", "client_id"],
    "gender": ["sex"],
    "Gender": ["sex", "gender"],
    "SeniorCitizen": ["senior_citizen", "senior citizen"],
    "Partner": ["has_partner"],
    "Dependents": ["has_dependents"],
    "tenure": ["months", "customer_tenure", "tenure_months"],
    "Tenure": ["months", "customer_tenure", "tenure_months", "tenure"],
    "MonthlyCharges": ["monthly_charges", "monthly_charge", "monthly_revenue", "mrr", "monthly_fee"],
    "TotalCharges": ["total_charges", "total_charge", "total_spend", "lifetime_value"],
    "Churn": ["attrition", "churn_status", "is_churn", "churned"],
    "Exited": ["churn", "attrition", "churn_status", "is_churn", "exited"],
}

GENERIC_ID_CANDIDATES = [
    "customerID", "CustomerId", "customer_id", "cust_id", "account_id",
    "client_id", "subscriber_id", "user_id", "id",
]

GENERIC_TARGET_CANDIDATES = [
    "Churn", "churn", "Exited", "exited", "churned", "is_churn",
    "churn_status", "attrition", "target",
]

GENERIC_REVENUE_CANDIDATES = [
    "MonthlyCharges", "monthly_charges", "monthly_revenue", "mrr",
    "monthly_fee", "EstimatedSalary", "Balance", "revenue", "amount",
]

POSITIVE_TARGET_VALUES = {"1", "yes", "true", "y", "t", "churn", "churned", "exited", "lost"}
NEGATIVE_TARGET_VALUES = {"0", "no", "false", "n", "f", "active", "retained", "stayed"}

ENCODINGS_TO_TRY = ("utf-8", "utf-8-sig", "cp1252", "latin1")


def normalize_column_name(column: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(column).lower())


def read_csv_with_fallback(path: Path) -> tuple[pd.DataFrame, str]:
    last_error: Exception | None = None
    for encoding in ENCODINGS_TO_TRY:
        try:
            df = pd.read_csv(path, encoding=encoding)
            return df, encoding
        except UnicodeDecodeError as exc:
            last_error = exc
        except Exception:
            raise
    if last_error is not None:
        raise last_error
    raise ValueError("Unable to read CSV file")


def detect_columns(
    columns: Any,
    required_columns: list[str] | None = None,
) -> dict[str, str]:
    target_cols = TELCO_REQUIRED_COLUMNS if required_columns is None else required_columns
    if not target_cols:
        return {}
    detected: dict[str, str] = {}
    normalized_columns = {
        normalize_column_name(column): str(column)
        for column in columns
    }
    for required in target_cols:
        candidates = [required] + COLUMN_ALIASES.get(required, [])
        for candidate in candidates:
            normalized = normalize_column_name(candidate)
            if normalized in normalized_columns:
                detected[required] = normalized_columns[normalized]
                break
    return detected


def apply_column_mapping(
    df: pd.DataFrame,
    custom_mapping: dict[str, str] | None = None,
    required_columns: list[str] | None = None,
) -> tuple[pd.DataFrame, dict[str, str]]:
    detected = detect_columns(df.columns, required_columns=required_columns)
    allowed_targets = set(required_columns) if required_columns is not None else set(TELCO_REQUIRED_COLUMNS)

    if custom_mapping:
        for target, source in custom_mapping.items():
            if source in df.columns and (not allowed_targets or target in allowed_targets):
                detected[target] = source

    rename_mapping: dict[str, str] = {}
    used_targets: set[str] = set()
    for target, source in detected.items():
        if source in df.columns and source != target and target not in df.columns and target not in used_targets:
            rename_mapping[source] = target
            used_targets.add(target)

    df = df.rename(columns=rename_mapping)
    return df, detected


def _infer_dataset_profile(
    columns: list[str],
    dataset_type: str = "auto",
    custom_mapping: dict[str, str] | None = None,
) -> str:
    requested = (dataset_type or "auto").strip().lower()
    if requested in {"telco", "telco_churn"}:
        return "telco_churn"
    if requested in {"bank", "bank_churn"}:
        return "bank_churn"
    if requested in {"custom", "custom_churn", "generic"}:
        return "custom_churn"

    # Auto-detect against Telco and Bank feature signatures
    mapped_cols = set(columns)
    if custom_mapping:
        mapped_cols.update(custom_mapping.keys())

    telco_hits = len(detect_columns(list(mapped_cols), TELCO_FEATURE_COLUMNS))
    bank_hits = len(detect_columns(list(mapped_cols), BANK_FEATURE_COLUMNS))

    if telco_hits >= 10 and telco_hits >= bank_hits:
        return "telco_churn"
    if bank_hits >= 7 and bank_hits > telco_hits:
        return "bank_churn"
    return "custom_churn"


def _find_first_column(columns: list[str], candidates: list[str]) -> str | None:
    norm_map = {normalize_column_name(c): c for c in columns}
    for cand in candidates:
        norm = normalize_column_name(cand)
        if norm in norm_map:
            return norm_map[norm]
    return None


def compute_data_quality_score(
    *,
    total_rows: int,
    total_columns: int,
    missing_values: int,
    duplicate_rows: int,
    invalid_data_types: int,
    invalid_values: int,
    missing_required_count: int,
    invalid_target_values: int,
) -> float:
    if total_rows <= 0 or total_columns <= 0:
        return 0.0
    total_cells = max(total_rows * total_columns, 1)
    missing_penalty = (missing_values / total_cells) * 40.0
    duplicate_penalty = (duplicate_rows / max(total_rows, 1)) * 20.0
    invalid_type_penalty = (invalid_data_types / total_cells) * 40.0
    invalid_value_penalty = ((invalid_values + invalid_target_values) / total_cells) * 40.0
    schema_penalty = min(missing_required_count * 10.0, 50.0)

    score = 100.0 - (
        missing_penalty
        + duplicate_penalty
        + invalid_type_penalty
        + invalid_value_penalty
        + schema_penalty
    )
    return round(max(0.0, min(100.0, score)), 2)


def validate_csv(
    file_path: str | Path,
    custom_mapping: dict[str, str] | None = None,
    *,
    dataset_type: str = "auto",
    require_target: bool = True,
    target_column: str | None = None,
    id_column: str | None = None,
    revenue_column: str | None = None,
) -> tuple[dict[str, Any], pd.DataFrame | None]:
    path = Path(file_path)

    report: dict[str, Any] = {
        "filename": path.name,
        "dataset_type": "custom_churn",
        "encoding": None,
        "total_rows": 0,
        "total_columns": 0,
        "is_labelled": False,
        "id_column": None,
        "target_column": None,
        "revenue_column": None,
        "missing_required_columns": [],
        "unexpected_columns": [],
        "detected_columns": {},
        "missing_values": 0,
        "missing_by_column": {},
        "duplicate_rows": 0,
        "duplicate_customer_ids": 0,
        "invalid_customer_ids": 0,
        "invalid_values": 0,
        "invalid_data_types": 0,
        "invalid_numeric_values": 0,
        "invalid_target_values": 0,
        "data_quality_score": 0.0,
        "sample_issues": [],
        "validation_errors": [],
        "validation_warnings": [],
    }

    if not path.exists():
        report["validation_errors"].append("CSV file not found.")
        report["validation_status"] = "failed"
        return report, None

    if path.suffix.lower() != ".csv":
        report["validation_errors"].append("Only CSV files are supported.")
        report["validation_status"] = "failed"
        return report, None

    if path.stat().st_size == 0:
        report["validation_errors"].append("CSV file is empty (0 bytes).")
        report["validation_status"] = "failed"
        return report, None

    try:
        df, used_encoding = read_csv_with_fallback(path)
        report["encoding"] = used_encoding
    except pd.errors.EmptyDataError:
        report["validation_errors"].append("Dataset is empty.")
        report["validation_status"] = "failed"
        return report, None
    except Exception as error:
        report["validation_errors"].append(f"CSV reading error: {error}")
        report["validation_status"] = "failed"
        return report, None

    df.columns = df.columns.astype(str).str.strip()
    report["total_rows"], report["total_columns"] = df.shape

    if df.empty or len(df) == 0:
        report["validation_errors"].append("Dataset has no data rows.")
        report["validation_status"] = "failed"
        return report, df

    if len(df) < 10:
        report["validation_warnings"].append(
            f"Extremely small dataset ({len(df)} rows); model training requires at least 15 rows."
        )

    profile = _infer_dataset_profile(list(df.columns), dataset_type=dataset_type, custom_mapping=custom_mapping)
    report["dataset_type"] = profile

    if profile == "telco_churn":
        req_cols = list(TELCO_REQUIRED_COLUMNS if require_target else TELCO_FEATURE_COLUMNS)
        numeric_cols = list(TELCO_NUMERIC_COLUMNS)
        allowed_map = dict(TELCO_ALLOWED_VALUES)
        default_id = "customerID"
        default_target = "Churn"
        default_rev = "MonthlyCharges"
    elif profile == "bank_churn":
        req_cols = list(BANK_REQUIRED_COLUMNS if require_target else BANK_FEATURE_COLUMNS)
        numeric_cols = list(BANK_NUMERIC_COLUMNS)
        allowed_map = dict(BANK_ALLOWED_VALUES)
        default_id = "CustomerId"
        default_target = "Exited"
        default_rev = "EstimatedSalary"
    else:
        req_cols = []
        numeric_cols = []
        allowed_map = {}
        default_id = None
        default_target = None
        default_rev = None

    df, detected = apply_column_mapping(
        df,
        custom_mapping=custom_mapping,
        required_columns=req_cols,
    )
    report["detected_columns"] = detected

    # Trim text values early (including pandas 3.x string dtype)
    for column in df.select_dtypes(include=["object", "str"]).columns:
        df[column] = df[column].map(lambda value: value.strip() if isinstance(value, str) else value)
        df[column] = df[column].replace("", pd.NA)

    if req_cols:
        missing_req = [col for col in req_cols if col not in df.columns]
        report["missing_required_columns"] = missing_req
        expected_set = set(req_cols)
        if profile == "bank_churn":
            expected_set.update({"RowNumber", "Surname"})
        unexpected = [c for c in df.columns if c not in expected_set]
        report["unexpected_columns"] = unexpected
        if unexpected:
            report["validation_warnings"].append(
                f"Unexpected columns detected: {', '.join(unexpected[:10])}"
            )
    else:
        # Custom/generic churn dataset validation
        resolved_id = id_column if (id_column and id_column in df.columns) else _find_first_column(
            list(df.columns), GENERIC_ID_CANDIDATES
        )
        resolved_target = target_column if (target_column and target_column in df.columns) else _find_first_column(
            list(df.columns), GENERIC_TARGET_CANDIDATES
        )
        resolved_rev = revenue_column if (revenue_column and revenue_column in df.columns) else _find_first_column(
            list(df.columns), GENERIC_REVENUE_CANDIDATES
        )

        missing_req = []
        if not resolved_id:
            missing_req.append("customer_id")
        if require_target and not resolved_target:
            missing_req.append("target_column (e.g., Churn or Exited)")
        if df.shape[1] < (3 if require_target else 2):
            report["validation_errors"].append("Dataset must include feature columns alongside ID/target.")

        report["missing_required_columns"] = missing_req
        default_id = resolved_id
        default_target = resolved_target
        default_rev = resolved_rev

    if report["missing_required_columns"]:
        report["validation_errors"].append(
            f"Required columns are missing: {', '.join(report['missing_required_columns'])}"
        )
        report["data_quality_score"] = compute_data_quality_score(
            total_rows=report["total_rows"],
            total_columns=report["total_columns"],
            missing_values=int(df.isna().sum().sum()),
            duplicate_rows=int(df.duplicated().sum()),
            invalid_data_types=0,
            invalid_values=0,
            missing_required_count=len(report["missing_required_columns"]),
            invalid_target_values=0,
        )
        report["validation_status"] = "failed"
        return report, df

    resolved_id_col = id_column if (id_column and id_column in df.columns) else (
        default_id if (default_id and default_id in df.columns) else _find_first_column(list(df.columns), GENERIC_ID_CANDIDATES)
    )
    resolved_target_col = target_column if (target_column and target_column in df.columns) else (
        default_target if (default_target and default_target in df.columns) else _find_first_column(list(df.columns), GENERIC_TARGET_CANDIDATES)
    )
    resolved_rev_col = revenue_column if (revenue_column and revenue_column in df.columns) else (
        default_rev if (default_rev and default_rev in df.columns) else _find_first_column(list(df.columns), GENERIC_REVENUE_CANDIDATES)
    )

    report["id_column"] = resolved_id_col
    report["target_column"] = resolved_target_col
    report["revenue_column"] = resolved_rev_col
    report["is_labelled"] = bool(resolved_target_col and resolved_target_col in df.columns)

    # Missing values (total and per-column)
    missing_counts = {col: int(cnt) for col, cnt in df.isna().sum().items() if int(cnt) > 0}
    report["missing_by_column"] = missing_counts
    report["missing_values"] = int(sum(missing_counts.values()))

    # Duplicate rows
    report["duplicate_rows"] = int(df.duplicated().sum())

    # Customer ID checks
    if resolved_id_col and resolved_id_col in df.columns:
        id_series = df[resolved_id_col]
        invalid_ids = int(id_series.isna().sum())
        non_null_ids = id_series.dropna().astype(str).str.strip()
        dup_ids = int(non_null_ids.duplicated().sum())
        report["invalid_customer_ids"] = invalid_ids
        report["duplicate_customer_ids"] = dup_ids
        if invalid_ids > 0:
            report["validation_errors"].append(
                f"Customer identifier column '{resolved_id_col}' has {invalid_ids} missing values."
            )
        if dup_ids > 0:
            report["validation_warnings"].append(
                f"Duplicate customer IDs detected in '{resolved_id_col}': {dup_ids}."
            )

    # Numeric checks
    if not numeric_cols:
        # Infer numeric-looking columns in custom datasets (exclude ID & target)
        for col in df.columns:
            if col in {resolved_id_col, resolved_target_col}:
                continue
            if pd.api.types.is_numeric_dtype(df[col]):
                numeric_cols.append(col)
            else:
                non_null = df[col].dropna()
                if len(non_null) > 0:
                    parsed = pd.to_numeric(non_null, errors="coerce")
                    if parsed.notna().mean() >= 0.80:
                        numeric_cols.append(col)

    for column in numeric_cols:
        if column not in df.columns:
            continue
        converted = pd.to_numeric(df[column], errors="coerce")
        invalid_mask = df[column].notna() & converted.isna()
        invalid_cnt = int(invalid_mask.sum())
        if invalid_cnt > 0:
            report["invalid_data_types"] += invalid_cnt
            report["invalid_numeric_values"] += invalid_cnt
            sample_rows = (df.index[invalid_mask][:5] + 2).tolist()
            report["sample_issues"].append({
                "column": column,
                "issue": "invalid_numeric_type",
                "count": invalid_cnt,
                "sample_csv_rows": sample_rows,
            })
        df[column] = converted

        if column == resolved_rev_col or "charge" in column.lower() or "tenure" in column.lower() or "salary" in column.lower():
            neg_cnt = int((converted.dropna() < 0).sum())
            if neg_cnt > 0:
                report["invalid_values"] += neg_cnt
                report["validation_errors"].append(
                    f"Column '{column}' contains {neg_cnt} negative values."
                )

    # Categorical checks
    for column, allowed in allowed_map.items():
        if column not in df.columns or column == resolved_target_col:
            continue
        allowed_strs = {str(v) for v in allowed}
        invalid_mask = df[column].notna() & ~df[column].astype(str).isin(allowed_strs)
        invalid_cnt = int(invalid_mask.sum())
        if invalid_cnt > 0:
            report["invalid_values"] += invalid_cnt
            sample_rows = (df.index[invalid_mask][:5] + 2).tolist()
            report["sample_issues"].append({
                "column": column,
                "issue": "invalid_category",
                "count": invalid_cnt,
                "sample_csv_rows": sample_rows,
            })

    # Target / Churn label checks
    if resolved_target_col and resolved_target_col in df.columns:
        target_series = df[resolved_target_col]
        missing_targets = int(target_series.isna().sum())
        if missing_targets > 0:
            report["invalid_target_values"] += missing_targets
            report["validation_warnings"].append(
                f"Target column '{resolved_target_col}' has {missing_targets} missing values."
            )
        valid_labels = POSITIVE_TARGET_VALUES | NEGATIVE_TARGET_VALUES
        non_null_targets = target_series.dropna().astype(str).str.strip().str.lower()
        # Handle float strings like "1.0" / "0.0"
        non_null_targets = non_null_targets.replace({"1.0": "1", "0.0": "0"})
        bad_target_mask = ~non_null_targets.isin(valid_labels)
        bad_target_cnt = int(bad_target_mask.sum())
        if bad_target_cnt > 0:
            report["invalid_target_values"] += bad_target_cnt
            report["validation_errors"].append(
                f"Target column '{resolved_target_col}' contains {bad_target_cnt} invalid churn labels."
            )
        elif non_null_targets.nunique() < 2 and require_target:
            report["validation_warnings"].append(
                f"Target column '{resolved_target_col}' contains only one class; binary training requires both churn and non-churn samples."
            )

    if report["missing_values"] > 0:
        report["validation_warnings"].append("Missing values found.")
    if report["duplicate_rows"] > 0:
        report["validation_warnings"].append("Duplicate rows found.")
    if report["invalid_data_types"] > 0:
        report["validation_errors"].append("Invalid data types found.")
    if report["invalid_values"] > 0:
        report["validation_errors"].append("Invalid values found.")

    report["data_quality_score"] = compute_data_quality_score(
        total_rows=report["total_rows"],
        total_columns=report["total_columns"],
        missing_values=report["missing_values"],
        duplicate_rows=report["duplicate_rows"],
        invalid_data_types=report["invalid_data_types"],
        invalid_values=report["invalid_values"],
        missing_required_count=len(report["missing_required_columns"]),
        invalid_target_values=report["invalid_target_values"],
    )

    report["validation_status"] = "failed" if report["validation_errors"] else "passed"
    return report, df


if __name__ == "__main__":
    sample_path = Path("data/raw/Telco-Customer-Churn.csv")
    if not sample_path.exists():
        sample_path = Path("data/uploads/Telco-Customer-Churn.csv")
    rep, _ = validate_csv(sample_path)
    out = Path("data/processed/validation_report.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, indent=4, default=str), encoding="utf-8")
    print(json.dumps(rep, indent=4))
