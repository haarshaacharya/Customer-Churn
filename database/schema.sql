
-- SMARTCHURN DATABASE SCHEMA

-- 1. Users
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    name VARCHAR(150),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role VARCHAR(30) DEFAULT 'user',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Uploaded datasets
CREATE TABLE IF NOT EXISTS datasets (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    dataset_name VARCHAR(255) NOT NULL,
    original_file_path TEXT NOT NULL,
    processed_file_path TEXT,
    total_rows INTEGER,
    total_columns INTEGER,
    dataset_source VARCHAR(50) DEFAULT 'custom_upload',
    upload_status VARCHAR(30) DEFAULT 'uploaded',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Dataset validation reports
CREATE TABLE IF NOT EXISTS dataset_validation_reports (
    id SERIAL PRIMARY KEY,
    dataset_id INTEGER REFERENCES datasets(id) ON DELETE CASCADE,
    missing_values INTEGER DEFAULT 0,
    duplicate_rows INTEGER DEFAULT 0,
    invalid_values INTEGER DEFAULT 0,
    invalid_data_types INTEGER DEFAULT 0,
    validation_status VARCHAR(30),
    report_json JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Model training runs
CREATE TABLE IF NOT EXISTS model_training_runs (
    id SERIAL PRIMARY KEY,
    dataset_id INTEGER REFERENCES datasets(id),
    model_name VARCHAR(100),
    training_rows INTEGER,
    validation_rows INTEGER,
    test_rows INTEGER,
    model_file_path TEXT,
    training_status VARCHAR(30),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Model evaluation reports
CREATE TABLE IF NOT EXISTS model_evaluations (
    id SERIAL PRIMARY KEY,
    training_run_id INTEGER REFERENCES model_training_runs(id),
    accuracy FLOAT,
    precision_score FLOAT,
    recall FLOAT,
    f1_score FLOAT,
    roc_auc FLOAT,
    confusion_matrix JSONB,
    classification_report JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 6. Model predictions
CREATE TABLE IF NOT EXISTS model_predictions (
    id SERIAL PRIMARY KEY,
    dataset_id INTEGER REFERENCES datasets(id),
    customer_reference VARCHAR(255),
    churn_probability FLOAT,
    risk_level VARCHAR(30),
    predicted_churn INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 7. SHAP explanations
CREATE TABLE IF NOT EXISTS shap_explanations (
    id SERIAL PRIMARY KEY,
    training_run_id INTEGER REFERENCES model_training_runs(id),
    customer_reference VARCHAR(255),
    feature_name VARCHAR(255),
    shap_value FLOAT,
    explanation_type VARCHAR(30),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 8. Generated reports
CREATE TABLE IF NOT EXISTS generated_reports (
    id SERIAL PRIMARY KEY,
    dataset_id INTEGER REFERENCES datasets(id),
    report_type VARCHAR(50),
    file_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 9. Activity logs
CREATE TABLE IF NOT EXISTS activity_logs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    action VARCHAR(255),
    details JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
