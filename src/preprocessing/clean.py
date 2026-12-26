from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

from src.preprocessing.validate import (
    GENERIC_ID_CANDIDATES,
    GENERIC_REVENUE_CANDIDATES,
    GENERIC_TARGET_CANDIDATES,
    NEGATIVE_TARGET_VALUES,
    POSITIVE_TARGET_VALUES,
    TELCO_NUMERIC_COLUMNS,
    BANK_NUMERIC_COLUMNS,
    _find_first_column,
    compute_data_quality_score,
    read_csv_with_fallback,
)


def _normalize_target_value(val: Any) -> Any:
    if pd.isna(val):
        return pd.NA
    text = str(val).strip().lower()
    if text in {"1.0"}:
        text = "1"
    elif text in {"0.0"}:
        text = "0"
    if text in POSITIVE_TARGET_VALUES:
        return "Yes"
    if text in NEGATIVE_TARGET_VALUES:
        return "No"
    return val


def clean_dataset(
    input_path: str | Path,
    output_path: str | Path | None = None,
    *,
    id_column: str | None = None,
    target_column: str | None = None,
    revenue_column: str | None = None,
    impute_missing_features: bool = False,
) -> dict[str, Any]:
    """
    Safely clean a customer churn CSV without altering the original uploaded file
    or leaking target/future information into training features.
    """
    input_path = Path(input_path)
    if not input_path.exists():
        raise FileNotFoundError(f"Dataset not found: {input_path}")

    df, encoding_used = read_csv_with_fallback(input_path)
    original_rows = len(df)
    operations: list[str] = []

    # 1. Strip column names and string values safely across pandas object/str dtypes
    df.columns = df.columns.astype(str).str.strip()
    for column in df.select_dtypes(include=["object", "str"]).columns:
        df[column] = df[column].map(lambda value: value.strip() if isinstance(value, str) else value)
        df[column] = df[column].replace("", pd.NA)
    operations.append("Trimmed whitespace and normalized empty strings to NULL")

    resolved_id = id_column if (id_column and id_column in df.columns) else _find_first_column(
        list(df.columns), GENERIC_ID_CANDIDATES
    )
    resolved_target = target_column if (target_column and target_column in df.columns) else _find_first_column(
        list(df.columns), GENERIC_TARGET_CANDIDATES
    )
    resolved_revenue = revenue_column if (revenue_column and revenue_column in df.columns) else _find_first_column(
        list(df.columns), GENERIC_REVENUE_CANDIDATES
    )

    missing_before_initial = int(df.isna().sum().sum())
    duplicate_count = int(df.duplicated().sum())

    before_stats = {
        "rows": original_rows,
        "columns": int(len(df.columns)),
        "missing_values": missing_before_initial,
        "duplicate_rows": duplicate_count,
    }

    # 2. Remove exact duplicate rows without dropping distinct customer rows
    if duplicate_count > 0:
        df = df.drop_duplicates().copy()
        operations.append(f"Removed {duplicate_count} exact duplicate row(s)")

    # 3. Coerce numeric columns (known profiles + numeric-like columns) without touching ID or target
    candidate_numeric = set(TELCO_NUMERIC_COLUMNS) | set(BANK_NUMERIC_COLUMNS)
    numeric_columns: list[str] = []
    for col in df.columns:
        if col in {resolved_id, resolved_target}:
            continue
        if col in candidate_numeric or pd.api.types.is_numeric_dtype(df[col]):
            numeric_columns.append(col)
        else:
            non_null = df[col].dropna()
            if len(non_null) > 0 and pd.to_numeric(non_null, errors="coerce").notna().mean() >= 0.80:
                numeric_columns.append(col)

    invalid_values_fixed = 0
    for column in numeric_columns:
        if column in df.columns:
            original = df[column].copy()
            df[column] = pd.to_numeric(df[column], errors="coerce")
            invalid_values_fixed += int((original.notna() & df[column].isna()).sum())

    if invalid_values_fixed > 0:
        operations.append(f"Coerced {invalid_values_fixed} invalid numeric entries to NULL")

    # 4. Standardize binary target labels only if present (never impute missing target labels!)
    if resolved_target and resolved_target in df.columns:
        df[resolved_target] = df[resolved_target].map(_normalize_target_value)
        operations.append(f"Normalized binary target column '{resolved_target}' labels to Yes/No")

    missing_before = int(df.isna().sum().sum())

    # 5. Optional feature imputation (disabled by default for ML pipelines to prevent train/test leakage)
    imputed_cells = 0
    if impute_missing_features:
        for column in numeric_columns:
            if column in df.columns and df[column].isna().any():
                median_value = df[column].median()
                if pd.notna(median_value):
                    imputed_cells += int(df[column].isna().sum())
                    df[column] = df[column].fillna(median_value)

        categorical_columns = [
            c for c in df.select_dtypes(include=["object", "str", "category"]).columns
            if c not in {resolved_id, resolved_target}
        ]
        for column in categorical_columns:
            if df[column].isna().any():
                mode_values = df[column].mode(dropna=True)
                if not mode_values.empty:
                    imputed_cells += int(df[column].isna().sum())
                    df[column] = df[column].fillna(mode_values.iloc[0])
        if imputed_cells > 0:
            operations.append(f"Imputed {imputed_cells} missing feature values (target/ID untouched)")
    else:
        operations.append("Deferred missing feature imputation to train-only ML pipeline (leakage prevention)")

    missing_after = int(df.isna().sum().sum())
    duplicates_after = int(df.duplicated().sum())

    after_stats = {
        "rows": int(len(df)),
        "columns": int(len(df.columns)),
        "missing_values": missing_after,
        "duplicate_rows": duplicates_after,
    }

    quality_before = compute_data_quality_score(
        total_rows=before_stats["rows"],
        total_columns=before_stats["columns"],
        missing_values=before_stats["missing_values"],
        duplicate_rows=before_stats["duplicate_rows"],
        invalid_data_types=invalid_values_fixed,
        invalid_values=0,
        missing_required_count=0,
        invalid_target_values=0,
    )
    quality_after = compute_data_quality_score(
        total_rows=after_stats["rows"],
        total_columns=after_stats["columns"],
        missing_values=after_stats["missing_values"],
        duplicate_rows=after_stats["duplicate_rows"],
        invalid_data_types=0,
        invalid_values=0,
        missing_required_count=0,
        invalid_target_values=0,
    )

    if output_path is None:
        out_path = Path("data/processed/cleaned_data.csv")
    else:
        out_path = Path(output_path)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)

    report_path = out_path.with_name(f"{out_path.stem}_report.json")
    report: dict[str, Any] = {
        "input_file": str(input_path),
        "output_file": str(out_path),
        "report_file": str(report_path),
        "encoding": encoding_used,
        "id_column": resolved_id,
        "target_column": resolved_target,
        "revenue_column": resolved_revenue,
        "original_rows": original_rows,
        "final_rows": int(len(df)),
        "duplicates_removed": duplicate_count,
        "missing_values_before": missing_before,
        "missing_values_after": missing_after,
        "invalid_numeric_values_fixed": invalid_values_fixed,
        "imputation_deferred_to_pipeline": not impute_missing_features,
        "total_columns": int(len(df.columns)),
        "before_stats": before_stats,
        "after_stats": after_stats,
        "data_quality_score_before": quality_before,
        "data_quality_score_after": quality_after,
        "operations": operations,
        "cleaning_status": "passed",
    }

    report_path.write_text(json.dumps(report, indent=4), encoding="utf-8")
    return report


if __name__ == "__main__":
    src_file = Path("data/raw/Telco-Customer-Churn.csv")
    if not src_file.exists():
        src_file = Path("data/uploads/Telco-Customer-Churn.csv")
    rep = clean_dataset(src_file)
    print(json.dumps(rep, indent=4))
