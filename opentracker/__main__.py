"""Command line interface.

    python -m opentracker init-db
    python -m opentracker load-catalog data/catalog.csv
    python -m opentracker products
    python -m opentracker simulate apple apple banana Tomato --bridge
    python -m opentracker bridge logs/S20261121-100003-123.log
    python -m opentracker check
    python -m opentracker run
"""

import argparse
import sys

from .backend import CheckoutBackend
from .bridge import run_bridge
from .config import load_config, resolve
from .db import Database
from .fake_detector import fake_stream


def main(argv=None):
    p = argparse.ArgumentParser(prog="opentracker")
    p.add_argument("--config", help="config.ini path")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db", help="create tables")
    lc = sub.add_parser("load-catalog", help="import catalog.csv into the DB")
    lc.add_argument("csv", nargs="?", default="data/catalog.csv")
    sub.add_parser("products", help="list the catalog")
    sim = sub.add_parser("simulate", help="run a session with fake detections")
    sim.add_argument("items", nargs="+", help="class keys, e.g. apple apple banana")
    sim.add_argument("--bridge", action="store_true", help="create the receipt too")
    br = sub.add_parser("bridge", help="create the receipt from a session log")
    br.add_argument("log")
    sub.add_parser("check", help="pre-flight check: DB, catalog, model, camera")
    rn = sub.add_parser("run", help="start the camera application")
    rn.add_argument("--source", help="camera index or video file (overrides config)")
    rn.add_argument("--no-show", action="store_true", help="no video window")
    args = p.parse_args(argv)

    cfg = load_config(args.config)
    if args.cmd == "run":
        from .app import run
        return run(cfg, args.source, show=not args.no_show)
    if args.cmd == "check":
        return 0 if preflight(cfg) else 1
    db = Database.from_config(cfg)
    try:
        if args.cmd == "init-db":
            db.init_schema()
            print(f"Tablolar hazır ({db.engine}).")
        elif args.cmd == "load-catalog":
            print(f"{db.load_catalog_csv(resolve(args.csv))} ürün yüklendi.")
        elif args.cmd == "products":
            for k, pr in sorted(db.products().items(), key=lambda kv: kv[1].id):
                print(f"{pr.id:>3}  {k:<14} {pr.name:<18} {pr.unit_price:>8} TL")
        elif args.cmd == "simulate":
            products = db.products()
            unknown = [i for i in args.items if i not in products]
            if unknown:
                print("Katalogda olmayan anahtarlar:", ", ".join(unknown))
            backend = CheckoutBackend(products, resolve(cfg["app"]["log_dir"]),
                                      cfg["app"].getint("min_frames"))
            backend.start()
            for tid, label, conf in fake_stream(args.items,
                                                frames=backend.min_frames + 3):
                backend.on_detection(tid, label, conf)
            log = backend.close()
            print(f"\nLog: {log}")
            if args.bridge:
                _bridge(log, db, cfg)
        elif args.cmd == "bridge":
            _bridge(resolve(args.log), db, cfg)
    finally:
        db.close()


def preflight(cfg) -> bool:
    """Checks everything the camera application needs; prints OK / HATA."""
    ok = True

    def line(passed, text):
        nonlocal ok
        ok = ok and passed
        print(f"[{'OK  ' if passed else 'HATA'}] {text}")

    products = {}
    try:
        db = Database.from_config(cfg)
        products = db.products()
        db.close()
        line(bool(products), f"Veritabanı ({cfg['database']['engine']}): "
                             f"{len(products)} aktif ürün")
    except Exception as e:  # noqa: BLE001
        line(False, f"Veritabanına bağlanılamadı: {e}")

    weights = resolve(cfg["model"]["weights"])
    line(weights.exists(), f"YOLO ağırlıkları: {weights}")
    if cfg["model"].getboolean("second_check"):
        clf = resolve(cfg["model"]["classifier"])
        line(clf.exists(), f"Sınıflandırıcı: {clf}")

    if weights.exists() and products:
        from ultralytics import YOLO
        from .controller import catalog_mismatch
        missing, unused = catalog_mismatch(YOLO(str(weights)).names.values(), products)
        line(not missing, "Model sınıfları katalogda" +
             (f" – eksik: {', '.join(missing)}" if missing else ""))
        if unused:
            print(f"       Bilgi: modelin tanımadığı katalog ürünleri: {', '.join(unused)}")

    import cv2
    src = cfg["camera"]["source"]
    cap = cv2.VideoCapture(int(src) if src.isdigit() else src)
    line(cap.isOpened() and cap.read()[0], f"Kamera / kaynak: {src}")
    cap.release()
    print("\nHazır." if ok else "\nYukarıdaki hataları düzeltin.")
    return ok


def _bridge(log, db, cfg):
    r = run_bridge(log, db, cfg)
    print(f"Oturum {r.session_code} (id={r.session_id}) kaydedildi. Toplam {r.total} TL")
    for w in r.warnings:
        print("UYARI:", w)
    print(f"Fiş: {r.receipt_path}")
    if r.receipt_path.suffix == ".txt":
        print("\n" + r.receipt_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    sys.exit(main())
