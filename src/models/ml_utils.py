from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd
import shap
from sklearn.linear_model import LogisticRegression

from src.preprocessing.validate import (
    GENERIC_ID_CANDIDATES,
    GENERIC_REVENUE_CANDIDATES,
    GENERIC_TARGET_CANDIDATES,
    NEGATIVE_TARGET_VALUES,
    POSITIVE_TARGET_VALUES,
    _find_first_column,
)

RISK_THRESHOLDS = {
    "high": ">= 0.70",
    "medium": "0.40 - 0.699",
    "low": "< 0.40",
}

NON_FEATURE_METADATA_COLUMNS = {"rownumber", "surname"}


def get_risk_level(probability: float) -> str:
    if probability >= 0.70:
        return "high"
    if probability >= 0.40:
        return "medium"
    return "low"


def resolve_dataset_columns(
    df: pd.DataFrame,
    *,
    id_column: str | None = None,
    target_column: str | None = None,
    revenue_column: str | None = None,
) -> tuple[str | None, str | None, str | None]:
    cols = list(df.columns)
    resolved_id = id_column if (id_column and id_column in df.columns) else _find_first_column(
        cols, GENERIC_ID_CANDIDATES
    )
    resolved_target = target_column if (target_column and target_column in df.columns) else _find_first_column(
        cols, GENERIC_TARGET_CANDIDATES
    )
    resolved_rev = revenue_column if (revenue_column and revenue_column in df.columns) else _find_first_column(
        cols, GENERIC_REVENUE_CANDIDATES
    )
    return resolved_id, resolved_target, resolved_rev


def build_feature_matrix(
    df: pd.DataFrame,
    *,
    id_column: str | None,
    target_column: str | None,
) -> pd.DataFrame:
    drop_cols: list[str] = []
    for col in df.columns:
        if col == id_column or col == target_column:
            drop_cols.append(col)
        elif col.strip().lower() in NON_FEATURE_METADATA_COLUMNS:
            drop_cols.append(col)
    return df.drop(columns=drop_cols, errors="ignore")


def encode_binary_target(series: pd.Series) -> pd.Series:
    def _map_val(val: Any) -> float:
        if pd.isna(val):
            return np.nan
        s = str(val).strip().lower()
        if s in {"1.0"}:
            s = "1"
        elif s in {"0.0"}:
            s = "0"
        if s in POSITIVE_TARGET_VALUES:
            return 1.0
        if s in NEGATIVE_TARGET_VALUES:
            return 0.0
        return np.nan

    mapped = series.map(_map_val)
    if mapped.isna().any():
        bad_vals = series[mapped.isna()].dropna().unique().tolist()[:5]
        raise ValueError(f"Unsupported binary churn label values: {bad_vals}")
    return mapped.astype(int)


def readable_feature_name(feature: str) -> str:
    """Convert encoded sklearn ColumnTransformer feature names into clean human-readable labels."""
    raw = str(feature).strip()
    raw = re.sub(r"^(num|cat|numeric|categorical)__", "", raw, flags=re.IGNORECASE)

    exact_map = {
        "tenure": "Customer Tenure",
        "monthlycharges": "Monthly Charges",
        "totalcharges": "Total Charges",
        "seniorcitizen": "Senior Citizen",
        "creditscore": "Credit Score",
        "age": "Customer Age",
        "balance": "Account Balance",
        "numofproducts": "Number of Products",
        "hascrcard": "Has Credit Card",
        "isactivemember": "Active Member Status",
        "estimatedsalary": "Estimated Salary",
        "onlinesecurity": "Online Security",
        "onlinebackup": "Online Backup",
        "deviceprotection": "Device Protection",
        "techsupport": "Technical Support",
        "paperlessbilling": "Paperless Billing",
        "paymentmethod": "Payment Method",
        "internetservice": "Internet Service",
        "phoneservice": "Phone Service",
        "multiplelines": "Multiple Lines",
        "streamingtv": "Streaming TV",
        "streamingmovies": "Streaming Movies",
    }

    low = raw.lower()
    if low in exact_map:
        return exact_map[low]

    categorical_prefixes = {
        "contract": "Contract",
        "internetservice": "Internet Service",
        "paymentmethod": "Payment Method",
        "phoneservice": "Phone Service",
        "multiplelines": "Multiple Lines",
        "onlinesecurity": "Online Security",
        "onlinebackup": "Online Backup",
        "deviceprotection": "Device Protection",
        "techsupport": "Technical Support",
        "streamingtv": "Streaming TV",
        "streamingmovies": "Streaming Movies",
        "paperlessbilling": "Paperless Billing",
        "gender": "Gender",
        "partner": "Partner",
        "dependents": "Dependents",
        "geography": "Geography",
    }

    for prefix in sorted(categorical_prefixes, key=len, reverse=True):
        if low.startswith(prefix + "_"):
            category = raw[len(prefix) + 1:].strip()
            pretty_cat = category.replace("_", " ")
            return f"{categorical_prefixes[prefix]}: {pretty_cat}"

    # Generic fallback for arbitrary custom dataset columns: split col_value cleanly
    if "_" in raw:
        parts = raw.split("_", 1)
        col_label = re.sub(r"([a-z])([A-Z])", r"\1 \2", parts[0]).replace("_", " ").title()
        val_label = parts[1].replace("_", " ").strip()
        if val_label:
            return f"{col_label}: {val_label}"

    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", raw).replace("_", " ")
    return re.sub(r"\s+", " ", spaced).strip().title()


def create_shap_explainer(classifier: Any, background_X: np.ndarray) -> tuple[Any, float]:
    """Instantiate the appropriate SHAP explainer for linear or tree models."""
    if isinstance(classifier, LogisticRegression):
        explainer = shap.LinearExplainer(classifier, background_X)
    else:
        explainer = shap.TreeExplainer(classifier)

    base_value = explainer.expected_value
    if isinstance(base_value, (list, tuple, np.ndarray)):
        arr = np.asarray(base_value).ravel()
        base_float = float(arr[-1]) if len(arr) > 0 else 0.0
    else:
        base_float = float(base_value)

    return explainer, base_float


def extract_shap_matrix(explainer: Any, batch_X: np.ndarray) -> np.ndarray:
    """Compute 2D SHAP values array (n_samples, n_features) for positive churn class."""
    shap_out = explainer(batch_X)
    values = getattr(shap_out, "values", shap_out)
    if isinstance(values, list):
        values = values[-1]
    arr = np.asarray(values, dtype=float)
    if arr.ndim == 3:
        arr = arr[:, :, 1] if arr.shape[2] > 1 else arr[:, :, 0]
    return arr
