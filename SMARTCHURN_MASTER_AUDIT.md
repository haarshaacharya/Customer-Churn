# SmartChurn — Master Project Audit

**Repository:** `C:\Users\HP\OneDrive\Desktop\Customer-Churn`  
**Branch:** `feature/backend-db-stabilization`  
**Latest Commit:** `991a1b05ce6744de77924412da06e37bc2108268` (`2026-12-19`, `task 5 done`)  
**Audited At:** 2026-12-23  
**Port & Infrastructure Allocation:**
- Backend: `127.0.0.1:8002`
- Frontend: `localhost:5174`
- PostgreSQL: `127.0.0.1:5433` (`smartchurn_db` inside container `smartchurn_postgres`)

---

## 1. Repository & Working Tree Inspection

### Tracked Source & Artifacts (`main` HEAD)
- Root config: `.gitignore`, `README.md` (placeholder `# Customer-Churn`), `requirements.txt` (117 packages from an early Jupyter/ML freeze; missing FastAPI, Uvicorn, Pydantic, python-dotenv, python-multipart, PyJWT, Passlib/Argon2/Bcrypt, Pytest, ReportLab).
- Legacy DDL: `database/schema.sql` (uses `SERIAL` PKs and incompatible column names — must **not** be executed against the new ORM DB).
- Core DB & setup: `src/database.py`, `src/test_setup.py`.
- API layer: `src/api/__init__.py`, `src/api/main.py`, `src/api/upload.py`, `src/api/retention.py`.
- Preprocessing: `src/preprocessing/validate.py`, `src/preprocessing/clean.py`.
- ML & Explainability: `src/models/train.py`, `src/models/evaluate.py`, `src/models/predict.py`, `src/models/predict_all.py`, `src/models/report_registry.py`, `src/models/update_shap_names.py`, `src/explainability/shap_analysis.py`.
- Committed sample data & artifacts: `data/uploads/` (Telco & `custom_mapping_test` CSVs), `data/processed/` (validation/cleaning JSONs, legacy outputs, and `69aa146a-1bc6-45fa-b2e6-3e7ab9aac10b/` predictions/SHAP/evaluation artifacts), `models/` (`best_churn_model.pkl` + dataset-scoped Logistic Regression pickle).

### Uncommitted Infrastructure on `feature/backend-db-stabilization`
- Modified: `.gitignore` (added `.venv/`, `/.venv/`), `src/database.py` (added `SessionLocal`, `get_db()`, `Base` import).
- Untracked: `.env`, `.env.example`, `alembic.ini`, `migrations/env.py`, `migrations/versions/21b994d7e7d6_initial_smartchurn_schema.py`, and `src/db_models/` containing 10 ORM models (`Company`, `User`, `Dataset`, `DatasetValidationReport`, `ModelTrainingRun`, `ModelEvaluation`, `ModelPrediction`, `ShapExplanation`, `RetentionTracking`, `GeneratedReport`).
- Virtual environment `.venv` (`Python 3.14.7`) has `alembic==1.20.1`, `fastapi==0.168.4`, `uvicorn==0.58.0`, `SQLAlchemy==2.1.10`, `psycopg2-binary==2.9.13`, `pandas==3.1.2`, `numpy==2.5.5`, `scikit-learn==1.10.0`, `xgboost==3.4.1`, `shap==0.54.1`, `joblib==1.6.0`, `pydantic==2.14.4`, `python-dotenv==1.2.4`, `python-multipart==0.0.37`, `httpx2==2.18.1`.

---

## 2. Completed Features

1. **PostgreSQL Container & Environment Configuration:**
   - Docker container `smartchurn_postgres` (`postgres:16-alpine`) running on `127.0.0.1:5433` serving `smartchurn_db` (`PostgreSQL 16.16`).
   - `.env` and `.env.example` configured for port `5433`, backend port `8002`, frontend port `5174`.
2. **SQLAlchemy 2.x Database Engine & Session Management (`src/database.py`):**
   - `DATABASE_URL`, `engine` (`pool_pre_ping=True`), `SessionLocal`, and `get_db()` generator closing sessions reliably.
