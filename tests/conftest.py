from __future__ import annotations

import shutil
import uuid
from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.database import SessionLocal
from backend.app.db_models.company import Company
from backend.app.db_models.dataset import Dataset

BASE_DIR = Path(__file__).resolve().parents[1]


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    with TestClient(app) as tc:
        yield tc


@pytest.fixture()
def cleanup_registry() -> Generator[dict[str, list], None, None]:
    registry: dict[str, list] = {"company_ids": [], "paths": []}
    yield registry

    with SessionLocal() as db:
        for cid in registry["company_ids"]:
            try:
                comp_uuid = uuid.UUID(str(cid))
            except ValueError:
                continue
            datasets = db.query(Dataset).filter(Dataset.company_id == comp_uuid).all()
            for ds in datasets:
                for dir_path in (
                    BASE_DIR / "data" / "processed" / str(ds.id),
                    BASE_DIR / "data" / "reports" / str(ds.id),
                    BASE_DIR / "models" / "datasets" / str(ds.id),
                ):
                    if dir_path.exists():
                        shutil.rmtree(dir_path, ignore_errors=True)
                for rel in (ds.storage_path, ds.cleaned_storage_path, ds.cleaning_report_path):
                    if rel and "Telco-Customer-Churn.csv" not in rel:
                        p = BASE_DIR / rel
                        if p.exists():
                            p.unlink(missing_ok=True)
                        # Remove stem validation & mapped artifacts if present
                        stem_base = p.stem.removesuffix("_cleaned")
                        for extra in (
                            BASE_DIR / "data" / "processed" / f"{p.stem}_validation.json",
                            BASE_DIR / "data" / "processed" / f"{stem_base}_validation.json",
                            BASE_DIR / "data" / "processed" / f"{p.stem}_mapped.csv",
                        ):
                            if extra.exists():
                                extra.unlink(missing_ok=True)
            comp = db.query(Company).filter(Company.id == comp_uuid).first()
            if comp:
                db.delete(comp)
        db.commit()

    for p in registry["paths"]:
        path_obj = Path(p)
        if path_obj.is_dir():
            shutil.rmtree(path_obj, ignore_errors=True)
        elif path_obj.exists():
            path_obj.unlink(missing_ok=True)
