from __future__ import annotations
import math
from enum import Enum, auto
from typing import TYPE_CHECKING

from PyQt6.QtWidgets import (
    QGraphicsPixmapItem, QGraphicsPolygonItem,
    QGraphicsRectItem, QGraphicsItem
)
from PyQt6.QtGui import (
    QPen, QColor, QBrush, QCursor, QPixmap,
    QPolygonF, QPainter, QImage, QRegion
)
from PyQt6.QtCore import Qt, QRectF, QPointF, QRect
from pathlib import Path

from tools.base import BaseTool

if TYPE_CHECKING:
    from core.tool_manager import ToolManager


class SelectMode(Enum):
    RECT     = auto()   # obdĺžnikový výber
    LASSO    = auto()   # klasické laso — voľný ťah
    POLYGON  = auto()   # polygonálne laso — klikanie bodov
    MAGIC_WAND = auto() # magic wand - výber rovnakých pixelov


# =====================
# SELECTION ITEM
# =====================

class SelectionItem(QGraphicsPixmapItem):
    """Vystrihnutá kópia oblasti — presúvateľná a rotovateľná."""

    MARGIN = 8

    def __init__(self, pixmap: QPixmap):
        super().__init__(pixmap)
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable |
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable  # type: ignore[arg-type]
        )
        self.setAcceptHoverEvents(True)
        self._rotating = False
        self._start_angle = 0.0
        self._start_rotation = 0.0
        self._rotate_cursor = self._load_rotate_cursor()
        self.setTransformOriginPoint(self.boundingRect().center())

    def _load_rotate_cursor(self) -> QCursor:
        base = Path(__file__).resolve().parent.parent
        icon = base / "assets" / "icons" / "rotate.png"
        if icon.exists():
            px = QPixmap(str(icon)).scaled(24, 24)
            return QCursor(px, 12, 12)
        return QCursor(Qt.CursorShape.CrossCursor)

    def hoverMoveEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.setCursor(self._rotate_cursor)
        else:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        super().hoverMoveEvent(event)

    def mousePressEvent(self, event):
        self.setTransformOriginPoint(self.boundingRect().center())
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self._rotating = True
            center = self.mapToScene(self.transformOriginPoint())
            mouse = event.scenePos()
            self._start_angle = math.degrees(
                math.atan2(mouse.y() - center.y(), mouse.x() - center.x())
            )
            self._start_rotation = self.rotation()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._rotating:
            center = self.mapToScene(self.transformOriginPoint())
            mouse = event.scenePos()
            angle = math.degrees(
                math.atan2(mouse.y() - center.y(), mouse.x() - center.x())
            )
            self.setRotation(self._start_rotation + (angle - self._start_angle))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._rotating = False
        super().mouseReleaseEvent(event)


# =====================
# SELECT TOOL
# =====================

