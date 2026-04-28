from __future__ import annotations
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from PyQt6.QtWidgets import QGraphicsEllipseItem
from PyQt6.QtGui import QPen, QCursor, QBrush, QColor
from PyQt6.QtCore import Qt

if TYPE_CHECKING:
    from core.tool_manager import ToolManager


class BaseTool(ABC):
    """
    Abstraktná základná trieda pre všetky nástroje.

    Každý nástroj dostáva ToolManager (tm) ako prvý argument
    každej metódy — žiadne vlastné referencie na view/scene.
    """

    # =====================
    # ABSTRACT INTERFACE
    # =====================

    @abstractmethod
    def mousePress(self, tm: "ToolManager", event): ...

    @abstractmethod
    def mouseMove(self, tm: "ToolManager", event): ...

    @abstractmethod
    def mouseRelease(self, tm: "ToolManager", event): ...

    def keyPress(self, tm: "ToolManager", event):
        """Voliteľné — implementujú len nástroje ktoré potrebujú klávesnicu."""
        pass

    def mouseDoubleClick(self, tm: "ToolManager", event):
        """Voliteľné — pre editovanie finalizovaných objektov."""
        pass

    def on_activate(self, tm):
        """Volá sa pri aktivácii nástroja."""
        pass

    def on_deactivate(self, tm: "ToolManager"):
        """
        Volá sa keď sa prepne iný nástroj.
        Nástroj uprace po sebe (preview, body...).
        """
        pass

    # =====================
    # SHARED: CURSOR CIRCLE
    # Zdieľaná logika pre pencil + eraser — v YOLO2 bola duplikovaná
    # =====================

    def _update_cursor_circle(self, tm: "ToolManager"):
        """
        Kruhový indikátor veľkosti brush-u pod kurzorom.
        Vytvára sa raz, potom sa len presúva.
        """
        view = tm.view

        # Vytvor ak ešte neexistuje
        if not hasattr(tm, "_cursor_circle") or tm._cursor_circle is None:
            tm._cursor_circle = self._create_cursor_circle(view)

        # Bezpečná kontrola či item stále patrí do scény
        try:
            tm._cursor_circle.scene()
        except RuntimeError:
            tm._cursor_circle = self._create_cursor_circle(view)

        # Aktualizuj pozíciu a veľkosť
        pos = view.mapToScene(view.mapFromGlobal(QCursor.pos()))
        r = tm.brush_size / 2
        tm._cursor_circle.setRect(pos.x() - r, pos.y() - r, tm.brush_size, tm.brush_size)
        tm._cursor_circle.setVisible(True)

    def _hide_cursor_circle(self, tm: "ToolManager"):
        if hasattr(tm, "_cursor_circle") and tm._cursor_circle:
            try:
                tm._cursor_circle.setVisible(False)
            except RuntimeError:
                pass

    @staticmethod
    def _create_cursor_circle(view) -> QGraphicsEllipseItem:
        circle = QGraphicsEllipseItem()
        circle.setZValue(9999)
        pen = QPen(Qt.GlobalColor.black, 0.5)
        pen.setCosmetic(True)   # hrúbka 0.5px bez ohľadu na zoom
        circle.setPen(pen)
        circle.setBrush(QBrush(Qt.BrushStyle.NoBrush))
        view.scene.addItem(circle)
        return circle

    # =====================
    # SHARED: PEN BUILDER
    # =====================

    @staticmethod
    def build_pen(tm: "ToolManager", color=Qt.GlobalColor.black) -> QPen:
        """Vytvorí štandardné pero podľa aktuálnych nastavení tm."""
        pen = QPen(QColor(color), tm.brush_size)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        return pen