3. **10 SQLAlchemy ORM Models (`src/db_models/`):**
   - `Company`, `User`, `Dataset`, `DatasetValidationReport`, `ModelTrainingRun`, `ModelEvaluation`, `ModelPrediction`, `ShapExplanation`, `RetentionTracking`, `GeneratedReport` with relationships, cascade deletes, check constraints, unique constraints, indexes, and `func.gen_random_uuid()` server defaults on the 9 generated UUID PKs (`retention_tracking.prediction_id` correctly stays FK PK without UUID default).
4. **Alembic Setup (`alembic.ini`, `migrations/env.py`):**
   - Configured to load `DATABASE_URL` from `src.database` and `Base.metadata` from `src.db_models`.
5. **FastAPI Bootstrap (`src/api/main.py`):**
   - Imports cleanly in `.venv` exposing 9 OpenAPI paths across `/` (`GET`), `/datasets/*` (5 routes), and `/retention/*` (3 routes).

---

## 3. Partially Implemented Features

1. **Initial Alembic Migration (`migrations/versions/21b994d7e7d6_initial_smartchurn_schema.py`):**
   - Exists and covers all 10 tables, but lacks `server_default=sa.text('gen_random_uuid()')` on the 9 generated UUID primary keys because those server defaults were added to ORM models after initial generation. Not yet applied to `smartchurn_db` (`alembic_version` is empty).
2. **Dataset Upload & Preloaded Endpoints (`src/api/upload.py`):**
   - `POST /datasets/upload`, `GET /datasets/preloaded`, `POST /datasets/preloaded/{dataset_name}`, `GET /datasets/sample`, `GET /datasets/validation-log/{filename}` exist.
   - **Gaps / Bugs:**
     - `data/raw/` is missing, so preloaded/sample endpoints fail.
     - `auto_fix=True` skips `422` abort when `missing_required_columns` is non-empty and marks invalid datasets `'ready'`.
     - No dataset listing (`GET /datasets`), detail (`GET /datasets/{id}`), preview, delete, or company/user ownership scoping (`company_id`, `uploaded_by`).
3. **CSV Validation & Cleaning (`src/preprocessing/validate.py`, `clean.py`):**
   - Alias detection, custom mapping, missing/duplicate/type/category checks, and median/mode cleaning work for the 21-column Telco schema.
   - **Gaps / Bugs:** Hardcoded to Telco columns only; rejects Bank Churn and unlabelled CSVs; `validate.py` line 210 uses `include=["object"]` instead of `["object", "str"]` for `pandas==3.1.2`; UTF-8 only; `clean.py` imputes across full dataset before train/test split and imputes `Churn` target; lacks data quality score, before/after column stats, and detailed error breakdown.
4. **ML Pipeline (`src/models/train.py`, `evaluate.py`, `predict_all.py`):**
   - CLI scripts implement stratified 60/20/20 splitting, Logistic Regression / Random Forest / XGBoost comparison, held-out test metrics (`Accuracy`, `Precision`, `Recall`, `F1`, `ROC-AUC`, `Confusion Matrix`), `joblib` saving, batch `LinearExplainer` SHAP, and `MonthlyCharges * probability` Revenue at Risk.
   - **Gaps / Bugs:**
     - CLI-only (not wired to FastAPI or background tasks).
     - `evaluate.py` does not persist per-model rows into `model_evaluations`.
     - `predict_all.py` hardcodes `shap.LinearExplainer` (crashes if RF or XGBoost wins), skips global SHAP aggregation, omits `paperlessbilling`/`gender`/`partner`/`dependents` formatting, and **never creates `retention_tracking` records**.
     - `XGBClassifier` lacks `scale_pos_weight`.
     - Hardcoded strictly to `"Churn"` (`Yes`/`No`), `"customerID"`, `"MonthlyCharges"`.
     - `shap_analysis.py` computes global SHAP on only 10 rows and deletes `model_predictions`; `predict.py` executes at top-level import with conflicting risk thresholds (`0.30/0.60` vs `0.40/0.70`); `update_shap_names.py` has hardcoded IDs.
