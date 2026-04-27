from pathlib import Path

import cv2
import numpy as np
from PyQt6.QtGui import QImage, QPixmap


# Podporované formáty
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif"}


def load_image(path: str | Path) -> np.ndarray | None:
    """
    Načíta obrázok z disku — funguje aj s Unicode cestami (Windows).
    Vracia BGR numpy array alebo None ak sa nepodarilo načítať.
    """
    try:
        with open(path, "rb") as f:
            data = np.frombuffer(f.read(), dtype=np.uint8)
        img = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if img is None:
            print(f"[image_utils] cv2.imdecode vrátil None pre: {path}")
        return img
    except Exception as e:
        print(f"[image_utils] Chyba pri načítaní {path}: {e}")
        return None


def cv2_to_qpixmap(cv_img: np.ndarray) -> QPixmap:
    """Konvertuje BGR cv2 obrázok na QPixmap."""
    rgb = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
    h, w, ch = rgb.shape
    qt_img = QImage(rgb.data, w, h, rgb.strides[0], QImage.Format.Format_RGB888)
    # .copy() — qt_img sa nesmie uvoľniť kým QPixmap žije
    return QPixmap.fromImage(qt_img.copy())


def collect_images(folder: str | Path) -> list[Path]:
    """
    Vráti zoradený zoznam obrázkov v zadanom priečinku.
    Neprehľadáva podpriečinky.
    """
    folder = Path(folder)
    return sorted(
        p for p in folder.iterdir()
        if p.suffix.lower() in IMAGE_EXTENSIONS
    )
