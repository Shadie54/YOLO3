from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QFontComboBox, QSpinBox,
    QPushButton, QColorDialog, QLabel
)
from PyQt6.QtGui import QFont, QColor
from PyQt6.QtCore import Qt


class TextPanel(QWidget):
    """
    Plávajúci panel pre TextTool.
    Zobrazí sa keď je aktívny TEXT nástroj, skryje sa inak.
    Dragovateľný — presúva sa ľavým tlačidlom myši.
    """

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.Tool)
        self.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setVisible(False)

        self._drag_active = False
        self._drag_offset = None

        self._build_ui()

    def _build_ui(self):
        layout = QHBoxLayout()
        layout.setContentsMargins(6, 4, 6, 4)
        layout.setSpacing(6)

        # Font
        self.font_box = QFontComboBox()
        self.font_box.setCurrentFont(QFont("Arial"))
        self.font_box.setMaximumWidth(180)
        layout.addWidget(self.font_box)

        # Veľkosť
        layout.addWidget(QLabel("Veľkosť:"))
        self.size_box = QSpinBox()
        self.size_box.setRange(6, 300)
        self.size_box.setValue(25)
        self.size_box.setMaximumWidth(100)
        layout.addWidget(self.size_box)

        # Tučné
        self.bold_btn = QPushButton("B")
        self.bold_btn.setCheckable(True)
        self.bold_btn.setMaximumWidth(32)
        self.bold_btn.setFont(QFont("Arial", 10, QFont.Weight.Bold))
        layout.addWidget(self.bold_btn)

        # Kurzíva
        self.italic_btn = QPushButton("I")
        self.italic_btn.setCheckable(True)
        self.italic_btn.setMaximumWidth(32)
        f = QFont("Arial", 10)
        f.setItalic(True)
        self.italic_btn.setFont(f)
        layout.addWidget(self.italic_btn)

        # Farba textu
        self.color_btn = QPushButton("A")
        self.color_btn.setMaximumWidth(32)
        self.color_btn.setToolTip("Farba textu")
        self.color_btn.setStyleSheet("color: black; font-weight: bold;")
        self.color_btn.clicked.connect(self._pick_color)
        layout.addWidget(self.color_btn)

        self.setLayout(layout)
        self.adjustSize()

    # =====================
    # CONNECT NA TOOL
    # =====================

    def connect_tool(self, text_tool):
        """Pripojí signály panela na aktívny TextTool."""
        self.font_box.currentFontChanged.connect(
            lambda f: text_tool.set_font_family(f.family())
        )
        self.size_box.valueChanged.connect(text_tool.set_font_size)
        self.bold_btn.toggled.connect(text_tool.set_bold)
        self.italic_btn.toggled.connect(text_tool.set_italic)

    def disconnect_all(self):
        for signal in (
                self.font_box.currentFontChanged,
                self.size_box.valueChanged,
                self.bold_btn.toggled,
                self.italic_btn.toggled,
        ):
            try:
                signal.disconnect()
            except TypeError:
                pass  # nebol pripojený — OK

    def _pick_color(self):
        color = QColorDialog.getColor(QColor("black"), self, "Farba textu")
        if color.isValid():
            self.color_btn.setStyleSheet(f"color: {color.name()}; font-weight: bold;")
            # Signál farby — pripojí main_window
            self.color_selected = color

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
