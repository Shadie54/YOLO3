from __future__ import annotations
import math
from typing import TYPE_CHECKING

from PyQt6.QtWidgets import QGraphicsTextItem, QGraphicsItem
from PyQt6.QtGui import QFont, QColor, QCursor, QPixmap, QPen
from PyQt6.QtCore import Qt
from pathlib import Path

from tools.base import BaseTool

if TYPE_CHECKING:
    from core.tool_manager import ToolManager


# =====================
# TEXT ITEM
# =====================

class TextItem(QGraphicsTextItem):
    """
    Presúvateľný, editovateľný textový objekt.
    Shift + drag = rotácia okolo stredu.
    """

    MARGIN = 8  # px od okraja pre rotačný mód

    def __init__(self, text: str = "Sem píš text", font: QFont = None, color: QColor = None):
        super().__init__(text)

        self.setFont(font or QFont("Arial", 25))
        self.setDefaultTextColor(color or QColor("black"))

        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable |
            QGraphicsItem.GraphicsItemFlag.ItemIsSelectable | # type: ignore[arg-type]
            QGraphicsItem.GraphicsItemFlag.ItemIsFocusable
        )
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
        self.setAcceptHoverEvents(True)

        # Rotácia
        self._rotating = False
        self._start_angle = 0.0
        self._start_rotation = 0.0

        # Rotate kurzor — načítame bezpečne
        self._rotate_cursor = self._load_rotate_cursor()
        self._update_origin()

    # ---------- SETUP ----------

    def _load_rotate_cursor(self) -> QCursor:
        base = Path(__file__).resolve().parent.parent
        icon = base / "assets" / "icons" / "rotate.png"
        if icon.exists():
            px = QPixmap(str(icon)).scaled(24, 24)
            return QCursor(px, 12, 12)
        return QCursor(Qt.CursorShape.CrossCursor)

    def _update_origin(self):
        self.setTransformOriginPoint(self.boundingRect().center())

    def _is_near_edge(self, pos) -> bool:
        r = self.boundingRect()
        m = self.MARGIN
        return (
            abs(pos.x() - r.left())   < m or
            abs(pos.x() - r.right())  < m or
            abs(pos.y() - r.top())    < m or
            abs(pos.y() - r.bottom()) < m
        )

    # ---------- HOVER ----------

    def hoverMoveEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.setCursor(self._rotate_cursor)
        elif self._is_near_edge(event.pos()):
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        else:
            self.setCursor(Qt.CursorShape.IBeamCursor)
        super().hoverMoveEvent(event)

    # ---------- MOUSE ----------

    def mousePressEvent(self, event):
        self._update_origin()
        if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self._rotating = True
            center = self.mapToScene(self.transformOriginPoint())
            mouse = event.scenePos()
            self._start_angle = math.degrees(
                math.atan2(mouse.y() - center.y(), mouse.x() - center.x())
            )
            self._start_rotation = self.rotation()
            self.setCursor(self._rotate_cursor)
            event.accept()
            return

        if self._is_near_edge(event.pos()):
            self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
            self.setSelected(True)
            super().mousePressEvent(event)  # ← zavolaj super pre presúvanie
            return

        # Klik dovnútra = aktivuj písanie
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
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

    def focusOutEvent(self, event):
        self._update_origin()
        super().focusOutEvent(event)

    # ---------- PAINT ----------

    def paint(self, painter, option, widget=None):
        super().paint(painter, option, widget)
        if self.isSelected():
            pen = QPen(QColor(0, 120, 255), 1, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.drawRect(self.boundingRect())

    # ---------- KEY ----------

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Shift:
            self.setCursor(self._rotate_cursor)
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        if event.key() == Qt.Key.Key_Shift:
            view = self.scene().views()[0] if self.scene() else None
            if view:
                mouse_local = self.mapFromScene(
                    view.mapToScene(view.mapFromGlobal(QCursor.pos()))
                )
                if self._is_near_edge(mouse_local):
                    self.setCursor(Qt.CursorShape.SizeAllCursor)
                else:
                    self.setCursor(Qt.CursorShape.IBeamCursor)
        super().keyReleaseEvent(event)


# =====================
# TEXT TOOL
# =====================

class TextTool(BaseTool):
    """
    Nástroj pre vkladanie a editovanie textu.
    Klik na prázdne miesto = nový TextItem.
    Klik na existujúci TextItem = editovanie.
    """

    def __init__(self, tm: "ToolManager"):
        self._tm = tm
        self.active_item: TextItem | None = None

    def mousePress(self, tm, event):
        scene = tm.view.scene
        scene_pos = tm.view.mapToScene(event.position().toPoint())

        # Klik na existujúci TextItem
        for item in scene.items(scene_pos):
            if isinstance(item, TextItem):
                self.active_item = item
                item.setSelected(True)
                if item._is_near_edge(item.mapFromScene(scene_pos)):
                    item.setTextInteractionFlags(
                        Qt.TextInteractionFlag.NoTextInteraction
                    )
                else:
                    item.setTextInteractionFlags(
                        Qt.TextInteractionFlag.TextEditorInteraction
                    )
                    item.setFocus(Qt.FocusReason.MouseFocusReason)
                return

        # Uzavri aktívny textbox ak existuje
        if self.active_item and self.active_item.scene():
            self.active_item.clearFocus()
            self.active_item.setTextInteractionFlags(
                Qt.TextInteractionFlag.NoTextInteraction
            )
            self.active_item.setSelected(False)
            self.active_item = None
            return  # ← prvý klik mimo len uzavrie, NEtvori nový

        # Druhý klik na prázdne miesto = nový textbox, len ľavé tlačidlo
        if event.button() != Qt.MouseButton.LeftButton:
            return

        item = TextItem()
        item.setPos(scene_pos)
        scene.addItem(item)
        item.setTextInteractionFlags(Qt.TextInteractionFlag.TextEditorInteraction)
        item.setSelected(True)
        item.setFocus(Qt.FocusReason.MouseFocusReason)
        tm.add_to_undo(item)
        self.active_item = item

    def mouseMove(self, tm: "ToolManager", event):
        pass

    def mouseRelease(self, tm: "ToolManager", event):
        pass

    def on_deactivate(self, tm):
        if self.active_item:
            try:
                if self.active_item.scene():
                    self.active_item.clearFocus()
                    self.active_item.setTextInteractionFlags(
                        Qt.TextInteractionFlag.NoTextInteraction
                    )
            except RuntimeError:
                pass
        self.active_item = None

    # ---------- FONT PANEL ----------

    def _sync_panel(self, tm: "ToolManager"):
        """Synchronizuje font panel s aktuálnym TextItem."""
        panel = getattr(tm.view.window(), "text_panel", None)
        if not panel or not self.active_item:
            return
        f = self.active_item.font()
        if hasattr(panel, "font_box"):
            panel.font_box.blockSignals(True)
            panel.font_box.setCurrentFont(f)
            panel.font_box.blockSignals(False)
        if hasattr(panel, "size_box"):
            panel.size_box.blockSignals(True)
            panel.size_box.setValue(f.pointSize())
            panel.size_box.blockSignals(False)

    def set_font_family(self, family: str):
        if self.active_item:
            f = self.active_item.font()
            f.setFamily(family)
            self.active_item.setFont(f)

    def set_font_size(self, size: int):
        if self.active_item:
            f = self.active_item.font()
            f.setPointSize(size)
            self.active_item.setFont(f)

    def set_bold(self, val: bool):
        if self.active_item:
            f = self.active_item.font()
            f.setBold(val)
            self.active_item.setFont(f)

    def set_italic(self, val: bool):
        if self.active_item:
            f = self.active_item.font()
            f.setItalic(val)
            self.active_item.setFont(f)

    def set_color(self, color: QColor):
        if self.active_item:
            self.active_item.setDefaultTextColor(color)