class SelectTool(BaseTool):
    """
    Tri režimy výberu prepínané cez QMenu v toolbare.

    RECT:    Ťah myšou — obdĺžnikový výber
    LASSO:   Ťah myšou — voľný tvar
    POLYGON: Klikanie bodov — Enter/dvojklik uzavrie, pravý klik = zmaž posledný bod
    """

    _PEN = QPen(QColor(0, 120, 215), 0.5, Qt.PenStyle.CustomDashLine)
    _PEN.setDashPattern([3, 3])  # 3px čiarka, 3px medzera
    _PEN.setCosmetic(True)  # hrúbka nezávisí od zoomu
    _BRUSH = QBrush(QColor(0, 120, 215, 30))

    def __init__(self, tm: "ToolManager"):
        self.mode: SelectMode = SelectMode.LASSO

        # RECT stav
        self._rect_origin: QPointF | None = None
        self._rect_item: QGraphicsRectItem | None = None

        # LASSO stav
        self._lasso_points: list[QPointF] = []
        self._lasso_item: QGraphicsPolygonItem | None = None
        self._lasso_drawing: bool = False

        # POLYGON stav
        self._poly_points: list[QPointF] = []
        self._poly_item: QGraphicsPolygonItem | None = None

        # Multiselect stav pre magic wand
        self._wand_mask = None  # akumulovaná maska (numpy array)
        self._wand_bounds = None  # bounding box akumulovanej oblasti

    def set_mode(self, mode: SelectMode):
        self.mode = mode

    # =====================
    # EVENT ROUTER
    # =====================

    def mousePress(self, tm: "ToolManager", event):
        if not tm.view.pixmap_item:
            return

        if event.button() == Qt.MouseButton.RightButton:
            if self.mode == SelectMode.POLYGON:
                self._poly_remove_last(tm)
            return

        if event.button() != Qt.MouseButton.LeftButton:
            return

        # Ak klikáme na SelectionItem — nechaj ho spracovať
        pos = tm.view.mapToScene(event.position().toPoint())
        for item in tm.view.scene.items(pos):
            if isinstance(item, SelectionItem):
                return

        {
            SelectMode.RECT: self._rect_press,
            SelectMode.LASSO: self._lasso_press,
            SelectMode.POLYGON: self._poly_press,
            SelectMode.MAGIC_WAND: self._wand_press,  # ← pridaj
        }[self.mode](tm, pos)

    def mouseMove(self, tm: "ToolManager", event):
        pos = tm.view.mapToScene(event.position().toPoint())
        {
            SelectMode.RECT: self._rect_move,
            SelectMode.LASSO: self._lasso_move,
            SelectMode.POLYGON: self._poly_move,
            SelectMode.MAGIC_WAND: lambda tm, pos: None,  # ← nič nerobí
        }[self.mode](tm, pos)

    def mouseRelease(self, tm: "ToolManager", event):
        pos = tm.view.mapToScene(event.position().toPoint())
        if self.mode == SelectMode.RECT:
            self._rect_release(tm, pos)
        elif self.mode == SelectMode.LASSO:
            self._lasso_release(tm)
        # MAGIC_WAND a POLYGON — nič


    def mouseDoubleClick(self, tm: "ToolManager", event):
        if self.mode == SelectMode.POLYGON and len(self._poly_points) >= 3:
            self._finalize(tm, self._poly_points)
            self._poly_points = []

    def keyPress(self, tm, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self.mode == SelectMode.POLYGON and len(self._poly_points) >= 3:
                self._finalize(tm, self._poly_points)
                self._poly_points = []
            elif self.mode == SelectMode.MAGIC_WAND and self._wand_mask is not None:
                # Potrebujeme bgr — načítame znova
                import cv2, numpy as np
                pixmap = tm.view.pixmap_item.pixmap()
                img = pixmap.toImage()
                w, h = img.width(), img.height()
                ptr = img.bits()
                ptr.setsize(h * w * 4)
                arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, w, 4)).copy()
                bgr = cv2.cvtColor(arr, cv2.COLOR_BGRA2BGR)
                self._finalize_wand(tm, bgr, self._wand_mask, w, h)
                self._wand_mask = None
        elif event.key() == Qt.Key.Key_Escape:
            self._cancel_all(tm)

    def on_deactivate(self, tm: "ToolManager"):
        self._cancel_all(tm)

    # =====================
    # RECT
    # =====================

    def _rect_press(self, tm: "ToolManager", pos: QPointF):
        self._rect_origin = pos
        self._rect_item = QGraphicsRectItem(QRectF(pos, pos))
        self._rect_item.setPen(self._PEN)
        self._rect_item.setBrush(self._BRUSH)
        self._rect_item.setZValue(2000)
        tm.view.scene.addItem(self._rect_item)

    def _rect_move(self, tm: "ToolManager", pos: QPointF):
        if self._rect_item and self._rect_origin:
            self._rect_item.setRect(QRectF(self._rect_origin, pos).normalized())

    def _rect_release(self, tm: "ToolManager", pos: QPointF):
        if not self._rect_item or not self._rect_origin:
            return
        rect = QRectF(self._rect_origin, pos).normalized()
        self._cleanup_overlays(tm)
        if rect.width() > 4 and rect.height() > 4:
            self._finalize(tm, [
                rect.topLeft(), rect.topRight(),
                rect.bottomRight(), rect.bottomLeft(),
            ])

    # =====================
    # LASSO
    # =====================

    def _lasso_press(self, tm: "ToolManager", pos: QPointF):
        self._lasso_drawing = True
        self._lasso_points = [pos]

    def _lasso_move(self, tm: "ToolManager", pos: QPointF):
        if not self._lasso_drawing:
            return
        if self._lasso_points:
            last = self._lasso_points[-1]
            dx, dy = pos.x() - last.x(), pos.y() - last.y()
            if dx * dx + dy * dy < 9:   # menej ako 3px — redukcia bodov
                return
        self._lasso_points.append(pos)
        self._update_overlay(tm, self._lasso_points, "_lasso_item")

    def _lasso_release(self, tm: "ToolManager"):
        self._lasso_drawing = False
        points = self._lasso_points[:]
        self._lasso_points = []
        self._cleanup_overlays(tm)
        if len(points) >= 3:
            self._finalize(tm, points)

    # =====================
    # POLYGON
    # =====================

    def _poly_press(self, tm: "ToolManager", pos: QPointF):
        self._poly_points.append(pos)
        self._update_overlay(tm, self._poly_points, "_poly_item")

    def _poly_move(self, tm: "ToolManager", pos: QPointF):
        if not self._poly_points:
            return
        self._update_overlay(tm, self._poly_points + [pos], "_poly_item")

    def _poly_remove_last(self, tm: "ToolManager"):
        if self._poly_points:
            self._poly_points.pop()
        self._update_overlay(tm, self._poly_points, "_poly_item")

    # =====================
    # MAGIC WAND
    # =====================

    def _wand_press(self, tm: "ToolManager", pos: QPointF):
        import cv2
        import numpy as np

        pixmap = tm.view.pixmap_item.pixmap()
        img = pixmap.toImage()
        w, h = img.width(), img.height()
        ptr = img.bits()
        ptr.setsize(h * w * 4)
        arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, w, 4)).copy()
        bgr = cv2.cvtColor(arr, cv2.COLOR_BGRA2BGR)

        x, y = int(pos.x()), int(pos.y())
        if not (0 <= x < w and 0 <= y < h):
            return

        # Tolerancia z nastavení
        settings = getattr(tm.view.window(), "_settings", {})
        tolerance = settings.get("wand_tolerance", 10)  # ← z nastavení

        mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
        flags = (
                cv2.FLOODFILL_MASK_ONLY |
                cv2.FLOODFILL_FIXED_RANGE |
                (255 << 8)
        )
        cv2.floodFill(bgr, mask, (x, y), 0,
                      loDiff=(tolerance,) * 3,
                      upDiff=(tolerance,) * 3,
                      flags=flags)
        mask = mask[1:-1, 1:-1]

        from PyQt6.QtWidgets import QApplication
        shift_held = QApplication.keyboardModifiers() & Qt.KeyboardModifier.ShiftModifier

        if shift_held and self._wand_mask is not None:
            self._wand_mask = cv2.bitwise_or(self._wand_mask, mask)
        else:
            self._wand_mask = mask

        self._show_wand_overlay(tm, self._wand_mask, w, h)

        if not shift_held:
            self._finalize_wand(tm, bgr, self._wand_mask, w, h)
            self._wand_mask = None

    def _finalize_wand(self, tm, bgr, mask, w, h):
        import cv2
        import numpy as np

        coords = cv2.findNonZero(mask)
        if coords is None:
            return
        bx, by, bw, bh = cv2.boundingRect(coords)
        if bw < 2 or bh < 2:
            return

        roi_mask = mask[by:by + bh, bx:bx + bw]
        roi_bgr = bgr[by:by + bh, bx:bx + bw]
        rgba = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2BGRA)
        rgba[:, :, 3] = roi_mask

        from PyQt6.QtGui import QImage, QPixmap
        from PyQt6.QtCore import QPointF
        roi_h, roi_w = rgba.shape[:2]
        q_img = QImage(bytes(rgba.data), roi_w, roi_h, roi_w * 4,
                       QImage.Format.Format_ARGB32).copy()

        item = SelectionItem(QPixmap.fromImage(q_img))
        item.setPos(QPointF(bx, by))
        tm.view.scene.addItem(item)
        tm.add_to_undo(item)
        self._cleanup_overlays(tm)
        tm.log(f"[MagicWand] multiselect {roi_w}x{roi_h}px")

    # =====================
    # OVERLAY HELPER
    # =====================

    def _update_overlay(self, tm: "ToolManager", points: list[QPointF], attr: str):
        old = getattr(self, attr, None)
        if old is not None:
            try:
                if old.scene():
                    tm.view.scene.removeItem(old)
            except RuntimeError:
                pass
            setattr(self, attr, None)

        if len(points) < 2:
            return

        item = QGraphicsPolygonItem(QPolygonF(points))
        item.setPen(self._PEN)
        item.setBrush(self._BRUSH)
        item.setZValue(2000)
        tm.view.scene.addItem(item)
        setattr(self, attr, item)

    def _show_wand_overlay(self, tm, mask, w, h):
        import numpy as np
        import cv2
        from PyQt6.QtGui import QImage, QPixmap, QColor
        from PyQt6.QtWidgets import QGraphicsPixmapItem
        from PyQt6.QtCore import QTimer

        self._clear_wand_overlays(tm)
        if not np.any(mask):
            return

        settings = getattr(tm.view.window(), "_settings", {})
        animation = settings.get("wand_animation", "pulse")
        hex_color = settings.get("wand_color", "#0078d4")
        kernel_size = settings.get("wand_border_size", 4)
        c = QColor(hex_color)
        r, g, b = c.red(), c.green(), c.blue()

        kernel = cv2.getStructuringElement(
            cv2.MORPH_RECT, (kernel_size * 2 + 1, kernel_size * 2 + 1)
        )
        dilated = cv2.dilate(mask.astype(np.uint8), kernel)
        border = cv2.bitwise_and(dilated, cv2.bitwise_not(mask.astype(np.uint8)))

        item = QGraphicsPixmapItem()
        item.setZValue(2000)
        tm.view.scene.addItem(item)
        self._wand_overlays = [item]
        self._wand_anim_step = 0

        def _make_frame(alpha: int) -> QPixmap:
            overlay = np.zeros((h, w, 4), dtype=np.uint8)
            overlay[border > 0] = [r, g, b, alpha]  # ← používa r,g,b z nastavení
            qi = QImage(bytes(overlay.data), w, h, w * 4,
                        QImage.Format.Format_RGBA8888).copy()
            return QPixmap.fromImage(qi)

        item.setPixmap(_make_frame(220))

        if animation == "pulse":
            def _march():
                if not self._wand_overlays:
                    return
                try:
                    self._wand_anim_step = (self._wand_anim_step + 1) % 20
                    alpha = int(150 + 105 * abs(self._wand_anim_step - 10) / 10)
                    item.setPixmap(_make_frame(alpha))
                except RuntimeError:
                    self._stop_wand_timer()

        else:  # ants
            def _march():
                if not self._wand_overlays:
                    return
                try:
                    self._wand_anim_step = (self._wand_anim_step + 1) % 8
                    overlay = np.zeros((h, w, 4), dtype=np.uint8)
                    border_coords = np.argwhere(border > 0)
                    for y_coord, x_coord in border_coords:
                        if ((x_coord + y_coord + self._wand_anim_step * 2) % 8) < 4:
                            overlay[y_coord, x_coord] = [r, g, b, 230]
                        else:
                            overlay[y_coord, x_coord] = [255, 255, 255, 180]
                    qi = QImage(bytes(overlay.data), w, h, w * 4,
                                QImage.Format.Format_RGBA8888).copy()
                    item.setPixmap(QPixmap.fromImage(qi))
                except RuntimeError:
                    self._stop_wand_timer()

        self._wand_timer = QTimer()
        self._wand_timer.setInterval(80)
        self._wand_timer.timeout.connect(_march)
        self._wand_timer.start()

    def _stop_wand_timer(self):
        if hasattr(self, "_wand_timer") and self._wand_timer:
            self._wand_timer.stop()
            self._wand_timer = None

    def _clear_wand_overlays(self, tm):
        self._stop_wand_timer()
        for item in getattr(self, "_wand_overlays", []):
            try:
                if item.scene():
                    tm.view.scene.removeItem(item)
            except RuntimeError:
                pass
        self._wand_overlays = []

    # =====================
    # FINALIZÁCIA
    # =====================

    def _finalize(self, tm: "ToolManager", points: list[QPointF]):
        """Spoločná logika pre všetky tri režimy."""
        self._cleanup_overlays(tm)

        if not tm.view.pixmap_item or len(points) < 3:
            return

        polygon  = QPolygonF(points)
        bounding = polygon.boundingRect()
        src      = tm.view.pixmap_item.pixmap()
        src_rect = bounding.toRect().intersected(src.rect())

        if src_rect.isEmpty():
            return

        img = QImage(src_rect.size(), QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)

        local_poly = QPolygonF([
            QPointF(p.x() - src_rect.x(), p.y() - src_rect.y())
            for p in points
        ])

        painter = QPainter(img)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setClipRegion(QRegion(local_poly.toPolygon()))
        painter.drawPixmap(0, 0, src, src_rect.x(), src_rect.y(),
                           src_rect.width(), src_rect.height())
        painter.end()

        item = SelectionItem(QPixmap.fromImage(img))
        item.setPos(src_rect.topLeft().toPointF())
        tm.view.scene.addItem(item)
        tm.add_to_undo(item)
        tm.log(f"[Select] {self.mode.name} — kópia vytvorená")

    # =====================
    # CLEANUP
    # =====================

    def _cleanup_overlays(self, tm: "ToolManager"):
        for attr in ("_rect_item", "_lasso_item", "_poly_item"):
            item = getattr(self, attr, None)
            if item is not None:
                try:
                    if item.scene():
                        tm.view.scene.removeItem(item)
                except RuntimeError:
                    pass
                setattr(self, attr, None)
        self._rect_origin = None
        self._clear_wand_overlays(tm)

    def _cancel_all(self, tm):
        self._cleanup_overlays(tm)
        # Zmaž wand overlay
        if hasattr(self, "_wand_overlay") and self._wand_overlay and self._wand_overlay.scene():
            tm.view.scene.removeItem(self._wand_overlay)
            self._wand_overlay = None
        self._wand_mask = None
        self._lasso_points = []
        self._lasso_drawing = False
        self._poly_points = []
        #Zmaž overlay migic wandu
        self._clear_wand_overlays(tm)
        self._wand_mask = None
        self._wand_bounds = None