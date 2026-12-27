# SmartChurn Backend & ML Separation Report

**Date:** 2026-12-24  
**Repository:** `C:\Users\HP\OneDrive\Desktop\Customer-Churn`  
**Branch:** `feature/backend-db-stabilization`  

---

## 1. Original Project Structure

Before reorganization, backend API/DB/Alembic files and ML/preprocessing files were mixed under root `src/` and root configuration files:

```text
Customer-Churn/
├── .env
├── .env.example
├── .dockerignore
├── .gitignore
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── pytest.ini
├── README.md
├── requirements.txt                (mixed backend, ML, and test dependencies)
├── migrations/
│   └── versions/93cbea70d7cb_initial_smartchurn_schema.py
├── src/
│   ├── api/                        (main.py, auth.py, users.py, companies.py, upload.py, retention.py, analytics.py, models_api.py, reports.py)
│   ├── core/                       (config.py, deps.py, logging_config.py, security.py)
│   ├── db_models/                  (base.py + 10 ORM models)
│   ├── schemas/                    (auth.py)
│   ├── reports/                    (pdf_generator.py)
│   ├── database.py
│   ├── test_setup.py
│   ├── explainability/             (shap_analysis.py)
│   ├── models/                     (train.py, evaluate.py, predict.py, predict_all.py, ml_utils.py, whatif.py, playbooks.py, report_registry.py, update_shap_names.py)
│   └── preprocessing/              (validate.py, clean.py, eda.py)
├── frontend/
├── data/
├── models/
└── tests/                          (conftest.py, test_auth_security_rbac.py, test_e2e_pipeline.py, test_telco_performance.py, test_validation_cleaning.py)
```

---

## 2. New Project Structure

```text
Customer-Churn/
├── backend/
│   ├── __init__.py
│   ├── .env                        (moved cleanly; contents never read or printed)
│   ├── .env.example
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── requirements.txt            (backend runtime dependencies only)
│   ├── test_setup.py
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                 (canonical entrypoint: backend.app.main:app)
│   │   ├── database.py             (canonical SQLAlchemy engine, URL, SessionLocal, Base binding)
│   │   ├── api/                    (analytics.py, auth.py, companies.py, models_api.py, reports.py, retention.py, upload.py, users.py)
│   │   ├── core/                   (config.py, deps.py, logging_config.py, security.py)
│   │   ├── db_models/              (base.py, company.py, user.py, dataset.py, dataset_validation_report.py, model_training_run.py, model_evaluation.py, model_prediction.py, shap_explanation.py, retention_tracking.py, generated_report.py)
│   │   ├── reports/                (pdf_generator.py, report_registry.py)
│   │   └── schemas/                (auth.py)
│   ├── migrations/
│   │   ├── env.py
│   │   ├── env.py.backup
│   │   ├── README
│   │   ├── script.py.mako
│   │   └── versions/93cbea70d7cb_initial_smartchurn_schema.py
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       └── test_auth_security_rbac.py
├── src/
│   ├── database.py                 (thin re-export adapter -> backend.app.database)
│   ├── db_models/                  (thin 1-line module re-exports -> backend.app.db_models.*)
│   ├── explainability/
│   │   └── shap_analysis.py
│   ├── models/
│   │   ├── evaluate.py
│   │   ├── ml_utils.py
│   │   ├── playbooks.py
│   │   ├── predict.py
│   │   ├── predict_all.py
│   │   ├── report_registry.py      (thin re-export adapter -> backend.app.reports.report_registry)
│   │   ├── train.py
│   │   ├── update_shap_names.py
│   │   └── whatif.py
│   └── preprocessing/
│       ├── clean.py
│       ├── eda.py
│       └── validate.py
├── frontend/
├── data/
├── models/
├── tests/
│   ├── conftest.py
│   ├── test_e2e_pipeline.py
│   ├── test_telco_performance.py
│   └── test_validation_cleaning.py
├── requirements-ml.txt
├── requirements-dev.txt
├── docker-compose.yml
├── pytest.ini
├── .dockerignore
├── .gitignore
└── README.md
```

---

## 3. Backend Files Moved

All backend application, configuration, database, migration, Docker, and backend-unit-test files were relocated under `backend/`:

- `src/api/main.py` -> `backend/app/main.py` (promoted to top-level `backend.app.main:app` per target structure & entrypoint requirement; no duplicate left in `backend/app/api/` or `src/api/`)
- `src/api/{__init__,analytics,auth,companies,models_api,reports,retention,upload,users}.py` -> `backend/app/api/`
- `src/core/{__init__,config,deps,logging_config,security}.py` -> `backend/app/core/`
- `src/db_models/{__init__,base,company,dataset,dataset_validation_report,generated_report,model_evaluation,model_prediction,model_training_run,retention_tracking,shap_explanation,user}.py` -> `backend/app/db_models/`
- `src/schemas/{__init__,auth}.py` -> `backend/app/schemas/`
- `src/reports/{__init__,pdf_generator}.py` -> `backend/app/reports/`
- `src/models/report_registry.py` -> `backend/app/reports/report_registry.py`
- `src/database.py` -> `backend/app/database.py`
- `src/test_setup.py` -> `backend/test_setup.py`
- `alembic.ini` -> `backend/alembic.ini`
- `migrations/*` -> `backend/migrations/*` (including `93cbea70d7cb_initial_smartchurn_schema.py`)
- `Dockerfile` -> `backend/Dockerfile`
- `.env` -> `backend/.env`
- `.env.example` -> `backend/.env.example`
- `tests/test_auth_security_rbac.py` -> `backend/tests/test_auth_security_rbac.py` (accompanied by `backend/tests/conftest.py`)

