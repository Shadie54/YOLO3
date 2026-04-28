from __future__ import annotations
from typing import TYPE_CHECKING

from PyQt6.QtGui import QPainterPath
from PyQt6.QtCore import Qt

from tools.base import BaseTool
from items.aa_path_item import AAPathItem

if TYPE_CHECKING:
    from core.tool_manager import ToolManager


class PencilTool(BaseTool):
    """Kreslenie voľnou rukou čiernou farbou."""

    def mousePress(self, tm, event):
        scene_pos = tm.view.mapToScene(event.position().toPoint())
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if not tm.view.pixmap_item:
            return

        scene_pos = tm.view.mapToScene(event.position().toPoint())
        tm.view.drawing = True
        tm.last_pos = scene_pos  # uložíme pozíciu
        tm.current_path_item = None  # item vytvoríme až pri prvom pohybe
        self._update_cursor_circle(tm)

    def mouseMove(self, tm, event):
        if not getattr(tm.view, "drawing", False):
            return

        scene_pos = tm.view.mapToScene(event.position().toPoint())

        if tm.current_path_item is None:
            path = QPainterPath()
            path.moveTo(tm.last_pos)
            tm.current_path_item = AAPathItem(use_aa=tm.antialiasing)
            tm.current_path_item.setZValue(1)
            tm.current_path_item.setPen(self.build_pen(tm))
            tm.current_path_item.setPath(path)
            tm.view.scene.addItem(tm.current_path_item)

        path = tm.current_path_item.path()
        path.moveTo(tm.last_pos)
        path.lineTo(scene_pos)
        tm.current_path_item.setPath(path)
        tm.last_pos = scene_pos
        self._update_cursor_circle(tm)

    def mouseRelease(self, tm, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        if not getattr(tm.view, "drawing", False):
            return
        if tm.current_path_item:
            tm.add_to_undo(tm.current_path_item)
            tm.current_path_item = None
        tm.view.drawing = False
        self._hide_cursor_circle(tm)

    def on_deactivate(self, tm):
        self._hide_cursor_circle(tm)
