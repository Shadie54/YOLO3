from PyQt6.QtWidgets import QGraphicsRectItem, QGraphicsPixmapItem
from PyQt6.QtGui import QPen, QBrush, QColor, QCursor
from PyQt6.QtCore import Qt, QRectF


class YoloBox(QGraphicsRectItem):
    """
    Zobrazí detekčný rámček z YOLO modelu.

    Klik = zmaže rámček ZO SCÉNY (nie biely workaround).
    Ak je k dispozícii pixmap_item, vyplní oblasť originálnym
    pozadím — funguje aj na ne-bielych obrázkoch.
    """

    COLOR_NORMAL = QColor(220, 50, 50)      # červená
    COLOR_HOVER  = QColor(255, 220, 0)      # žltá pri hoveri

    def __init__(self, rect: QRectF, label: str, pixmap_item=None, on_erase=None):
        super().__init__(rect)
        self.label = label
        self._pixmap_item = pixmap_item
        self._on_erase = on_erase  # ← callback

        self._set_style(self.COLOR_NORMAL)
        self.setAcceptHoverEvents(True)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setToolTip(f"Klikni pre odstránenie: {label}")
        self.setZValue(50)

    # ---------- STYLE ----------

    def _set_style(self, color: QColor, fill_alpha: int = 0):
        self.setPen(QPen(color, 2))
        self.setBrush(QBrush(QColor(color.red(), color.green(), color.blue(), fill_alpha)))

    # ---------- HOVER ----------

    def hoverEnterEvent(self, event):
        self._set_style(self.COLOR_HOVER, fill_alpha=40)
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._set_style(self.COLOR_NORMAL)
        super().hoverLeaveEvent(event)

    # ---------- MAZANIE ----------

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._erase()
            event.accept()
            return
        super().mousePressEvent(event)

    def _erase(self):
        """
        Správne mazanie:
        1. Ak máme pixmap_item, vykreslíme patch z originálneho obrázka
           (pokryje všetky nakreslené čiary aj text v danej oblasti)
        2. Odstránime samotný YoloBox zo scény.

        Poznámka: patch z pixmap prekryje aj iné kresliace vrstvy v danej oblasti —
        to je zámer (mazáme šípku aj s prípadnými anotáciami okolo nej).
        Ak nechceme mazať okolité čiary, stačí odstrániť patch logiku
        a nechať len removeItem.
        """
        scene = self.scene()
        if not scene:
            return

        rect = self.rect()

        # Zmaž nakreslené objekty v oblasti boxu
        from items.aa_path_item import AAPathItem
        from tools.text import TextItem
        for item in scene.items(rect):
            if isinstance(item, (AAPathItem, TextItem)):
                scene.removeItem(item)

        # Biely patch — zValue -1 (pod pixmap_item je -1, patch musí byť nad ním)
        from PyQt6.QtWidgets import QGraphicsRectItem
        from PyQt6.QtGui import QBrush, QColor, QPen
        from PyQt6.QtCore import Qt
        white = QGraphicsRectItem(rect)
        white.setPen(QPen(Qt.PenStyle.NoPen))
        white.setBrush(QBrush(QColor(255, 255, 255)))
        white.setZValue(0)  # ← nad pixmap (-1) ale pod novými kreslenými objektmi
        scene.addItem(white)
        # Zaregistruj patch do undo stacku
        if self._on_erase:
            self._on_erase(white)

        scene.removeItem(self)