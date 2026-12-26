from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.preprocessing.validate import (
    GENERIC_ID_CANDIDATES,
    GENERIC_REVENUE_CANDIDATES,
    GENERIC_TARGET_CANDIDATES,
    POSITIVE_TARGET_VALUES,
    _find_first_column,
    read_csv_with_fallback,
)


def compute_eda_summary(file_path: str | Path) -> dict[str, Any]:
    """Compute exploratory data analysis metrics strictly from an actual CSV file."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Dataset file not found: {path}")

    df, _ = read_csv_with_fallback(path)
    df.columns = df.columns.astype(str).str.strip()

    id_col = _find_first_column(list(df.columns), GENERIC_ID_CANDIDATES)
    target_col = _find_first_column(list(df.columns), GENERIC_TARGET_CANDIDATES)
    revenue_col = _find_first_column(list(df.columns), GENERIC_REVENUE_CANDIDATES)

    churn_binary: pd.Series | None = None
    churn_distribution: list[dict[str, Any]] = []
    overall_churn_rate: float | None = None

    if target_col and target_col in df.columns:
        normalized = df[target_col].dropna().astype(str).str.strip().str.lower().replace({"1.0": "1", "0.0": "0"})
        churn_binary = normalized.map(lambda v: 1 if v in POSITIVE_TARGET_VALUES else 0)
        total_labelled = int(len(churn_binary))
        churn_count = int((churn_binary == 1).sum())
        retained_count = total_labelled - churn_count
        overall_churn_rate = round((churn_count / total_labelled), 4) if total_labelled > 0 else None
        churn_distribution = [
            {
                "label": "Churned",
                "count": churn_count,
                "percentage": round((churn_count / total_labelled) * 100, 2) if total_labelled else 0.0,
            },
            {
                "label": "Retained",
                "count": retained_count,
                "percentage": round((retained_count / total_labelled) * 100, 2) if total_labelled else 0.0,
            },
        ]

    # Numeric feature stats
    numeric_summary: list[dict[str, Any]] = []
    for col in df.columns:
        if col in {id_col, target_col}:
            continue
        series = pd.to_numeric(df[col], errors="coerce") if not pd.api.types.is_numeric_dtype(df[col]) else df[col]
        if pd.api.types.is_numeric_dtype(df[col]) and series.dropna().shape[0] > 0:
            clean_s = series.dropna().astype(float)
            counts, bin_edges = np.histogram(clean_s, bins=min(8, max(1, clean_s.nunique())))
            histogram = [
                {
                    "range": f"{round(float(bin_edges[i]), 1)}-{round(float(bin_edges[i + 1]), 1)}",
                    "count": int(counts[i]),
                }
                for i in range(len(counts))
            ]
            numeric_summary.append({
                "column": col,
                "count": int(len(clean_s)),
                "missing": int(df[col].isna().sum()),
                "mean": round(float(clean_s.mean()), 2),
                "median": round(float(clean_s.median()), 2),
                "std": round(float(clean_s.std(ddof=0)), 2),
                "min": round(float(clean_s.min()), 2),
                "max": round(float(clean_s.max()), 2),
                "histogram": histogram,
            })

    # Categorical breakdowns with churn rate per category when labelled
    categorical_summary: list[dict[str, Any]] = []
    insights: list[str] = []

    for col in df.columns:
        if col in {id_col, target_col}:
            continue
        if not pd.api.types.is_numeric_dtype(df[col]):
            nunique = int(df[col].dropna().nunique())
            if 1 <= nunique <= 15:
                vc = df[col].fillna("Missing").astype(str).value_counts().head(10)
                categories = []
                for cat_val, cnt in vc.items():
                    cat_churn_rate = None
                    if churn_binary is not None:
                        mask = df[col].fillna("Missing").astype(str) == str(cat_val)
                        aligned = churn_binary.reindex(df.index)[mask].dropna()
                        if len(aligned) > 0:
                            cat_churn_rate = round(float(aligned.mean()) * 100, 2)
                            if cat_churn_rate >= 35.0 and int(cnt) >= 20:
                                insights.append(
                                    f"{col} = '{cat_val}' exhibits elevated churn rate ({cat_churn_rate}% across {int(cnt)} customers)."
                                )
                    categories.append({
                        "value": str(cat_val),
                        "count": int(cnt),
                        "churn_rate_pct": cat_churn_rate,
                    })
                categorical_summary.append({
                    "column": col,
                    "unique_values": nunique,
                    "categories": categories,
                })

    if overall_churn_rate is not None:
        insights.insert(0, f"Historical dataset churn rate is {round(overall_churn_rate * 100, 2)}% across {len(df)} records.")

    return {
        "total_rows": int(len(df)),
        "total_columns": int(len(df.columns)),
        "id_column": id_col,
        "target_column": target_col,
        "revenue_column": revenue_col,
        "overall_churn_rate": overall_churn_rate,
        "churn_distribution": churn_distribution,
        "numeric_summary": numeric_summary[:12],
        "categorical_summary": categorical_summary[:12],
        "business_insights": insights[:8],
    }
