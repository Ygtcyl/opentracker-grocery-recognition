"""Settings from config.ini (copy config.example.ini to config.ini)."""

import configparser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DEFAULTS = {
    "database": {"engine": "sqlite", "sqlite_path": "opentracker.db",
                 "host": "localhost", "port": "3306", "user": "opentracker",
                 "password": "", "database": "opentracker"},
    "app": {"log_dir": "logs", "receipt_dir": "receipts", "min_frames": "5",
            "store_name": "OpenTracker Market"},
    "jasper": {"template": "jasper/receipt.jrxml", "jdbc_dir": "jasper/jdbc",
               "enabled": "false"},
    "model": {"weights": "models/opentracker_yolo.pt",
              "classifier": "models/second_check.joblib", "second_check": "true",
              "conf": "0.5", "imgsz": "640", "device": "", "tracker": "bytetrack.yaml",
              "yolo_trust": "0.70", "clf_override": "0.90"},
    "camera": {"source": "0"},
}


def load_config(path=None) -> configparser.ConfigParser:
    cfg = configparser.ConfigParser()
    cfg.read_dict(DEFAULTS)
    path = Path(path) if path else ROOT / "config.ini"
    if path.exists():
        cfg.read(path, encoding="utf-8")
    return cfg


def resolve(path_str: str) -> Path:
    """Relative paths in the config are relative to the project root."""
    p = Path(path_str)
    return p if p.is_absolute() else ROOT / p
