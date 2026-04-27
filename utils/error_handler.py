import traceback
from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QPlainTextEdit, QApplication
)
from PyQt6.QtGui import QFont, QPixmap
from PyQt6.QtCore import Qt


class ErrorDialog(QDialog):
    def __init__(self, exc_type: str, exc_msg: str, tb_text: str):
        super().__init__()
        self.setWindowTitle(f"Chyba: {exc_type}")
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        self.resize(820, 520)

        layout = QVBoxLayout()
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        # --- Hlavička ---
        header = QHBoxLayout()

        icon_label = QLabel()
        base = Path(__file__).resolve().parent.parent
        px = QPixmap(str(base / "assets" / "icons" / "error_cat.png"))
        if not px.isNull():
            icon_label.setPixmap(
                px.scaled(36, 36, Qt.AspectRatioMode.KeepAspectRatio,
                          Qt.TransformationMode.SmoothTransformation)
            )
        header.addWidget(icon_label)

        msg_label = QLabel(f"<b>{exc_type}:</b> {exc_msg}")
        msg_label.setWordWrap(True)
        msg_label.setFont(QFont("Arial", 11))
        msg_label.setStyleSheet("color: #1E90FF;")
        header.addWidget(msg_label, stretch=1)
        layout.addLayout(header)

        # --- Traceback ---
        tb_edit = QPlainTextEdit()
        tb_edit.setReadOnly(True)
        tb_edit.setPlainText(tb_text)
        tb_edit.setFont(QFont("Consolas", 10))
        tb_edit.setStyleSheet("""
            QPlainTextEdit {
                background: #1e1e1e;
                color: #dcdcdc;
                border: 1px solid #444;
                border-radius: 4px;
            }
        """)
        layout.addWidget(tb_edit)

        # --- Tlačidlá ---
        btn_row = QHBoxLayout()
        btn_row.addStretch()

        copy_btn = QPushButton("Kopírovať")
        copy_btn.clicked.connect(lambda: QApplication.clipboard().setText(tb_edit.toPlainText()))
        btn_row.addWidget(copy_btn)

        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(self.accept)
        ok_btn.setDefault(True)
        btn_row.addWidget(ok_btn)

        layout.addLayout(btn_row)
        self.setLayout(layout)


def excepthook(exc_type, exc_value, exc_tb):
    """Globálny handler — zachytí všetky neošetrené výnimky."""
    tb_text = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    print(tb_text)  # vždy vypíš do konzoly
    try:
        dlg = ErrorDialog(exc_type.__name__, str(exc_value), tb_text)
        dlg.exec()
    except Exception as e:
        print(f"[excepthook] Chyba v error dialogu: {e}")
