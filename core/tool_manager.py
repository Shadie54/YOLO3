from __future__ import annotations
from typing import TYPE_CHECKING, Optional
from PyQt6.QtCore import QObject, pyqtSignal, Qt
from PyQt6.QtWidgets import QGraphicsItem

if TYPE_CHECKING:
    from gui.image_view import ImageView
    from core.undo_stack import UndoStack



class ToolManager(QObject):
    """
    Centrálny dispatcher nástrojov.

    Zodpovednosť:
    - eviduje aktívny nástroj
    - smeruje mouse/key eventy na aktívny nástroj
    - drží zdieľaný stav kreslenia (brush_size, antialiasing, dash...)
    - NIE JE zodpovedný za GUI (žiadne importy widgetov)
    """

    # Signál — GUI sa prihlási a aktualizuje highlight tlačidiel
    tool_changed = pyqtSignal(str)  # názov nového nástroja alebo "" pre MOUSE

    def __init__(
        self,
        view: "ImageView",
        undo_stack: "UndoStack",
        log_callback=None,
    ):
        super().__init__()
        self.view = view
        self.undo_stack = undo_stack
        self.log_callback = log_callback

        # --- Aktívny nástroj ---
        self._current_tool_name: Optional[str] = None
        self._current_tool_obj = None

        # --- Zdieľaný stav kreslenia ---
        self.brush_size: int = 2
        self.antialiasing: bool = True
        self.dash_segment: int = 10
        self.dash_gap: int = 5

        # --- Stav pre pencil/eraser (freehand) ---
        self.current_path_item = None
        self.last_pos = None

        # --- Stav pre poly nástroje ---
        self.current_poly_points: list = []
        self.preview_lines: list = []

        # --- Inštancie nástrojov (lazy init) ---
        self._tools: dict = {}
        self._init_tools()

        # --- Bezier- veľkosť bodiek pri kreslení ---
        self.bezier_radius: int = 3

    # =====================
    # INIT TOOLS
    # =====================
    @property
    def tools(self) -> dict:
        return self._tools

    def _init_tools(self):
        """Vytvorí inštancie všetkých nástrojov."""
        from tools.pencil import PencilTool
        from tools.eraser import EraserTool
        from tools.line import LineTool
        from tools.polyline import PolylineTool
        from tools.polyline_dashed import PolylineDashedTool
        from tools.polycurve import PolycurveTool
        from tools.text import TextTool
        from tools.select import SelectTool

        self._tools = {
            "PENCIL":          PencilTool(),
            "ERASER":          EraserTool(),
            "LINE":            LineTool(),
            "POLYLINE":        PolylineTool(),
            "POLYLINE_DASHED": PolylineDashedTool(),
            "POLYCURVE":       PolycurveTool(),
            "TEXT":            TextTool(self),
            "SELECT":          SelectTool(self),
        }

    # =====================
    # TOOL SWITCHING
    # =====================

    @property
    def current_tool(self) -> Optional[str]:
        return self._current_tool_name

    @property
    def current_tool_obj(self):
        return self._current_tool_obj

    def set_tool(self, tool_name: Optional[str]):
        if self._current_tool_obj and hasattr(self._current_tool_obj, "on_deactivate"):
            self._current_tool_obj.on_deactivate(self)
        self._clear_preview()

        self._current_tool_name = tool_name
        self._current_tool_obj = self._tools.get(tool_name) if tool_name else None

        if tool_name is None:
            self.view.setDragMode(self.view.DragMode.ScrollHandDrag)
            self.view.viewport().setCursor(Qt.CursorShape.ArrowCursor)
        else:
            self.view.setDragMode(self.view.DragMode.NoDrag)
            self.view.viewport().setCursor(Qt.CursorShape.CrossCursor)

        # Aktivuj nový nástroj
        if self._current_tool_obj and hasattr(self._current_tool_obj, "on_activate"):
            self._current_tool_obj.on_activate(self)

        self.tool_changed.emit(tool_name or "")
        self.log(f"[Tool] {tool_name or 'MOUSE'}")

    def reset(self):
        if self._current_tool_obj and hasattr(self._current_tool_obj, "on_deactivate"):
            self._current_tool_obj.on_deactivate(self)
        self._clear_preview()

    # =====================
    # EVENT ROUTING
    # =====================

    def mousePressEvent(self, event):
        if self._current_tool_obj:
            self._current_tool_obj.mousePress(self, event)

    def mouseMoveEvent(self, event):
        if self._current_tool_obj:
            self._current_tool_obj.mouseMove(self, event)

    def mouseReleaseEvent(self, event):
        if self._current_tool_obj:
            self._current_tool_obj.mouseRelease(self, event)

    def mouseDoubleClickEvent(self, event):
        """Dvojklik — napr. editovanie finalizovanej krivky."""
        if self._current_tool_obj and hasattr(self._current_tool_obj, "mouseDoubleClick"):
            self._current_tool_obj.mouseDoubleClick(self, event)

    def keyPressEvent(self, event):
        if self._current_tool_obj and hasattr(self._current_tool_obj, "keyPress"):
            self._current_tool_obj.keyPress(self, event)

    # =====================
    # SHARED HELPERS
    # =====================

    def add_to_undo(self, item: QGraphicsItem):
        """Skratka — nástroje volajú toto namiesto priameho prístupu na undo_stack."""
        if item:
            self.undo_stack.push(item)

    def create_standard_path(self, points):
        """Vytvorí QPainterPath zo zoznamu bodov (BezierPoint alebo TempPoint)."""
        from PyQt6.QtGui import QPainterPath
        if not points:
            return None
        path = QPainterPath(points[0].pos())
        for pt in points[1:]:
            path.lineTo(pt.pos())
        return path

    def set_antialiasing(self, value: bool):
        self.antialiasing = value

    def log(self, msg: str):
        if self.log_callback:
            self.log_callback(msg)

    # =====================
    # PREVIEW MANAGEMENT
    # =====================

    def _clear_preview(self):
        for pt in self.current_poly_points:
            try:
                if pt.scene():
                    self.view.scene.removeItem(pt)
            except RuntimeError:
                pass
        for line in self.preview_lines:
            try:
                if line.scene():
                    self.view.scene.removeItem(line)
            except RuntimeError:
                pass
        self.current_poly_points.clear()
        self.preview_lines.clear()

    def update_preview(self, item):
        """
        Nahradí aktuálny preview novou položkou.
        Volajú nástroje pri každom pohybe myši.
        """
        for line in self.preview_lines:
            if line.scene():
                self.view.scene.removeItem(line)
        self.preview_lines.clear()

        if item:
            self.view.scene.addItem(item)
            self.preview_lines.append(item)