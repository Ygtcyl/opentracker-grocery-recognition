"""Database access for MySQL (PyMySQL) and SQLite.

SQL in this module is written with '?' placeholders; for MySQL they are
converted to '%s'. Money values are handled as Decimal.
"""

from __future__ import annotations

import csv
import re
import sqlite3
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from .config import ROOT, resolve

SQL_DIR = ROOT / "sql"


@dataclass(frozen=True)
class Product:
    id: int
    key: str
    name: str
    unit_price: Decimal


def money(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


class Database:
    def __init__(self, engine: str = "sqlite", **params):
        self.engine = engine
        self.params = params
        if engine == "sqlite":
            self.conn = sqlite3.connect(params.get("sqlite_path", ":memory:"))
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")
        elif engine == "mysql":
            import pymysql
            self.conn = pymysql.connect(
                host=params["host"], port=int(params["port"]),
                user=params["user"], password=params["password"],
                database=params.get("database"), charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor, autocommit=False)
        else:
            raise ValueError(f"Bilinmeyen veritabanı motoru: {engine}")

    @classmethod
    def from_config(cls, cfg) -> "Database":
        d = cfg["database"]
        if d["engine"] == "sqlite":
            return cls("sqlite", sqlite_path=str(resolve(d["sqlite_path"])))
        return cls("mysql", host=d["host"], port=d["port"], user=d["user"],
                   password=d["password"], database=d["database"])

    # ------------------------------------------------------------ helpers
    def _sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.engine == "mysql" else sql

    def execute(self, sql: str, params=()):
        cur = self.conn.cursor()
        cur.execute(self._sql(sql), params)
        return cur

    def query(self, sql: str, params=()) -> list[dict]:
        return [dict(r) for r in self.execute(sql, params).fetchall()]

    def commit(self):
        self.conn.commit()

    def close(self):
        self.conn.close()

    # ------------------------------------------------------------ schema
    def init_schema(self):
        if self.engine == "sqlite":
            self.conn.executescript((SQL_DIR / "schema_sqlite.sql").read_text("utf-8"))
            return
        text = (SQL_DIR / "schema_mysql.sql").read_text("utf-8")
        text = re.sub(r"--[^\n]*", "", text)
        cur = self.conn.cursor()
        for stmt in (s.strip() for s in text.split(";")):
            if stmt:
                cur.execute(stmt)
        self.conn.commit()

    # ------------------------------------------------------------ catalog
    def load_catalog_csv(self, path: str | Path) -> int:
        """Insert or update products from catalog.csv. Returns row count."""
        with open(path, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        for r in rows:
            cat_id = None
            if r.get("category"):
                found = self.query("SELECT id FROM category WHERE name = ?", (r["category"],))
                cat_id = found[0]["id"] if found else \
                    self.execute("INSERT INTO category (name) VALUES (?)",
                                 (r["category"],)).lastrowid
            values = (r.get("id") or None, r["name_tr"], cat_id,
                      r.get("unit") or "adet", str(money(r["price_tl"])))
            existing = self.query("SELECT id FROM product WHERE class_key = ?", (r["key"],))
            if existing:
                self.execute("UPDATE product SET model_class_id=?, name=?, category_id=?, "
                             "unit=?, unit_price=?, active=1 WHERE class_key=?",
                             values + (r["key"],))
            else:
                self.execute("INSERT INTO product (model_class_id, name, category_id, unit, "
                             "unit_price, class_key) VALUES (?, ?, ?, ?, ?, ?)",
                             values + (r["key"],))
        self.commit()
        return len(rows)

    def products(self) -> dict[str, Product]:
        rows = self.query("SELECT id, class_key, name, unit_price FROM product "
                          "WHERE active = 1")
        return {r["class_key"]: Product(r["id"], r["class_key"], r["name"],
                                        money(r["unit_price"])) for r in rows}

    # ------------------------------------------------------------ sessions
    def find_session(self, session_code: str):
        rows = self.query("SELECT * FROM checkout_session WHERE session_code = ?",
                          (session_code,))
        return rows[0] if rows else None

    def save_session(self, parsed, log_file: str, products: dict[str, Product]) -> int:
        """Store a parsed session log. If the session was stored before, the
        existing id is returned and nothing is written twice."""
        old = self.find_session(parsed.session_code)
        if old:
            return old["id"]
        sid = self.execute(
            "INSERT INTO checkout_session (session_code, started_at, ended_at, "
            "item_count, total_amount, log_file, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (parsed.session_code, parsed.started_at, parsed.ended_at,
             len(parsed.items), str(parsed.total), str(log_file), "CLOSED")).lastrowid
        for it in parsed.items:
            prod = products.get(it.key)
            self.execute(
                "INSERT INTO session_item (session_id, product_id, detected_label, "
                "quantity, unit_price, line_total, detected_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (sid, prod.id if prod else None, it.key, it.quantity,
                 str(it.unit_price), str(it.line_total), it.time))
        self.commit()
        return sid

    def mark_printed(self, session_id: int):
        self.execute("UPDATE checkout_session SET status = 'RECEIPT_PRINTED' WHERE id = ?",
                     (session_id,))
        self.commit()

    def receipt_lines(self, session_id: int) -> list[dict]:
        """Same grouping the Jasper template uses (jasper/receipt_query.sql)."""
        return self.query(
            "SELECT COALESCE(p.name, si.detected_label) AS product_name, "
            "SUM(si.quantity) AS quantity, si.unit_price AS unit_price, "
            "SUM(si.line_total) AS line_total "
            "FROM session_item si LEFT JOIN product p ON p.id = si.product_id "
            "WHERE si.session_id = ? "
            "GROUP BY COALESCE(p.name, si.detected_label), si.unit_price "
            "ORDER BY MIN(si.id)", (session_id,))
