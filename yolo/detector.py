from pathlib import Path
import numpy as np


class YoloDetector:
    """
    Wrapper okolo Ultralytics YOLO modelu.

    Lazy loading — model sa načíta až pri prvom volaní detect(),
    nie pri štarte aplikácie. Skracuje čas spustenia.
    """

    def __init__(self, model_path: str | Path):
        self._model_path = Path(model_path)
        self._model = None
        self._names: dict = {}

    def _load(self):
        if self._model is not None:
            return
        if not self._model_path.exists():
            raise FileNotFoundError(f"Model nenájdený: {self._model_path}")
        try:
            from ultralytics import YOLO
            self._model = YOLO(str(self._model_path))
        except Exception as e:
            raise RuntimeError(f"Chyba načítania YOLO modelu: {e}\nCesta: {self._model_path}")
        self._names = self._model.names

    @staticmethod
    def _check_dependencies():
        import importlib.metadata as meta
        required = {
            "numpy": "2.1.0",
            "opencv-python-headless": "4.8.0",
            "PyQt6": "6.7.0",
            "ultralytics": "8.0.0",
        }
        warnings = []
        for pkg, min_ver in required.items():
            try:
                ver = meta.version(pkg)
                from packaging.version import Version
                if Version(ver) < Version(min_ver):
                    warnings.append(f"  {pkg}: nainštalovaná {ver}, minimum {min_ver}")
            except meta.PackageNotFoundError:
                warnings.append(f"  {pkg}: NENÁJDENÁ")
        if warnings:
            print("⚠️  Upozornenie — zastaralé alebo chýbajúce knižnice:")
            for w in warnings:
                print(w)

    _check_dependencies()

    def detect(self, image: np.ndarray, conf_threshold: float = 0.25) -> list[dict]:
        """
        Spustí detekciu na BGR numpy obrázku.

        Vracia zoznam slovníkov:
        {
            "bbox":     (x1, y1, x2, y2),  # float, scénové súradnice
            "conf":     float,
            "class_id": int,
            "label":    str,
        }
        """
        self._load()

        results = self._model(image, verbose=False)[0]
        detections = []

        if results.boxes is None:
            return detections

        for box in results.boxes:
            conf = float(box.conf[0])
            if conf < conf_threshold:
                continue

            x1, y1, x2, y2 = box.xyxy[0].tolist()
            cls_id = int(box.cls[0])
            label = self._names.get(cls_id, str(cls_id))

            detections.append({
                "bbox":     (x1, y1, x2, y2),
                "conf":     conf,
                "class_id": cls_id,
                "label":    label,
            })

        return detections

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def class_names(self) -> dict:
        self._load()
        return self._names
