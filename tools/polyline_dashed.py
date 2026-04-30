from __future__ import annotations
from typing import TYPE_CHECKING

from PyQt6.QtWidgets import QGraphicsPathItem
from PyQt6.QtGui import QPainterPath, QPen, QColor
from PyQt6.QtCore import Qt, QPointF

from tools.base import BaseTool
from items.bezier_point import BezierPoint

if TYPE_CHECKING:
    from core.tool_manager import ToolManager


class TempPoint:
    def __init__(self, pos: QPointF):
        self._pos = pos

    def pos(self) -> QPointF:
        return self._pos


class PolylineDashedTool(BaseTool):
    """
    Prerušovaná lomená čiara.
    Dash segment a gap sú konfigurovateľné cez DashPanel v GUI.

    Workflow: rovnaký ako PolylineTool.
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
            tm.update_preview(self._make_dashed_item(tm, path))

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
            tm.update_preview(self._make_dashed_item(tm, path))

    def _finalize(self, tm: "ToolManager"):
        if len(tm.current_poly_points) < 2:
            self._cancel(tm)
            return

        path = tm.create_standard_path(tm.current_poly_points)
        item = self._make_dashed_item(tm, path)
        tm.view.scene.addItem(item)
        tm.add_to_undo(item)

        self._cleanup_points(tm)
        tm.log("[PolylineDashed] finalizovaná")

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

    def _make_dashed_item(self, tm: "ToolManager", path: QPainterPath) -> QGraphicsPathItem:
        """
        Ručne generovaný dash pattern — nezávislý od zoom úrovne.
        dash_segment a dash_gap sú z tm (nastavuje ich DashPanel).
        """
        dashed_path = QPainterPath()
        dash_len = tm.dash_segment
        gap_len  = tm.dash_gap

        for i in range(1, path.elementCount()):
            p1 = path.elementAt(i - 1)
            p2 = path.elementAt(i)

            dx = p2.x - p1.x
            dy = p2.y - p1.y
            dist = (dx ** 2 + dy ** 2) ** 0.5
            if dist == 0:
                continue

            ux, uy = dx / dist, dy / dist
            drawn = 0.0

            while drawn < dist:
                seg = min(dash_len, dist - drawn)
                sx = p1.x + ux * drawn
                sy = p1.y + uy * drawn
                ex = sx + ux * seg
                ey = sy + uy * seg
                dashed_path.moveTo(sx, sy)
                dashed_path.lineTo(ex, ey)
                drawn += seg + gap_len

        item = QGraphicsPathItem()
        pen = self.build_pen(tm)
        item.setZValue(1)
        item.setPen(pen)
        item.setPath(dashed_path)
        return item
