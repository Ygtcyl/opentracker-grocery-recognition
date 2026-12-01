"""Log-to-receipt bridge.

session log  →  parse + validate  →  MySQL (checkout_session, session_item)
             →  Jasper receipt (PDF)   or   text receipt (fallback)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .config import resolve
from .db import Database, money
from .logformat import parse_log


@dataclass
class BridgeResult:
    session_id: int
    session_code: str
    total: str
    receipt_path: Path
    warnings: list[str]


def text_receipt(db: Database, session_id: int, store_name: str) -> str:
    s = db.query("SELECT * FROM checkout_session WHERE id = ?", (session_id,))[0]
    w = 44
    lines = ["=" * w, store_name.center(w), "Self-Checkout Fişi".center(w),
             f"Fiş no: {s['session_code']}", f"Tarih : {s['ended_at']}", "-" * w,
             f"{'Ürün':<18}{'Adet':>5}{'Birim':>10}{'Tutar':>11}"]
    for r in db.receipt_lines(session_id):
        lines.append(f"{str(r['product_name'])[:18]:<18}{int(r['quantity']):>5}"
                     f"{money(r['unit_price']):>10}{money(r['line_total']):>11}")
    lines += ["-" * w, f"{'TOPLAM (TL)':<30}{money(s['total_amount']):>14}",
              f"{'Ürün sayısı':<30}{s['item_count']:>14}", "=" * w,
              "Teşekkür ederiz!".center(w)]
    return "\n".join(lines) + "\n"


def jasper_receipt(cfg, session_id: int, out_base: Path) -> Path:
    """Fill jasper/receipt.jrxml with pyreportjasper (needs Java + MySQL JDBC)."""
    from pyreportjasper import PyReportJasper
    d = cfg["database"]
    report = PyReportJasper()
    report.config(
        str(resolve(cfg["jasper"]["template"])), str(out_base),
        output_formats=["pdf"], parameters={"SESSION_ID": str(session_id)},
        db_connection={"driver": "mysql", "username": d["user"],
                       "password": d["password"], "host": d["host"],
                       "database": d["database"], "port": d["port"],
                       "jdbc_driver": "com.mysql.cj.jdbc.Driver",
                       "jdbc_dir": str(resolve(cfg["jasper"]["jdbc_dir"]))},
        locale="tr_TR")
    report.process_report()
    return out_base.with_suffix(".pdf")


def run_bridge(log_path: str | Path, db: Database, cfg) -> BridgeResult:
    parsed = parse_log(log_path, strict=True)
    products = db.products()
    warnings = list(parsed.warnings)
    for it in parsed.items:
        p = products.get(it.key)
        if p is None:
            warnings.append(f"{it.key} katalogda yok")
        elif p.unit_price != it.unit_price:
            warnings.append(f"{it.key}: log fiyatı {it.unit_price}, katalog {p.unit_price}")

    session_id = db.save_session(parsed, str(log_path), products)

    receipt_dir = resolve(cfg["app"]["receipt_dir"])
    receipt_dir.mkdir(parents=True, exist_ok=True)
    out_base = receipt_dir / parsed.session_code
    use_jasper = cfg["jasper"].getboolean("enabled") and db.engine == "mysql"
    if use_jasper:
        receipt = jasper_receipt(cfg, session_id, out_base)
    else:
        receipt = out_base.with_suffix(".txt")
        receipt.write_text(text_receipt(db, session_id, cfg["app"]["store_name"]),
                           encoding="utf-8")
    db.mark_printed(session_id)
    return BridgeResult(session_id, parsed.session_code, f"{parsed.total:.2f}",
                        receipt, warnings)
