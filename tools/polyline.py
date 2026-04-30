from __future__ import annotations
from typing import TYPE_CHECKING

from PyQt6.QtGui import QPainterPath
from PyQt6.QtCore import Qt, QPointF

from tools.base import BaseTool
from items.aa_path_item import AAPathItem
from items.bezier_point import BezierPoint

if TYPE_CHECKING:
    from core.tool_manager import ToolManager


class TempPoint:
    def __init__(self, pos: QPointF):
        self._pos = pos

    def pos(self) -> QPointF:
        return self._pos


class PolylineTool(BaseTool):
    """
    Lomená čiara cez ľubovoľný počet bodov.

    Workflow:
    - Ľavý klik = pridaj bod
    - Pravý klik = zmaž posledný bod
    - Enter = finalizuj
    - Escape = zruš
    - Body sú presúvateľné pred finalizáciou
    """

    def mousePress(self, tm: "ToolManager", event):
        if not tm.view.pixmap_item:
            return

        scene_pos = tm.view.mapToScene(event.position().toPoint())

        if event.button() == Qt.MouseButton.RightButton:
            self._remove_last_point(tm)
            return

        if event.button() != Qt.MouseButton.LeftButton:
            return

        for item in tm.view.scene.items(scene_pos):
            if isinstance(item, BezierPoint):
                return

        point = BezierPoint(
            scene_pos.x(), scene_pos.y(),
            on_moved=lambda _: self._update_preview(tm),
            radius=tm.bezier_radius  # ← pridaj
        )
        tm.view.scene.addItem(point)
        tm.current_poly_points.append(point)
        self._update_preview(tm)

    def mouseMove(self, tm: "ToolManager", event):
        if not tm.current_poly_points:
            return
        scene_pos = tm.view.mapToScene(event.position().toPoint())
        temp = tm.current_poly_points + [TempPoint(scene_pos)]
        path = tm.create_standard_path(temp)
        if path:
            tm.update_preview(self._make_item(tm, path))

    def mouseRelease(self, tm: "ToolManager", event):
        pass

    def keyPress(self, tm: "ToolManager", event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._finalize(tm)
        elif event.key() == Qt.Key.Key_Escape:
            self._cancel(tm)

    def on_deactivate(self, tm: "ToolManager"):
        self._cancel(tm)

    # ---------- INTERNALS ----------

    def _update_preview(self, tm: "ToolManager"):
        if len(tm.current_poly_points) < 2:
            return
        path = tm.create_standard_path(tm.current_poly_points)
        if path:
            tm.update_preview(self._make_item(tm, path))

    def _finalize(self, tm: "ToolManager"):
        if len(tm.current_poly_points) < 2:
            self._cancel(tm)
            return

        path = tm.create_standard_path(tm.current_poly_points)
        item = self._make_item(tm, path)
        tm.view.scene.addItem(item)
        tm.add_to_undo(item)

        self._cleanup_points(tm)
        tm.log("[Polyline] finalizovaná")

    def _cancel(self, tm: "ToolManager"):
        self._cleanup_points(tm)

    def _remove_last_point(self, tm: "ToolManager"):
        if not tm.current_poly_points:
            return
        pt = tm.current_poly_points.pop()
        if pt.scene():
            tm.view.scene.removeItem(pt)
        self._update_preview(tm)

    def _cleanup_points(self, tm):
        for pt in tm.current_poly_points:
            try:
                if pt.scene():
                    tm.view.scene.removeItem(pt)
            except RuntimeError:
                pass
        tm.current_poly_points.clear()
        for line in tm.preview_lines:
            try:
                if line.scene():
                    tm.view.scene.removeItem(line)
            except RuntimeError:
                pass
        tm.preview_lines.clear()

    def _make_item(self, tm: "ToolManager", path: QPainterPath) -> AAPathItem:
        item = AAPathItem(path, pen=self.build_pen(tm), use_aa=tm.antialiasing)
        item.setZValue(1)
        return item
