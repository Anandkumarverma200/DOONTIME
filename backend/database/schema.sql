CREATE DATABASE IF NOT EXISTS doontime
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

USE doontime;

CREATE TABLE IF NOT EXISTS users (
  user_id CHAR(36) NOT NULL PRIMARY KEY,
  email VARCHAR(254) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('admin', 'operator') NOT NULL DEFAULT 'operator',
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
    ON UPDATE CURRENT_TIMESTAMP(3)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS revoked_tokens (
  token_id CHAR(64) NOT NULL PRIMARY KEY,
  user_id CHAR(36) NOT NULL,
  revoked_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  expires_at DATETIME(3) NOT NULL,
  INDEX idx_revoked_tokens_expires_at (expires_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS machines (
  machine_id VARCHAR(64) NOT NULL PRIMARY KEY,
  name VARCHAR(120) NOT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
    ON UPDATE CURRENT_TIMESTAMP(3)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS sensor_readings (
  reading_id CHAR(36) NOT NULL PRIMARY KEY,
  machine_id VARCHAR(64) NOT NULL,
  product_type ENUM('L', 'M', 'H') NOT NULL,
  air_temperature_k DECIMAL(8, 3) NOT NULL,
  process_temperature_k DECIMAL(8, 3) NOT NULL,
  rotational_speed_rpm DECIMAL(10, 3) NOT NULL,
  torque_nm DECIMAL(10, 3) NOT NULL,
  tool_wear_min DECIMAL(10, 3) NOT NULL,
  data_source ENUM('simulated', 'sensor') NOT NULL,
  recorded_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  CONSTRAINT fk_sensor_readings_machine
    FOREIGN KEY (machine_id) REFERENCES machines(machine_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  INDEX idx_sensor_readings_machine_time (machine_id, recorded_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS predictions (
  prediction_id CHAR(36) NOT NULL PRIMARY KEY,
  reading_id CHAR(36) NOT NULL,
  model_version VARCHAR(64) NOT NULL,
  risk_score DECIMAL(8, 7) NOT NULL,
  risk_category ENUM('LOW', 'MEDIUM', 'HIGH', 'CRITICAL') NOT NULL,
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  CONSTRAINT fk_predictions_reading
    FOREIGN KEY (reading_id) REFERENCES sensor_readings(reading_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT chk_predictions_risk_score CHECK (risk_score >= 0 AND risk_score <= 1),
  INDEX idx_predictions_created_at (created_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS anomalies (
  anomaly_id CHAR(36) NOT NULL PRIMARY KEY,
  reading_id CHAR(36) NOT NULL UNIQUE,
  anomaly_score DOUBLE NOT NULL,
  is_anomaly BOOLEAN NOT NULL,
  severity ENUM('NONE', 'MEDIUM', 'HIGH', 'CRITICAL') NOT NULL,
  range_flags JSON NOT NULL,
  recommended_action VARCHAR(500) NOT NULL,
  detected_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  CONSTRAINT fk_anomalies_reading
    FOREIGN KEY (reading_id) REFERENCES sensor_readings(reading_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  INDEX idx_anomalies_detected_at (detected_at)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS maintenance_work_orders (
  work_order_id CHAR(36) NOT NULL PRIMARY KEY,
  machine_id VARCHAR(64) NOT NULL,
  prediction_id CHAR(36) NULL UNIQUE,
  failure_probability DECIMAL(8, 7) NOT NULL,
  risk_level ENUM('LOW', 'MEDIUM', 'HIGH', 'CRITICAL') NOT NULL,
  problem_description VARCHAR(1000) NOT NULL,
  recommended_action VARCHAR(1000) NOT NULL,
  status ENUM('pending', 'in_progress', 'completed') NOT NULL DEFAULT 'pending',
  created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
    ON UPDATE CURRENT_TIMESTAMP(3),
  CONSTRAINT fk_work_orders_machine
    FOREIGN KEY (machine_id) REFERENCES machines(machine_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_work_orders_prediction
    FOREIGN KEY (prediction_id) REFERENCES predictions(prediction_id)
    ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT chk_work_orders_failure_probability
    CHECK (failure_probability >= 0 AND failure_probability <= 1),
  INDEX idx_work_orders_status_created (status, created_at)
) ENGINE=InnoDB;