Monolithic root `requirements.txt` was replaced by separated `backend/requirements.txt`, `requirements-ml.txt`, and `requirements-dev.txt`.

---

## 4. ML Files Preserved

All ML modeling, feature engineering, evaluation, prediction, SHAP explainability, What-If, playbooks, and CSV preprocessing files stayed outside `backend/` under `src/`, with **zero changes to algorithms, data splits, or model behavior**:

- `src/models/train.py`
- `src/models/evaluate.py`
- `src/models/predict.py`
- `src/models/predict_all.py`
- `src/models/ml_utils.py`
- `src/models/whatif.py`
- `src/models/playbooks.py`
- `src/models/update_shap_names.py`
- `src/explainability/shap_analysis.py`
- `src/preprocessing/validate.py`
- `src/preprocessing/clean.py`
- `src/preprocessing/eda.py`

---

## 5. Import Changes & Compatibility Adapters

### Backend Import Updates
- Updated all moved backend modules (`backend/app/main.py`, `backend/app/api/*`, `backend/app/core/*`, `backend/app/database.py`, `backend/app/db_models/*`, `backend/app/reports/report_registry.py`) and `backend/migrations/env.py` from `src.{api,core,database,db_models,schemas,reports}` / `src.models.report_registry` to `backend.app.*`.
- Preserved Backend -> ML imports in `backend/app/api/upload.py`, `backend/app/api/models_api.py`, `backend/app/api/analytics.py`, and `backend/app/api/reports.py` (`src.preprocessing.*` and `src.models.*`).
- Updated path-depth resolution where backend files moved down one package level (`parents[2]` -> `parents[3]` for repo root in `backend/app/core/config.py`, `backend/app/api/upload.py`, `backend/app/api/reports.py`, `backend/app/reports/report_registry.py`, and `parents[2]` in `backend/tests/conftest.py`) so `data/` and `models/` remain anchored at repository root `Customer-Churn/`.
- Updated `tests/conftest.py`, `backend/tests/conftest.py`, and `backend/tests/test_auth_security_rbac.py` to import `backend.app.main:app`, `backend.app.database`, `backend.app.core.security`, and `backend.app.db_models.*`.
- Updated `pytest.ini` `testpaths = backend/tests tests`.
- AST/text scan across all 71 Python files in `backend/`, `src/`, and `tests/` confirmed **0 remaining references** to `src.api`, `src.core`, `src.schemas`, `src.reports`, or `src.test_setup`.

### Thin Backward-Compatible Adapters in `src/`
To avoid altering ML algorithm files (`src/models/train.py`, `evaluate.py`, `predict_all.py`, `update_shap_names.py`) and without creating duplicate SQLAlchemy engines or ORM metadata:
- `src/database.py` re-exports `DATABASE_URL`, `Base`, `SessionLocal`, `engine`, `get_db`, `get_db_connection`, `check_database_tables`, and `test_database_connection` from `backend.app.database`.
- `src/db_models/__init__.py` and thin 1-line module files (`src/db_models/*.py`) re-export the exact ORM classes from `backend.app.db_models.*`.
- `src/models/report_registry.py` re-exports `BASE_DIR` and `register_generated_report` from `backend.app.reports.report_registry`.

Verified runtime object identity in Python:
- `src.database.engine is backend.app.database.engine` -> `True`
- `src.database.Base is backend.app.database.Base` -> `True`
- `src.db_models.dataset.Dataset is backend.app.db_models.dataset.Dataset` -> `True`
- `src.models.report_registry.register_generated_report is backend.app.reports.report_registry.register_generated_report` -> `True`
- `SessionLocal` shared across `src.models.train`, `src.models.evaluate`, `src.models.predict_all`, and `backend.app.database` -> `True`

---

## 6. Environment Configuration & Container Changes

- Relocated `.env` -> `backend/.env` and `.env.example` -> `backend/.env.example` without modifying or printing any secret values.
- Updated `backend/app/core/config.py`, `backend/app/database.py`, and `backend/test_setup.py` to resolve and load `backend/.env` explicitly from file location (with repo-root `.env` fallback), independent of current working directory.
- Updated `backend/alembic.ini` (`prepend_sys_path = %(here)s/..`) so Alembic resolves `backend.app.*` from both repository root and `backend/`.
- Updated `.gitignore` and `.dockerignore` to include `backend/.env`.
- Updated `backend/Dockerfile` (`COPY backend/requirements.txt`, `COPY requirements-ml.txt`, `COPY backend/...`, `COPY src ...`, `CMD ["sh", "-c", "alembic -c backend/alembic.ini upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port 8002"]`) and `docker-compose.yml` (`dockerfile: backend/Dockerfile`, `env_file: - backend/.env`).
- Verified `docker compose --env-file backend/.env config -q` succeeds cleanly (`docker-compose.yml config valid`).

