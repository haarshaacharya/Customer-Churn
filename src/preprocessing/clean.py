import pandas as pd
import json
from pathlib import Path


def clean_dataset(input_path, output_path=None):
    input_path = Path(input_path)

    if not input_path.exists():
        raise FileNotFoundError(f"Dataset not found: {input_path}")

    df = pd.read_csv(input_path)
    original_rows = len(df)

    # Normalize column names
    df.columns = df.columns.astype(str).str.strip()

    # Clean text values
    for column in df.select_dtypes(include=["object", "str"]).columns:
        df[column] = df[column].map(
            lambda value: value.strip()
            if isinstance(value, str)
            else value
        )
        df[column] = df[column].replace("", pd.NA)

    # Remove duplicates
    duplicate_count = int(df.duplicated().sum())
    df = df.drop_duplicates().copy()

    numeric_columns = [
        "SeniorCitizen",
        "tenure",
        "MonthlyCharges",
        "TotalCharges"
    ]

    # Convert numeric columns and fix invalid values
    invalid_values_fixed = 0

    for column in numeric_columns:
        if column in df.columns:

            original = df[column].copy()

            df[column] = pd.to_numeric(
                df[column],
                errors="coerce"
            )

            invalid_values_fixed += int(
                (original.notna() & df[column].isna()).sum()
            )

    missing_before = int(df.isna().sum().sum())

    # Fix missing numeric values using median
    for column in numeric_columns:
        if column in df.columns:

            median_value = df[column].median()

            if pd.notna(median_value):
                df[column] = df[column].fillna(median_value)

    # Fix missing categorical values using mode
    categorical_columns = df.select_dtypes(
        include=["object", "str", "category"]
    ).columns

    for column in categorical_columns:

        if df[column].isna().any():

            mode_values = df[column].mode(dropna=True)

            if not mode_values.empty:
                df[column] = df[column].fillna(
                    mode_values.iloc[0]
                )

    missing_after = int(df.isna().sum().sum())

    # Output path
    if output_path is None:
        output_path = Path("data/processed/cleaned_data.csv")
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    df.to_csv(output_path, index=False)

    report_path = output_path.with_name(
        f"{output_path.stem}_report.json"
    )

    report = {
        "input_file": str(input_path),
        "output_file": str(output_path),
        "report_file": str(report_path),
        "original_rows": original_rows,
        "final_rows": len(df),
        "duplicates_removed": duplicate_count,
        "missing_values_before": missing_before,
        "missing_values_after": missing_after,
        "invalid_numeric_values_fixed": invalid_values_fixed,
        "total_columns": len(df.columns),
        "cleaning_status": (
            "passed" if missing_after == 0 else "warning"
        )
    }

    with report_path.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    return report


if __name__ == "__main__":

    report = clean_dataset(
        "data/raw/Telco-Customer-Churn.csv"
    )

    print(json.dumps(report, indent=4))