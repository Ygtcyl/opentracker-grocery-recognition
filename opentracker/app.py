"""Camera application: the full OpenTracker system.

    python -m opentracker run
    python -m opentracker run --source video.mp4 --no-show

Window keys:
    C or SPACE  close the session → receipt → a new session starts
    Q           close the session (if it has items) and quit
"""

from __future__ import annotations

import time

from .config import resolve
from .controller import CheckoutController, catalog_mismatch
from .db import Database
from .detector import Detector

_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")   # cv2 cannot draw Turkish letters


def build_detector(cfg) -> Detector:
    m = cfg["model"]
    clf = str(resolve(m["classifier"])) if m.getboolean("second_check") else None
    return Detector(str(resolve(m["weights"])), clf, m.getfloat("conf"), m.getint("imgsz"),
                    m.get("device") or None, m["tracker"], m.getfloat("yolo_trust"),
                    m.getfloat("clf_override"))


def draw_overlay(frame, ctrl: CheckoutController, fps: float):
    import cv2
    b = ctrl.backend
    lines = [f"Oturum: {b.session_code or '-'}   FPS: {fps:.1f}"]
    for key, qty in b.basket.items():
        p = b.products[key]
        lines.append(f"{p.name} x{qty}  {p.unit_price * qty:.2f} TL")
    lines.append(f"TOPLAM: {b.total:.2f} TL")
    lines.append("C/SPACE: fis   Q: cikis")
    y = 28
    for i, text in enumerate(lines):
        color = (0, 220, 0) if i == len(lines) - 2 else (255, 255, 255)
        cv2.putText(frame, text.translate(_ASCII), (10, y), cv2.FONT_HERSHEY_SIMPLEX,
                    0.65, (0, 0, 0), 4)
        cv2.putText(frame, text.translate(_ASCII), (10, y), cv2.FONT_HERSHEY_SIMPLEX,
                    0.65, color, 2)
        y += 26
    return frame


def run(cfg, source=None, show=True):
    import cv2
    db = Database.from_config(cfg)
    detector = build_detector(cfg)
    ctrl = CheckoutController(db, cfg)

    missing, unused = catalog_mismatch(detector.class_names, ctrl.backend.products)
    if missing:
        print("UYARI: Modelin tanıdığı ama katalogda olmayan sınıflar (ücretlendirilmez):",
              ", ".join(missing))
    if unused:
        print("Bilgi: Katalogda olup modelin tanımadığı ürünler:", ", ".join(unused))
    print(f"İkinci kontrol: {'açık' if detector.checker else 'kapalı'}")

    src = source if source is not None else cfg["camera"]["source"]
    src = int(src) if str(src).isdigit() else src
    ctrl.start()
    last, fps = time.perf_counter(), 0.0
    try:
        for result, dets, ms in detector.stream(src):
            ctrl.feed(dets, ms)
            now = time.perf_counter()
            fps = 0.9 * fps + 0.1 * (1.0 / max(now - last, 1e-6))
            last = now
            if not show:
                continue
            cv2.imshow("OpenTracker", draw_overlay(result.plot(), ctrl, fps))
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("c"), ord("C"), ord(" ")):
                ctrl.close()
                ctrl.start()
            elif key in (ord("q"), ord("Q")):
                break
    except KeyboardInterrupt:
        pass
    finally:
        ctrl.close()
        db.close()
        if show:
            cv2.destroyAllWindows()