---

## 7. Dependency Separation

All 21 packages from the original root `requirements.txt` were audited and cleanly separated without altering versions installed in `.venv` (Python 3.14.7):

- **`backend/requirements.txt` (12 runtime packages):**
  `fastapi==0.168.4`, `uvicorn==0.58.0`, `pydantic==2.14.4`, `email-validator==2.4.0`, `python-dotenv==1.2.4`, `python-multipart==0.0.37`, `PyJWT==2.15.1`, `bcrypt==5.1.0`, `SQLAlchemy==2.1.10`, `alembic==1.20.1`, `psycopg2-binary==2.9.13`, `reportlab==5.2.0`
- **`requirements-ml.txt` (7 ML & data-processing packages):**
  `pandas==3.1.2`, `numpy==2.5.5`, `scikit-learn==1.10.0`, `scipy==1.18.1`, `xgboost==3.4.1`, `shap==0.54.1`, `joblib==1.6.0`
- **`requirements-dev.txt` (2 testing packages):**
  `pytest==9.2.0`, `httpx2==2.18.1`

---

## 8. Database Safety Verification

Verified directly against `smartchurn_postgres` (`127.0.0.1:5433`, database `smartchurn_db`, PostgreSQL 16.16):

- `alembic -c backend/alembic.ini current` -> `93cbea70d7cb (head)`
- `alembic -c backend/alembic.ini check` -> `No new upgrade operations detected.`
- `cd backend && ..\.venv\Scripts\alembic.exe current` -> `93cbea70d7cb (head)`
- `.\.venv\Scripts\python.exe backend/test_setup.py` -> `PostgreSQL Connection Successful! PostgreSQL 16.16`
- Table row counts before and after reorganization and full test execution remain unchanged:
  - `companies`: `1`
  - `users`: `1`
  - `datasets`: `2`
  - `dataset_validation_reports`: `2`
  - `model_training_runs`: `1`
  - `model_evaluations`: `6`
  - `model_predictions`: `7043`
  - `shap_explanations`: `7043`
  - `retention_tracking`: `7043`
  - `generated_reports`: `4`
- `docker ps` confirms `smartchurn_postgres` (`5433->5432`) and CodeSpacce `coding_platform_postgres` (`5432->5432`) remain running and untouched.

---

## 9. Verification & Tests Executed

| Check | Command | Result |
| :--- | :--- | :--- |
| Python syntax & stale-ref check | `py_compile` + AST/text scan across 71 `.py` files | Passed (`71` files compiled, `0` stale refs, `48` OpenAPI paths) |
| Live FastAPI (`backend.app.main:app`) | `uvicorn backend.app.main:app --host 127.0.0.1 --port 8002` + HTTP probe | `/` `200`, `/health` `200` (`{"status":"healthy","database":"connected"}`), `/docs` `200`, `/openapi.json` `200` (`43469` bytes) |
| Active ML & preprocessing imports | Import all active `src.preprocessing.*`, `src.models.*`, `src.explainability.*`, adapters | Passed (`13` modules OK, shared `SessionLocal` verified) |
| Standalone backend auth & RBAC tests | `.\.venv\Scripts\python.exe -m pytest backend/tests/` | Passed (`2/2`) |
| Standalone ML preprocessing tests | `.\.venv\Scripts\python.exe -m pytest tests/test_validation_cleaning.py` | Passed (`5/5`) |
| Full pytest suite | `.\.venv\Scripts\python.exe -m pytest` | Passed (`9/9` in `16.83s`, post-test DB row counts preserved) |
| Frontend build & Vitest | `cd frontend && npm run build && npm test` | `tsc -b && vite build` passed; Vitest `5/5` passed |
| Docker Compose validation | `docker compose --env-file backend/.env config -q` | Passed (`docker-compose.yml config valid`) |

---

## 10. Remaining Notes & Observations

1. **Legacy CLI script `src/models/predict.py`:** Preserved untouched outside `backend/` (`py_compile` passes). As a legacy top-level script predating the DB pipeline, importing `src.models.predict` directly executes `pd.read_csv(BASE_DIR / "data" / "raw" / "Telco-Customer-Churn.csv")` at module scope and raises `FileNotFoundError` unless that file exists; active prediction flows use `src.models.predict_all`.
2. **`JWT_SECRET_KEY` in local `backend/.env`:** Runtime check confirmed `settings.jwt_secret_from_env` is `False` (the backend automatically falls back to `_DEV_FALLBACK_JWT_SECRET` in development). Setting a persistent `JWT_SECRET_KEY` in `backend/.env` is recommended before multi-worker or containerized backend runs so tokens survive worker restarts.
3. **Uncommitted Working Tree:** Per instructions, no Git commits or pushes were made; modified/moved files remain in the working tree on branch `feature/backend-db-stabilization`.
