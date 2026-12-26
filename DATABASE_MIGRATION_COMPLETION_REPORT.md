# SmartChurn — Database & Migration Completion Report

**Date:** 2026-12-23  
**Branch:** `feature/backend-db-stabilization`  
**Target Database:** `postgresql+psycopg2://smartchurn_user@127.0.0.1:5433/smartchurn_db` (`smartchurn_postgres`, PostgreSQL `16.16`)  
**Migration Revision:** `93cbea70d7cb` (`initial_smartchurn_schema`, replaces unapplied `21b994d7e7d6`)

---

## 1. Summary of Completed Work

1. **Inspected All 10 SQLAlchemy 2.x ORM Models (`src/db_models/`):**
   - `Company` (`companies`)
   - `User` (`users`)
   - `Dataset` (`datasets`)
   - `DatasetValidationReport` (`dataset_validation_reports`)
   - `ModelTrainingRun` (`model_training_runs`)
   - `ModelEvaluation` (`model_evaluations`)
   - `ModelPrediction` (`model_predictions`)
   - `ShapExplanation` (`shap_explanations`)
   - `RetentionTracking` (`retention_tracking`)
   - `GeneratedReport` (`generated_reports`)
2. **Regenerated Initial Migration (`migrations/versions/93cbea70d7cb_initial_smartchurn_schema.py`):**
   - Removed the unapplied legacy revision `21b994d7e7d6` (database `alembic_version` was empty).
   - Ran `alembic revision --autogenerate -m "initial_smartchurn_schema"` against `smartchurn_db` on port `5433`.
   - Verified all **9 generated UUID primary keys** now include `server_default=sa.text('gen_random_uuid()')`.
   - Verified `retention_tracking.prediction_id` remains a pure FK primary key (`ForeignKeyConstraint(['prediction_id'], ['model_predictions.id'], ondelete='CASCADE')`) with **no** UUID server default.
   - Left legacy `database/schema.sql` untouched and unexecuted; left unused `activity_logs` out of the schema.
3. **Verified Upgrade / Downgrade / Re-Upgrade Cycle:**
   - `alembic upgrade head`: succeeded (`-> 93cbea70d7cb`).
   - `alembic downgrade base`: succeeded (`93cbea70d7cb -> base`, cleanly dropping all tables/indexes).
   - `alembic upgrade head`: succeeded (`-> 93cbea70d7cb`).
   - `alembic check`: reported `No new upgrade operations detected.`
4. **Verified PostgreSQL Schema Parity & Session Lifecycle:**
   - Inspected all 10 live tables via `sqlalchemy.inspect(engine)` against `Base.metadata`.
   - Verified `SessionLocal` and `get_db()` generator session creation, PostgreSQL `gen_random_uuid()` generation inside flush, rollback behavior, and clean session closure.

---

## 2. Verified Table Inventory (`smartchurn_db` @ `127.0.0.1:5433`)

| Table | Columns | Primary Key & Server Default | FKs | Indexes | Unique Constraints | Check Constraints |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| `companies` | 6 | `id` (`gen_random_uuid()`) | 0 | 1 | 1 (`slug`) | 2 (`name`, `slug` non-empty) |
| `users` | 9 | `id` (`gen_random_uuid()`) | 1 (`companies.id`) | 3 | 1 (`email`) | 2 (`valid_role`, `company_scope`) |
| `datasets` | 16 | `id` (`gen_random_uuid()`) | 2 (`companies.id`, `users.id`) | 2 | 0 | 0 |
| `dataset_validation_reports` | 13 | `id` (`gen_random_uuid()`) | 1 (`datasets.id`) | 1 | 0 | 0 |
| `model_training_runs` | 20 | `id` (`gen_random_uuid()`) | 2 (`datasets.id`, `users.id`) | 3 | 0 | 6 (status + metric bounds) |
| `model_evaluations` | 13 | `id` (`gen_random_uuid()`) | 1 (`model_training_runs.id`) | 2 | 1 (`training_run_id`, `model_name`, `evaluation_type`) | 6 (`evaluation_type` + metric bounds) |
| `model_predictions` | 8 | `id` (`gen_random_uuid()`) | 1 (`model_training_runs.id`) | 3 | 1 (`training_run_id`, `customer_id`) | 1 (`churn_probability` in `[0,1]`) |
| `shap_explanations` | 6 | `id` (`gen_random_uuid()`) | 1 (`model_predictions.id`) | 1 (`unique=True`) | 0 | 0 |
| `retention_tracking` | 6 | `prediction_id` (`default=None`, FK PK) | 1 (`model_predictions.id`) | 0 | 0 | 4 (`retention_status`, non-neg charges/saved) |
| `generated_reports` | 7 | `id` (`gen_random_uuid()`) | 1 (`datasets.id`) | 2 | 1 (`dataset_id`, `file_path`) | 1 (`report_type`) |

---

## 3. Configuration & Isolation Verification

- **Database Target Confirmed:** `127.0.0.1:5433 / smartchurn_db` (`smartchurn_user`).
- **CodeSpacce Isolation Confirmed:** Port `5432` (`coding_platform_postgres`) and all CodeSpacce resources remained completely untouched.
- **Session Lifecycle Verified:** `get_db()` yields a `SessionLocal` instance and closes it unconditionally in `finally: db.close()`.
