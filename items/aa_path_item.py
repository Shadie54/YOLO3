from PyQt6.QtWidgets import QGraphicsPathItem
from PyQt6.QtGui import QPainter, QPainterPath, QPen


class AAPathItem(QGraphicsPathItem):
    """
    QGraphicsPathItem s voliteľným antialiasingom.
    Používajú ho všetky kresliace nástroje.
    """

    def __init__(self, path: QPainterPath = None, pen: QPen = None, use_aa: bool = True):
        super().__init__()  # ← bez path argumentu
        self.use_aa = use_aa
        if path:
            self.setPath(path)
        if pen:
            self.setPen(pen)

    def set_antialiasing(self, value: bool):
        self.use_aa = value
        self.update()

    def paint(self, painter: QPainter, option, widget=None):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, self.use_aa)
        super().paint(painter, option, widget)
        painter.restore()
