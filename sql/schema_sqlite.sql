-- Same schema for SQLite (offline development and unit tests)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS category (
  id    INTEGER PRIMARY KEY AUTOINCREMENT,
  name  TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS product (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  class_key       TEXT    NOT NULL UNIQUE,
  model_class_id  INTEGER NULL,
  name            TEXT    NOT NULL,
  category_id     INTEGER NULL REFERENCES category(id),
  unit            TEXT    NOT NULL DEFAULT 'adet',
  unit_price      NUMERIC NOT NULL,
  active          INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS checkout_session (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  session_code  TEXT    NOT NULL UNIQUE,
  started_at    TEXT    NOT NULL,
  ended_at      TEXT    NULL,
  item_count    INTEGER NOT NULL DEFAULT 0,
  total_amount  NUMERIC NOT NULL DEFAULT 0,
  log_file      TEXT    NULL,
  status        TEXT    NOT NULL DEFAULT 'CLOSED'
);

CREATE TABLE IF NOT EXISTS session_item (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  session_id      INTEGER NOT NULL REFERENCES checkout_session(id) ON DELETE CASCADE,
  product_id      INTEGER NULL REFERENCES product(id),
  detected_label  TEXT    NOT NULL,
  quantity        INTEGER NOT NULL DEFAULT 1,
  unit_price      NUMERIC NOT NULL,
  line_total      NUMERIC NOT NULL,
  detected_at     TEXT    NOT NULL
);