5. **Retention Tracking (`src/api/retention.py`):**
   - `GET /retention/{training_run_id}`, `PATCH /retention/{prediction_id}`, and `GET /retention/revenue/summary/{training_run_id}` exist, and `PATCH` correctly credits revenue saved only for retained customers.
   - **Gaps:** No row creation in prediction pipeline; status enum uses `pending/contacted/retained/lost` without revised `Pending/Contacted/Saved/Churned` mapping; lacks filtering, pagination, Revenue at Risk in summary, and company authorization.
6. **Reports (`src/models/report_registry.py`):**
   - Registers report metadata in `generated_reports`, but no report listing, CSV/PDF/JSON generation, Executive Brief, or authorized download endpoints exist.

---

## 4. Missing Features

1. **Authentication, RBAC & Multi-Tenancy:** Registration, login, logout, password reset/forgot flows, refresh/current-user endpoints, password hashing, JWT auth, RBAC across the 5 roles (`platform_super_admin`, `company_admin`, `data_analyst`, `retention_manager`, `executive`), and strict `company_id` data isolation.
2. **Backend API Modules:** Auth, Users, Companies, Dataset CRUD/Preview/Health/EDA, Model Training/Evaluation/Comparison APIs, Prediction Listing/Details/SHAP APIs, What-If Simulator API, Retention Playbooks API, Reports & Executive Brief APIs, Dashboard Analytics API, Health Check (`/health`), CORS, structured logging, exception handling.
3. **Frontend Application:** Entire React + TypeScript + Vite + Tailwind CSS + Recharts + Lucide Icons application on port `5174` (all 9 required feature areas: Auth, Dashboard, Dataset Management, Model Training, Predictions, Explainability, Retention Management, Reports, Settings/Admin + What-If Simulator & Playbooks).
4. **Automated Test Suite:** Zero unit, integration, API, security, ML, or frontend tests (`tests/` absent, `pytest` not installed).
5. **Deployment & Packaging:** Clean `requirements.txt`, `Dockerfile` (backend & frontend), `docker-compose.yml`, comprehensive `README.md`, and guides.

---

## 5. Status by Subsystem

| Subsystem | Current Status | Details |
| :--- | :--- | :--- |
| **Backend** | Early Prototype | 9 routes in `main.py` (`upload.py`, `retention.py`); lacks auth, ORM usage, schemas, CORS, logging, and ML/SHAP/What-If/Report/Analytics routers. |
| **Database** | Ready for Migration Regen | `smartchurn_postgres` healthy on `5433`; 10 ORM models & `SessionLocal`/`get_db()` exist; `alembic_version` empty; initial migration needs regeneration for `gen_random_uuid()` defaults and application to DB. |
| **ML & SHAP** | Offline Prototypes | `train.py`, `evaluate.py`, `predict_all.py` have core scikit-learn/XGBoost/SHAP logic for Telco CSVs; disconnected from FastAPI, unpopulated `model_evaluations`/`retention_tracking`, `LinearExplainer`-only bug. |
| **Data Processing** | Telco-Only Prototype | `validate.py` & `clean.py` handle Telco mapping/cleaning; need generalized schema support, quality score, leakage prevention, and `auto_fix` guard. |
| **Frontend** | Not Started (0%) | No `frontend/` directory or Node project exists yet. |
| **Integration** | Disconnected | ORM models not used by existing routers/scripts (`upload.py`/`retention.py`/`train.py` still use raw SQL); ML not wired to API; no frontend exists. |
| **Testing** | Missing (0%) | Only manual `src/test_setup.py` exists (broken when `DB_PORT` unset); `pytest` absent from `.venv`. |
| **Security** | Vulnerable / Incomplete | No JWT auth, no password hashing, no RBAC, no company isolation, raw error strings returned on 500, no CORS restrictions. |
| **Deployment** | Not Ready | `requirements.txt` incomplete/bloated; no Dockerfiles/compose for app services; `README.md` empty stub. |

---

## 6. Duplicate, Broken, Unused, and Incompatible Implementations

