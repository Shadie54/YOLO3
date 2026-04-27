from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QSlider
)
from PyQt6.QtCore import Qt


class _SliderRow(QWidget):
    """Jeden riadok: popis + slider + hodnota."""

    def __init__(self, label: str, min_val: int, max_val: int, default: int):
        super().__init__()
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)

        lbl = QLabel(label)
        lbl.setFixedWidth(110)
        row.addWidget(lbl)

        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(min_val, max_val)
        self.slider.setValue(default)
        row.addWidget(self.slider, stretch=1)

        self.value_label = QLabel(str(default))
        self.value_label.setFixedWidth(30)
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value_label.setStyleSheet(
            "background: rgba(0,0,0,160); color: white; "
            "font-weight: bold; padding: 2px; border-radius: 3px;"
        )
        row.addWidget(self.value_label)

        self.slider.valueChanged.connect(lambda v: self.value_label.setText(str(v)))
        self.setLayout(row)


class DashPanel(QWidget):
    """
    Plávajúci panel pre PolylineDashedTool.
    Zobrazí sa keď je aktívny POLYLINE_DASHED nástroj.
    Dragovateľný.
    """

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.Tool)
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setVisible(False)

        self._drag_active = False
        self._drag_offset = None

        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout()
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(6)

        self._seg_row = _SliderRow("Dĺžka čiary", 1, 100, 10)
        self._gap_row = _SliderRow("Dĺžka medzery", 0, 100, 5)

        layout.addWidget(self._seg_row)
        layout.addWidget(self._gap_row)
        self.setLayout(layout)
        self.adjustSize()

    # =====================
    # CONNECT NA TOOL MANAGER
    # =====================

    def connect_tool_manager(self, tm):
        """Prepojí slidery priamo na ToolManager atribúty."""
        self._seg_row.slider.setValue(tm.dash_segment)
        self._seg_row.value_label.setText(str(tm.dash_segment))  # ← pridaj
        self._gap_row.slider.setValue(tm.dash_gap)
        self._gap_row.value_label.setText(str(tm.dash_gap))  # ← pridaj

        def on_seg(v):
            tm.dash_segment = v
            self._refresh_preview(tm)

        def on_gap(v):
            tm.dash_gap = v
            self._refresh_preview(tm)

        self._seg_row.slider.valueChanged.connect(on_seg)
        self._gap_row.slider.valueChanged.connect(on_gap)

    def disconnect_all(self):
        try:
            self._seg_row.slider.valueChanged.disconnect()
            self._gap_row.slider.valueChanged.disconnect()
        except (RuntimeError, TypeError):
            pass
        # Obnov pôvodné lambda pre value_label
        self._seg_row.slider.valueChanged.connect(
            lambda v: self._seg_row.value_label.setText(str(v))
        )
        self._gap_row.slider.valueChanged.connect(
            lambda v: self._gap_row.value_label.setText(str(v))
        )

    @staticmethod
    def _refresh_preview(tm):
        """Prekreslí preview ak má nástroj body."""
        if (
            tm.current_tool == "POLYLINE_DASHED"
            and len(tm.current_poly_points) > 1
        ):
            tool = tm.current_tool_obj
            path = tm.create_standard_path(tm.current_poly_points)
            if path and hasattr(tool, "_make_dashed_item"):
                tm.update_preview(tool._make_dashed_item(tm, path))

    # =====================
    # POLOHA
    # =====================

    def show_centered_above(self, view):
        self.adjustSize()
        # mapToGlobal(QPoint(0,0)) dá správnu globálnu pozíciu view
        global_pos = view.mapToGlobal(view.rect().topLeft())
        x = global_pos.x() + (view.width() - self.width()) // 2
        y = global_pos.y() + 60
        self.move(x, y)
        self.setVisible(True)

    # =====================
    # DRAG
    # =====================

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_active = True
            self._drag_offset = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self._drag_active and self._drag_offset:
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, event):
        self._drag_active = False
