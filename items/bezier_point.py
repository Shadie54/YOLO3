from PyQt6.QtWidgets import QGraphicsEllipseItem, QGraphicsItem
from PyQt6.QtGui import QBrush, QColor, QPen
from PyQt6.QtCore import Qt, QPointF


class BezierPoint(QGraphicsEllipseItem):
    """
    Vizuálny kontrolný bod pre vektorové nástroje
    (Line, Polyline, Polycurve, PolylineDashed).

    Po presune zavolá callback on_moved(point) — nástroj si
    aktualizuje preview sám. Žiadny import nástrojov tu.
    """

    RADIUS = 5
    DEFAULT_RADIUS = 5  # fallback ak nie je nastavené
    COLOR_NORMAL  = QColor(0, 200, 255)
    COLOR_HOVER   = QColor(255, 200, 0)
    COLOR_SELECTED = QColor(255, 80, 80)

    def __init__(self, x: float, y: float, on_moved=None, radius: int = DEFAULT_RADIUS):
        r = radius
        super().__init__(-r, -r, r * 2, r * 2)
        self.setPos(x, y)
        self._on_moved = on_moved  # callback: callable(BezierPoint) | None

        self._apply_style(self.COLOR_NORMAL)

        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)
        self.setZValue(100)

    # ---------- STYLE ----------

    def _apply_style(self, color: QColor):
        self.setBrush(QBrush(color))
        self.setPen(QPen(Qt.GlobalColor.black, 0.5))

    # ---------- HOVER ----------

    def hoverEnterEvent(self, event):
        self._apply_style(self.COLOR_HOVER)
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        color = self.COLOR_SELECTED if self.isSelected() else self.COLOR_NORMAL
        self._apply_style(color)
        super().hoverLeaveEvent(event)

    # ---------- POHYB → CALLBACK ----------

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            if self._on_moved:
                self._on_moved(self)
        return super().itemChange(change, value)

    # ---------- HELPERS ----------

    def scene_pos(self) -> QPointF:
        """Skratka — vráti pozíciu v súradniciach scény."""
        return self.scenePos()
