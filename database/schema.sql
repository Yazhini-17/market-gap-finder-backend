-- Market Gap Finder — MySQL schema
-- Run this in MySQL Workbench (or `mysql -u root -p < schema.sql`) to
-- create the database by hand. The FastAPI app also creates these same
-- tables automatically on startup via SQLAlchemy if they don't exist yet,
-- so running this file manually is optional but useful for inspecting
-- the schema up front or setting permissions before the app connects.

CREATE DATABASE IF NOT EXISTS market_gap_finder
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE market_gap_finder;

-- One row per Tamil Nadu pincode we have data for.
CREATE TABLE IF NOT EXISTS pincodes (
  id                 INT AUTO_INCREMENT PRIMARY KEY,
  pincode            VARCHAR(6)   NOT NULL,
  area               VARCHAR(120) NOT NULL,
  district           VARCHAR(80)  NOT NULL,
  state              VARCHAR(80)  NOT NULL DEFAULT 'Tamil Nadu',
  latitude           DOUBLE       NULL,
  longitude          DOUBLE       NULL,
  population         INT          NOT NULL,
  population_source  VARCHAR(200) NOT NULL DEFAULT 'Census 2011 (locality-level estimate)',
  updated_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
                                   ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_pincodes_pincode (pincode),
  KEY idx_pincodes_district (district)
) ENGINE=InnoDB;

-- One row per registered account (email/password auth).
CREATE TABLE IF NOT EXISTS users (
  id                 INT AUTO_INCREMENT PRIMARY KEY,
  email              VARCHAR(190) NOT NULL,
  name               VARCHAR(120) NULL,
  password_hash      VARCHAR(255) NOT NULL,
  password_salt      VARCHAR(64)  NOT NULL,
  is_admin           TINYINT      NOT NULL DEFAULT 0,
  created_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
                                   ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_users_email (email)
) ENGINE=InnoDB;

-- One row per (pincode, category) opportunity — the Market Gap Score table.
CREATE TABLE IF NOT EXISTS opportunities (
  id                 INT AUTO_INCREMENT PRIMARY KEY,
  pincode            VARCHAR(6)   NOT NULL,
  area               VARCHAR(120) NOT NULL,
  district           VARCHAR(80)  NOT NULL,
  category           VARCHAR(80)  NOT NULL,
  population         INT          NOT NULL,
  competitors        INT          NOT NULL,
  demand_score       INT          NOT NULL,
  competition_score  INT          NOT NULL,
  gap_score          INT          NOT NULL,
  data_source        VARCHAR(30)  NOT NULL DEFAULT 'seed',  -- 'seed' | 'live_osm'
  created_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
                                   ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_pincode_category (pincode, category),
  KEY idx_opportunities_district (district),
  KEY idx_opportunities_category (category),
  KEY idx_opportunities_gap_score (gap_score)
) ENGINE=InnoDB;

-- One row per successful sign-in — powers the admin panel's login history.
CREATE TABLE IF NOT EXISTS login_history (
  id                 INT AUTO_INCREMENT PRIMARY KEY,
  user_id            INT          NULL,
  email              VARCHAR(190) NOT NULL,
  is_admin           TINYINT      NOT NULL DEFAULT 0,
  ip_address         VARCHAR(64)  NULL,
  user_agent         VARCHAR(255) NULL,
  created_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_login_history_user_id (user_id),
  KEY idx_login_history_email (email),
  KEY idx_login_history_created_at (created_at),
  CONSTRAINT fk_login_history_user
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB;

-- One row per admin action (promote/demote/rename/delete a user) — an
-- audit trail shown in the admin panel.
CREATE TABLE IF NOT EXISTS admin_action_log (
  id                 INT AUTO_INCREMENT PRIMARY KEY,
  admin_id           INT          NULL,
  admin_email        VARCHAR(190) NOT NULL,
  action             VARCHAR(40)  NOT NULL,  -- promote_admin | demote_admin | update_name | delete_user
  target_user_id     INT          NULL,
  target_email       VARCHAR(190) NULL,
  details            TEXT         NULL,
  created_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  KEY idx_admin_action_log_admin_id (admin_id),
  KEY idx_admin_action_log_target_user_id (target_user_id),
  KEY idx_admin_action_log_action (action),
  KEY idx_admin_action_log_created_at (created_at),
  CONSTRAINT fk_admin_action_log_admin
    FOREIGN KEY (admin_id) REFERENCES users (id) ON DELETE SET NULL,
  CONSTRAINT fk_admin_action_log_target
    FOREIGN KEY (target_user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB;
