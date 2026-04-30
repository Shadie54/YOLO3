from PyQt6.QtWidgets import QGraphicsView, QGraphicsScene
from PyQt6.QtGui import QPainter, QImage, QBrush, QColor
from PyQt6.QtCore import Qt, QRectF, pyqtSignal, QPointF


class ImageView(QGraphicsView):
    """
    Hlavný canvas aplikácie.

    Zodpovednosť:
    - zobrazenie obrázka
    - zoom kolieskom
    - smerovanie mouse/key eventov na ToolManager
    - render do QImage pre uloženie

    NIE JE zodpovedný za:
    - undo/redo (to je UndoStack)
    - logiku nástrojov (to je ToolManager)
    """
    mouse_moved = pyqtSignal(QPointF)

    def __init__(self):
        super().__init__()
        self.scene = QGraphicsScene()
        self.setScene(self.scene)

        self.pixmap_item = None
        self.tool_manager = None
        self.drawing = False

        self.setRenderHints(
            QPainter.RenderHint.Antialiasing |
            QPainter.RenderHint.SmoothPixmapTransform # type: ignore[arg-type]
        )
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setDragMode(self.DragMode.ScrollHandDrag)

        # Bez scrollbarov — čistejší vzhľad
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        # Mouse tracking
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)

    # =====================
    # IMAGE
    # =====================

    def set_image(self, cv_img):
        from utils.image_utils import cv2_to_qpixmap

        # Najprv uprac nástroje a undo — pred scene.clear()
        if self.tool_manager:
            self.tool_manager.undo_stack.clear()
            self.tool_manager.reset()

        self.scene.clear()
        self.scene.setBackgroundBrush(QBrush(QColor(60, 60, 60)))

        pixmap = cv2_to_qpixmap(cv_img)
        self.pixmap_item = self.scene.addPixmap(pixmap)
        self.pixmap_item.setZValue(-1)
        self.scene.setSceneRect(QRectF(pixmap.rect()))
        self.fit_image()

    def fit_image(self):
        if self.pixmap_item:
            self.resetTransform()
            self.fitInView(self.pixmap_item, Qt.AspectRatioMode.KeepAspectRatio)

    # =====================
    # RENDER PRE ULOŽENIE
    # =====================

    def render_to_image(self) -> QImage | None:
        """
        Renderuje PRESNE oblasť pixmap_item — nie celú scénu.
        Opravuje bug z YOLO2 kde sa ukladal prázdny priestor vľavo/hore.
        YoloBox-y sú pred renderom skryté.
        """
        if not self.pixmap_item:
            return None

        from items.yolo_box import YoloBox

        # Skry YOLO boxy
        hidden = []
        for item in self.scene.items():
            if isinstance(item, YoloBox):
                item.setVisible(False)
                hidden.append(item)

        # Render len na oblasť pixmap_item
        rect = self.pixmap_item.boundingRect()
        img = QImage(
            int(rect.width()), int(rect.height()),
            QImage.Format.Format_RGB32
        )
        img.fill(Qt.GlobalColor.white)

        painter = QPainter(img)
        self.scene.render(
            painter,
            target=QRectF(img.rect()),
            source=rect
        )
        painter.end()

        # Obnov YOLO boxy
        for item in hidden:
            item.setVisible(True)

        return img

    # =====================
    # ZOOM
    # =====================

    def wheelEvent(self, event):
        if not self.pixmap_item:
            return
        factor = 1.15 if event.angleDelta().y() > 0 else 0.87
        self.scale(factor, factor)
        # Aktualizuj zoom v status bare
        scene_pos = self.mapToScene(event.position().toPoint())
        self.mouse_moved.emit(scene_pos)

    # =====================
    # MOUSE TRACKING
    # =====================

    def showEvent(self, event):
        super().showEvent(event)
        self.viewport().setMouseTracking(True)

    # =====================
    # EVENT ROUTING
    # =====================

    def mousePressEvent(self, event):
        if self.tool_manager:
            self.tool_manager.mousePressEvent(event)
        super().mousePressEvent(event)
        scene_pos = self.mapToScene(event.position().toPoint())
        self.mouse_moved.emit(scene_pos)

    def mouseMoveEvent(self, event):
        print("[view] move")
        super().mouseMoveEvent(event)  # ← presuň na začiatok
        if self.tool_manager:
            self.tool_manager.mouseMoveEvent(event)
        scene_pos = self.mapToScene(event.position().toPoint())
        self.mouse_moved.emit(scene_pos)

    def mouseReleaseEvent(self, event):
        if self.tool_manager:
            self.tool_manager.mouseReleaseEvent(event)
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if self.tool_manager:
            self.tool_manager.mouseDoubleClickEvent(event)
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event):
        if self.tool_manager:
            self.tool_manager.keyPressEvent(event)
        super().keyPressEvent(event)
