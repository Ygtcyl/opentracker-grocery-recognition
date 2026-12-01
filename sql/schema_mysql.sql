-- OpenTracker – MySQL 8 schema (activity G)
-- Run once:  mysql -u root -p < sql/schema_mysql.sql
-- or:        python -m opentracker init-db

CREATE DATABASE IF NOT EXISTS opentracker
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_turkish_ci;
USE opentracker;

-- Product categories (meyve, sebze, fırın ...)
CREATE TABLE IF NOT EXISTS category (
  id    INT AUTO_INCREMENT PRIMARY KEY,
  name  VARCHAR(50) NOT NULL UNIQUE
) ENGINE=InnoDB;

-- Item catalog. class_key = class name produced by the YOLO model.
CREATE TABLE IF NOT EXISTS product (
  id              INT AUTO_INCREMENT PRIMARY KEY,
  class_key       VARCHAR(50)   NOT NULL UNIQUE,
  model_class_id  INT           NULL,
  name            VARCHAR(100)  NOT NULL,
  category_id     INT           NULL,
  unit            VARCHAR(10)   NOT NULL DEFAULT 'adet',
  unit_price      DECIMAL(10,2) NOT NULL,
  active          TINYINT(1)    NOT NULL DEFAULT 1,
  CONSTRAINT fk_product_category FOREIGN KEY (category_id) REFERENCES category(id)
) ENGINE=InnoDB;

-- One self-checkout session (from first item to receipt)
CREATE TABLE IF NOT EXISTS checkout_session (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  session_code  VARCHAR(32)   NOT NULL UNIQUE,
  started_at    DATETIME      NOT NULL,
  ended_at      DATETIME      NULL,
  item_count    INT           NOT NULL DEFAULT 0,
  total_amount  DECIMAL(10,2) NOT NULL DEFAULT 0,
  log_file      VARCHAR(255)  NULL,
  status        VARCHAR(20)   NOT NULL DEFAULT 'CLOSED'   -- CLOSED, RECEIPT_PRINTED
) ENGINE=InnoDB;

-- Every item counted in a session (one row per counted object)
CREATE TABLE IF NOT EXISTS session_item (
  id              INT AUTO_INCREMENT PRIMARY KEY,
  session_id      INT           NOT NULL,
  product_id      INT           NULL,            -- NULL = unknown object (Sprint 4, J)
  detected_label  VARCHAR(50)   NOT NULL,
  quantity        INT           NOT NULL DEFAULT 1,
  unit_price      DECIMAL(10,2) NOT NULL,
  line_total      DECIMAL(10,2) NOT NULL,
  detected_at     DATETIME      NOT NULL,
  CONSTRAINT fk_item_session FOREIGN KEY (session_id)
    REFERENCES checkout_session(id) ON DELETE CASCADE,
  CONSTRAINT fk_item_product FOREIGN KEY (product_id) REFERENCES product(id)
) ENGINE=InnoDB;

-- Application user (adjust the password)
-- CREATE USER IF NOT EXISTS 'opentracker'@'localhost' IDENTIFIED BY 'change-me';
-- GRANT ALL PRIVILEGES ON opentracker.* TO 'opentracker'@'localhost';