1. **`database/schema.sql` (Incompatible Legacy DDL):** Uses `SERIAL` integer PKs and older column names incompatible with the 10 UUID ORM models and Python code. Must **not** be executed.
2. **`src/models/predict.py` (Legacy / Broken Side Effects):** Executes predictions at module import time using `data/raw/Telco-Customer-Churn.csv` and conflicting `0.30/0.60` risk thresholds; keep untouched or archive safely without breaking imports, and build unified prediction service.
3. **`src/explainability/shap_analysis.py` (Flawed Legacy Script):** Overlaps with `predict_all.py`, computes global importance on only 10 test rows, deletes prior DB predictions, and hardcodes `LinearExplainer`.
4. **`src/models/update_shap_names.py` (One-Off Hardcoded Patch):** Targets hardcoded UUIDs (`69aa146a-...`, `b833538a-...`) and 7,043 rows; obsolete once `predict_all.py` feature naming is fixed.
5. **`src/test_setup.py` (Fragile):** Uses `int(os.getenv("DB_PORT"))` without default fallback.

---

## 7. Security Issues Identified

1. All existing endpoints (`/datasets/*`, `/retention/*`) are completely unauthenticated and lack `company_id` tenant isolation.
2. No RBAC enforcement for the 5 defined roles.
3. `src/api/upload.py` exposes internal Python exception strings (`detail=f"Dataset processing failed: {str(error)}"`) on HTTP 500.
4. No CORS origin restriction configured on `FastAPI`.
5. No upload MIME/content validation beyond `.csv` suffix and 50 MB size limit.

---

## 8. Recommended Implementation Order (Phases 2–11)

1. **Phase 2:** Regenerate initial Alembic migration with `gen_random_uuid()` server defaults, inspect every constraint/FK/index, verify upgrade & downgrade on `smartchurn_db` (port 5433), verify DB metadata parity, test sessions, and write `DATABASE_MIGRATION_COMPLETION_REPORT.md`.
2. **Phase 3 & 8 (Core Security + Backend Foundation):** Clean `requirements.txt` (installing `pytest`, `pyjwt`, `passlib`/`bcrypt`, `reportlab`, `email-validator`), build Auth/JWT/RBAC + Company isolation, User/Company APIs, CORS, structured logging, error handling, and `/health`.
3. **Phase 4 (Validation & Cleaning):** Generalize `validate.py` & `clean.py` to support multiple customer churn schemas (Telco, Bank, generic custom/unlabelled), fix `auto_fix` bypass, add quality score, before/after stats, leakage prevention, and update `/datasets/*` APIs with CRUD/preview/tenant scoping + bundle sample datasets cleanly.
4. **Phase 5 (ML, Evaluation, Predictions, SHAP):** Refactor/wrap `train.py`, `evaluate.py`, `predict_all.py` into reusable, company-safe service modules + FastAPI routes (with background execution), fix `TreeExplainer` vs `LinearExplainer`, full global SHAP, `model_evaluations` persistence, `retention_tracking` auto-creation, What-If simulator, and Retention Playbooks.
5. **Phase 6 (Retention & Reports & Analytics):** Upgrade `/retention/*` APIs with pagination, filtering, `Pending/Contacted/Saved/Churned` backward-compatible status mapping, Revenue at Risk + Saved Revenue summary, Dashboard Analytics API, and CSV/PDF/JSON + Executive Brief report APIs.
6. **Phase 7 (Frontend):** Scaffold React + TypeScript + Vite + Tailwind CSS + Recharts + Lucide Icons on port `5174`, wired to `http://localhost:8002` with all required SaaS pages.
7. **Phase 9 (Testing & QA):** Comprehensive `pytest` backend/ML/security/integration suite + Vitest/React Testing Library frontend tests + full 14-step E2E flow verification.
8. **Phase 10 & 11 (Deployment & Docs):** `Dockerfile`s, `docker-compose.yml` (ports `5174`, `8002`, `5433`, zero interference with CodeSpacce), `README.md` guides, and `SMARTCHURN_FINAL_IMPLEMENTATION_REPORT.md`.
