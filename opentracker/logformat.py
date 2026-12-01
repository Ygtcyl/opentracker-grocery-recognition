"""The console/log line format shared by the back-end and the bridge.

This file is the single source of truth for the format (risk R7). Every line
the back-end prints to the console is also appended to the session log:

    2026-11-21 10:00:03 | SESSION_START | session=S20261121-100003
    2026-11-21 10:00:05 | ITEM | name=Elma | qty=1 | in_basket=1 | unit_price=9.00 | line_total=9.00 | total=9.00 | key=apple
    2026-11-21 10:00:40 | SESSION_END | items=3 | total=30.50

Fields are separated by " | ", the first two are time and event, the rest are
key=value pairs. Values must not contain "|".
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path

SEP = " | "
TIME_FMT = "%Y-%m-%d %H:%M:%S"


class LogFormatError(ValueError):
    pass


def format_line(time: str, event: str, **fields) -> str:
    parts = [time, event]
    for k, v in fields.items():
        v = f"{v:.2f}" if isinstance(v, Decimal) else str(v)
        parts.append(f"{k}={v.replace('|', '/')}")
    return SEP.join(parts)


def parse_line(line: str):
    parts = line.rstrip("\n").split(SEP)
    if len(parts) < 2:
        raise LogFormatError(f"Geçersiz satır: {line!r}")
    fields = {}
    for p in parts[2:]:
        if "=" not in p:
            raise LogFormatError(f"key=value bekleniyordu: {p!r}")
        k, v = p.split("=", 1)
        fields[k] = v
    return parts[0], parts[1], fields


@dataclass
class LoggedItem:
    time: str
    key: str
    name: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


@dataclass
class ParsedSession:
    session_code: str = ""
    started_at: str = ""
    ended_at: str | None = None
    items: list[LoggedItem] = field(default_factory=list)
    declared_total: Decimal | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def total(self) -> Decimal:
        return sum((i.line_total for i in self.items), Decimal("0.00"))


def parse_log(path: str | Path, strict: bool = True) -> ParsedSession:
    """Read a session log. With strict=True a missing SESSION_START/END or a
    total that does not match the items raises LogFormatError."""
    s = ParsedSession()
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            time, event, f = parse_line(line)
            if event == "SESSION_START":
                s.session_code, s.started_at = f["session"], time
            elif event == "ITEM":
                s.items.append(LoggedItem(time, f["key"], f["name"], int(f["qty"]),
                                          Decimal(f["unit_price"]),
                                          Decimal(f["line_total"])))
            elif event == "SESSION_END":
                s.ended_at, s.declared_total = time, Decimal(f["total"])
            else:
                s.warnings.append(f"Satır {n}: bilinmeyen olay {event}")
        except (LogFormatError, KeyError, ValueError, InvalidOperation) as e:
            s.warnings.append(f"Satır {n}: okunamadı ({e})")

    problems = []
    if not s.session_code:
        problems.append("SESSION_START yok")
    if s.ended_at is None:
        problems.append("SESSION_END yok (oturum kapanmamış)")
    elif s.declared_total != s.total:
        problems.append(f"Toplam tutmuyor: log {s.declared_total}, kalemler {s.total}")
    for it in s.items:
        if it.unit_price * it.quantity != it.line_total:
            problems.append(f"{it.key}: birim fiyat × adet ≠ satır tutarı")
    if strict and (problems or s.warnings):
        raise LogFormatError("; ".join(problems + s.warnings))
    s.warnings += problems
    return s
