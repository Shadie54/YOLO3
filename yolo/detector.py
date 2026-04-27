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
        """Načíta model ak ešte nie je načítaný."""
        if self._model is not None:
            return
        if not self._model_path.exists():
            raise FileNotFoundError(f"YOLO model nenájdený: {self._model_path}")
        from ultralytics import YOLO
        self._model = YOLO(str(self._model_path))
        self._names = self._model.names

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
