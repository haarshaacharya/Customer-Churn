from __future__ import annotations

import argparse
import json
from typing import Any

from src.models.predict_all import explain_model as _run_full_explain_model


def explain_model(dataset_id: str, training_run_id: str) -> dict[str, Any]:
    """Delegate to the unified full-dataset SHAP and retention-seeding pipeline."""
    return _run_full_explain_model(dataset_id, training_run_id)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate dataset-specific SHAP explanations."
    )
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--training-run-id", required=True)
    args = parser.parse_args()
    summary = explain_model(args.dataset_id, args.training_run_id)
    print(json.dumps(summary, indent=4))
