# SmartChurn — Final Implementation Report

**Date:** 2026-12-23  
**Repository:** `C:\Users\HP\OneDrive\Desktop\Customer-Churn`  
**Branch:** `feature/backend-db-stabilization`  
**Ports:** Frontend `5174` | Backend `8002` | PostgreSQL `5433` (`smartchurn_db` in `smartchurn_postgres`)

---

## 1. Implemented Features

### A. Database & Alembic Migrations (`src/db_models/`, `src/database.py`, `migrations/`)
- Verified all 10 SQLAlchemy 2.x ORM models (`Company`, `User`, `Dataset`, `DatasetValidationReport`, `ModelTrainingRun`, `ModelEvaluation`, `ModelPrediction`, `ShapExplanation`, `RetentionTracking`, `GeneratedReport`).
- Regenerated initial Alembic migration `93cbea70d7cb_initial_smartchurn_schema.py` with `server_default=sa.text('gen_random_uuid()')` on all 9 generated UUID PKs (`retention_tracking.prediction_id` correctly left as pure FK PK).
- Verified `alembic upgrade head` -> `downgrade base` -> `upgrade head` and `alembic check` (`No new upgrade operations detected.`).
- Fixed `src/test_setup.py` `DB_PORT` default fallback (`5433`).

### B. Authentication, RBAC & Multi-Tenancy (`src/core/`, `src/api/auth.py`, `users.py`, `companies.py`)
- Implemented `bcrypt` password hashing, `PyJWT` access/refresh/password-reset tokens with `jti` revocation on `/auth/logout` and `/auth/refresh`.
- Implemented `/auth/register` (creates isolated `Company` + `company_admin` user), `/auth/login`, `/auth/me`, `/auth/change-password`, `/auth/forgot-password`, `/auth/reset-password`.
- Implemented RBAC (`platform_super_admin`, `company_admin`, `data_analyst`, `retention_manager`, `executive`) and strict `company_id` enforcement (`enforce_company_access`, `resolve_target_company_id`) preventing cross-tenant access or frontend-spoofed `company_id`.

### C. Data Validation, Cleaning & EDA (`src/preprocessing/`, `src/api/upload.py`)
- Generalized `validate_csv` and `clean_dataset` for **Telco Churn**, **Bank Churn**, **Custom Labelled CSVs**, and **Unlabelled Scoring CSVs** with multi-encoding fallback (`utf-8`, `utf-8-sig`, `cp1252`, `latin1`).
- Fixed `auto_fix=True` validation bypass so missing required columns, empty CSVs, invalid target labels, or invalid customer IDs always return HTTP `422`.
- Fixed pandas 3.x `object` vs `str` dtype bug, prevented pre-split train/test leakage and target imputation in `clean_dataset`, computed `data_quality_score` + before/after stats, and added `compute_eda_summary` (`src/preprocessing/eda.py`).
- Added `/datasets/inspect-columns`, `/datasets`, `/datasets/{id}`, `/datasets/{id}/preview`, `/datasets/{id}/health`, `/datasets/{id}/eda`, `/datasets/{id}/clean`, and `DELETE /datasets/{id}` while preserving all 5 original `/datasets/*` routes.

### D. Machine Learning, Evaluation, Predictions, SHAP, What-If & Playbooks (`src/models/`, `src/api/models_api.py`)
- Trained & compared **Logistic Regression** (`class_weight="balanced"`), **Random Forest** (`class_weight="balanced"`), and **XGBoost** (`scale_pos_weight` computed from `y_train`) on stratified 60/20/20 splits with persisted `split_indices.json` and `feature_schema`.
- Persisted per-model validation & held-out test metrics (`Accuracy`, `Precision`, `Recall`, `F1`, `ROC-AUC`, `Confusion Matrix`) into `model_evaluations` and `model_training_runs`, plus AI Report Card (`/models/runs/{id}/report-card`) with `A`–`D` grading.
- Fixed SHAP explainer dispatching (`LinearExplainer` for Logistic Regression, `TreeExplainer` for Random Forest & XGBoost), full-dataset global SHAP importance, clean human-readable feature names (`Paperless Billing: No`, etc.), and support for scoring unlabelled CSVs.
- Implemented bulk 500-row PostgreSQL upserts for `model_predictions`, `shap_explanations`, and **automatic idempotent `retention_tracking` creation** (preserving existing retention progress on repeat runs).
- Implemented real-pipeline What-If Simulator (`POST /predictions/whatif/{training_run_id}`), driver-anchored Retention Playbooks (`src/models/playbooks.py`), and SQL-level paginated/sorted risk listing (`/predictions/{training_run_id}`).

### E. Retention, Revenue Tracking, Analytics & Reports (`src/api/retention.py`, `reports.py`, `analytics.py`, `src/reports/pdf_generator.py`)
- Preserved `/retention/*` routes with company authorization, pagination, filtering, backward-compatible status mapping (`Pending/Contacted/Saved/Churned` <-> `pending/contacted/retained/lost`), and verified Saved Revenue only accrues when status is `Saved` (`retained`).
- Added `/retention/analytics/{training_run_id}` and `/analytics/dashboard` providing live company KPIs.
- Built ReportLab PDF Executive Brief generator (`Monday Morning Executive Brief`: Total Revenue at Risk, Top 5 Accounts to Call, Top 3 SHAP Churn Reasons), ranked CSV/JSON exports, `/reports/generate/{id}`, `/reports/executive-brief/{id}`, and authorized `/reports/download/{id}`.

### F. Frontend (`frontend/`)
- Created React + TypeScript + Vite + Tailwind CSS + Recharts + Lucide Icons application configured on port `5174` talking to `VITE_API_BASE_URL` (`http://localhost:8002`).
- Implemented all required pages: Login, Register, Forgot Password, Reset Password, Dashboard, Dataset Management & Health/EDA, Model Training & AI Report Card, Customer Predictions & Details Drawer + What-If + Playbooks, SHAP Explainability, Retention Management, Reports & Executive Brief, and Settings & Admin.

