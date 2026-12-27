from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from src.models.ml_utils import get_risk_level

BASE_DIR = Path(__file__).resolve().parents[2]


def run_whatif_simulation(
    *,
    model_file_path: str,
    base_features: dict[str, Any],
    interventions: dict[str, Any],
    revenue_column: str | None = None,
) -> dict[str, Any]:
    """
    Re-score a customer profile using the actual trained pipeline under hypothetical
    interventions. Clearly marks assumptions and avoids deterministic guarantees.
    """
    model_path = Path(model_file_path)
    if not model_path.is_absolute():
        model_path = BASE_DIR / model_path
    if not model_path.exists():
        raise FileNotFoundError(f"Trained model file not found: {model_path}")

    if not base_features:
        raise ValueError("Base customer feature profile is required for simulation.")

    model = joblib.load(model_path)

    baseline_row = dict(base_features)
    modified_row = dict(base_features)

    applied_changes: list[dict[str, Any]] = []
    for key, new_val in interventions.items():
        if key not in baseline_row:
            raise ValueError(f"Feature '{key}' is not part of this model's input schema.")
        old_val = baseline_row.get(key)
        # Preserve numeric typing when original value is numeric
        if isinstance(old_val, (int, float)) and not isinstance(old_val, bool):
            try:
                parsed = float(new_val)
                if isinstance(old_val, int) and parsed.is_integer():
                    parsed = int(parsed)
                new_val_typed: Any = parsed
            except (TypeError, ValueError):
                raise ValueError(f"Feature '{key}' expects a numeric value.")
        else:
            new_val_typed = new_val

        modified_row[key] = new_val_typed
        if old_val != new_val_typed:
            applied_changes.append({"feature": key, "from": old_val, "to": new_val_typed})

    df_pair = pd.DataFrame([baseline_row, modified_row])
    probs = model.predict_proba(df_pair)[:, 1]
    current_prob = float(probs[0])
    new_prob = float(probs[1])
    delta_prob = new_prob - current_prob

    def _extract_revenue(row: dict[str, Any]) -> float:
        candidates = [revenue_column] if revenue_column else []
        candidates.extend(["MonthlyCharges", "monthly_charges", "monthly_revenue", "MRR", "EstimatedSalary", "Balance"])
        for col in candidates:
            if col and col in row and row[col] is not None:
                try:
                    return max(0.0, float(row[col]))
                except (TypeError, ValueError):
                    continue
        return 0.0

    current_rev = _extract_revenue(baseline_row)
    new_rev = _extract_revenue(modified_row)
    current_rar = round(current_rev * current_prob, 2)
    new_rar = round(new_rev * new_prob, 2)

    return {
        "current_probability": round(current_prob, 4),
        "simulated_probability": round(new_prob, 4),
        "probability_delta": round(delta_prob, 4),
        "current_risk_level": get_risk_level(current_prob),
        "simulated_risk_level": get_risk_level(new_prob),
        "current_monthly_revenue": round(current_rev, 2),
        "simulated_monthly_revenue": round(new_rev, 2),
        "current_revenue_at_risk": current_rar,
        "simulated_revenue_at_risk": new_rar,
        "estimated_monthly_risk_reduction": round(current_rar - new_rar, 2),
        "applied_changes": applied_changes,
        "assumptions": [
            "Only the specified intervention fields were modified; all other historical customer attributes were held constant.",
            "Predictions use the exact persisted scikit-learn/XGBoost model pipeline trained for this dataset.",
        ],
        "disclaimer": (
            "Hypothetical simulation estimate only. Real customer retention outcomes depend on execution, "
            "offer acceptance, and external factors and are not guaranteed."
        ),
    }