### G. Packaging, Security & Documentation
- Restricted CORS to configured origins, added structured JSON request logging middleware, and suppressed internal stack traces on 500s.
- Cleaned `requirements.txt` to include only genuine project dependencies.
- Added `Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml` (verified via `docker compose config -q`), and updated `README.md`.

---

## 2. API Endpoint Inventory (48 Endpoints)

- **Auth (`/auth`):** `POST /register`, `POST /login`, `POST /refresh`, `POST /logout`, `GET /me`, `PATCH /me`, `POST /change-password`, `POST /forgot-password`, `POST /reset-password`
- **Users & Companies:** `GET/POST /users`, `PATCH /users/{user_id}`, `GET/PATCH /companies/me`, `GET/POST /companies`, `PATCH /companies/{company_id}`
- **Datasets (`/datasets`):** `GET /preloaded`, `POST /preloaded/{dataset_name}`, `GET /sample`, `GET /validation-log/{filename}`, `POST /inspect-columns`, `POST /upload`, `GET /`, `GET /{dataset_id}`, `DELETE /{dataset_id}`, `GET /{dataset_id}/preview`, `GET /{dataset_id}/health`, `GET /{dataset_id}/eda`, `POST /{dataset_id}/clean`
- **ML, Predictions & Explainability:** `POST /models/train/{dataset_id}`, `GET /models/runs`, `GET /models/runs/{training_run_id}`, `POST /models/runs/{training_run_id}/evaluate`, `GET /models/runs/{training_run_id}/comparison`, `GET /models/runs/{training_run_id}/report-card`, `POST /models/runs/{training_run_id}/predict`, `GET /predictions/{training_run_id}`, `GET /predictions/detail/{prediction_id}`, `POST /predictions/whatif/{training_run_id}`, `GET /explainability/{training_run_id}/global`, `GET /explainability/customer/{prediction_id}`
- **Retention, Reports & Analytics:** `GET /retention/{training_run_id}`, `PATCH /retention/{prediction_id}`, `GET /retention/revenue/summary/{training_run_id}`, `GET /retention/analytics/{training_run_id}`, `GET /reports`, `GET /reports/executive-brief/{training_run_id}`, `POST /reports/generate/{training_run_id}`, `GET /reports/download/{report_id}`, `GET /analytics/dashboard`, `GET /`, `GET /health`

---

## 3. Test & Verification Results

| Suite / Check | Result | Scope Verified |
| :--- | :--- | :--- |
| **Alembic Migration Cycle (`upgrade -> downgrade -> upgrade -> check`)** | **PASSED** | `93cbea70d7cb` applies & reverts cleanly on `smartchurn_db` (`5433`); `alembic check` clean |
| **Backend Pytest Suite (`pytest tests/`)** | **9 / 9 PASSED** (`23.16s`) | Validation/cleaning (Telco, Bank, custom, unlabelled, empty), Auth/JWT revocation/reset, RBAC & cross-company isolation, full synthetic E2E pipeline, and full **7,043-row Telco** preloaded train->eval->SHAP->retention seeding |
| **Frontend Build (`tsc -b && vite build`)** | **PASSED** | Zero TypeScript or Vite bundling errors |
| **Frontend Vitest Suite (`npm test`)** | **5 / 5 PASSED** | Protected routes, login & Dashboard API rendering, Datasets Health rendering, Retention status PATCH, Reports Executive Brief & PDF generation |
| **Live Server Smoke Test (`8002` + `5174`)** | **PASSED** | `uvicorn` `/health` returned HTTP `200 {"status":"healthy","database":"connected"}` and `vite preview` returned HTTP `200` on `127.0.0.1:5174` |
| **Docker Compose Validation (`docker compose config -q`)** | **PASSED** | Exit code `0`; isolated ports `5433`, `8002`, `5174` |

---

## 4. Known Limitations & Notes

1. **Preloaded Bank Dataset File:** `data/raw/Bank-Customer-Churn.csv` is gitignored and not present on disk, so `/datasets/preloaded` reports `"bank": available: false` until the user places that CSV in `data/raw/` (custom Bank CSV uploads work via `/datasets/upload`).
2. **Legacy Scripts Retained for Compatibility:** `src/models/predict.py` and `src/models/update_shap_names.py` remain untouched on disk for legacy reference; active workflows use `src/models/predict_all.py` and API routers.
3. **Email Delivery for Password Reset:** `/auth/forgot-password` generates signed single-use reset tokens internally without exposing tokens in HTTP responses or requiring an external SMTP server; configuring an SMTP provider is straightforward when deploying to production.
4. **In-Memory Token Revocation Store:** Logout token revocation uses an in-process thread-safe store (`src/core/security.py`), suitable for single-instance deployment; multi-replica deployments should swap in Redis.
5. **Docker Build Not Run Against Local Daemon:** `docker compose config -q` validated the Compose specification, while Docker daemon socket access was restricted inside the sandboxed shell; `uvicorn` + `vite` + `smartchurn_postgres` were verified directly.

---

## 5. Exact Commands to Run SmartChurn

```powershell
# 1. Apply migrations (from repo root)
.\.venv\Scripts\alembic.exe upgrade head

# 2. Start Backend on port 8002
.\.venv\Scripts\uvicorn.exe src.api.main:app --host 127.0.0.1 --port 8002

# 3. Start Frontend on port 5174 (in a second terminal)
cd frontend
npm run dev

# 4. Run Tests
.\.venv\Scripts\python.exe -m pytest tests/
cd frontend; npm test
```
