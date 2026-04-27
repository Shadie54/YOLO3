from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QRadioButton, QLineEdit, QPushButton, QFileDialog,
    QCheckBox, QButtonGroup, QDoubleSpinBox, QGroupBox, QSpinBox
)
from PyQt6.QtCore import Qt

# Predvolené hodnoty — mení ich SettingsDialog
DEFAULTS: dict = {
    "save_mode":        "subfolder",   # "origin" | "subfolder" | "custom"
    "custom_folder":    "",
    "antialiasing":     True,
    "yolo_foto_scale":  2.4,           # koeficient rozšírenia boxu pre "foto"
    "bezier_radius":  3,
}


class SettingsDialog(QDialog):
    """
    Dialóg nastavení.
    Prijíma slovník settings, vracia aktualizovaný cez get_settings().
    """

    def __init__(self, parent=None, settings: dict = None, tool_manager=None):
        super().__init__(parent)
        self._tm = tool_manager
        self._s = {**DEFAULTS, **(settings or {})}

        self.setWindowTitle("Nastavenia")
        self.setMinimumWidth(480)

        layout = QVBoxLayout()
        layout.setSpacing(14)
        layout.setContentsMargins(14, 14, 14, 14)

        layout.addWidget(self._build_save_group())
        layout.addWidget(self._build_draw_group())
        layout.addWidget(self._build_yolo_group())
        layout.addLayout(self._build_buttons())

        self.setLayout(layout)

    # =====================
    # SKUPINY
    # =====================

    def _build_save_group(self) -> QGroupBox:
        box = QGroupBox("Ukladanie obrázkov")
        lay = QVBoxLayout()

        self._save_group = QButtonGroup(self)
        self._rb_origin    = QRadioButton("Prepísať originálny súbor")
        self._rb_subfolder = QRadioButton("Uložiť do podpriečinka (predvolené)")
        self._rb_custom    = QRadioButton("Vlastný priečinok")

        self._rb_origin.setToolTip("Prepíše originálny obrázok na disku")
        self._rb_subfolder.setToolTip(
            "Uloží do podpriečinka s rovnakým názvom\n"
            "napr. folder/image.jpg → folder/folder/image.jpg"
        )

        for rb in (self._rb_origin, self._rb_subfolder, self._rb_custom):
            self._save_group.addButton(rb)

        lay.addWidget(self._rb_origin)
        lay.addWidget(self._rb_subfolder)

        custom_row = QHBoxLayout()
        custom_row.addWidget(self._rb_custom)
        self._custom_edit = QLineEdit()
        self._custom_edit.setPlaceholderText("Vyberte priečinok...")
        self._custom_edit.setReadOnly(True)
        browse_btn = QPushButton("Prehľadávať")
        browse_btn.clicked.connect(self._browse_folder)
        custom_row.addWidget(self._custom_edit, stretch=1)
        custom_row.addWidget(browse_btn)
        lay.addLayout(custom_row)

        # Nastav podľa aktuálnych settings
        mode = self._s["save_mode"]
        if mode == "origin":
            self._rb_origin.setChecked(True)
        elif mode == "custom":
            self._rb_custom.setChecked(True)
            self._custom_edit.setText(self._s.get("custom_folder", ""))
        else:
            self._rb_subfolder.setChecked(True)

        box.setLayout(lay)
        return box

    def _build_draw_group(self) -> QGroupBox:
        box = QGroupBox("Kreslenie")
        lay = QVBoxLayout()

        self._aa_cb = QCheckBox("Vyhladzovanie hrán (antialiasing)")
        self._aa_cb.setChecked(self._s.get("antialiasing", True))
        self._aa_cb.toggled.connect(self._on_aa_changed)
        lay.addWidget(self._aa_cb)

        # Veľkosť Bezier bodov
        row = QHBoxLayout()
        row.addWidget(QLabel("Veľkosť bodov kriviek:"))
        self._bezier_size = QSpinBox()
        self._bezier_size.setRange(1, 10)
        self._bezier_size.setValue(self._s.get("bezier_radius", 3))
        self._bezier_size.setToolTip("Veľkosť presúvateľných bodov pri kreslení čiar a kriviek")
        row.addWidget(self._bezier_size)
        row.addStretch()
        lay.addLayout(row)

        box.setLayout(lay)
        return box

    def _build_yolo_group(self) -> QGroupBox:
        box = QGroupBox("YOLO detekcia")
        lay = QHBoxLayout()

        lay.addWidget(QLabel("Koeficient rozšírenia boxu pre \"foto\":"))
        self._foto_scale = QDoubleSpinBox()
        self._foto_scale.setRange(1.0, 5.0)
        self._foto_scale.setSingleStep(0.1)
        self._foto_scale.setDecimals(1)
        self._foto_scale.setValue(self._s.get("yolo_foto_scale", 2.4))
        self._foto_scale.setToolTip(
            "YOLO niekedy detekuje len text 'foto' bez čísla roka.\n"
            "Tento koeficient rozšíri box doprava aby pokryl aj '01/25'.\n"
            "Nastav na 1.0 ak nechceš rozšírenie."
        )
        lay.addWidget(self._foto_scale)
        lay.addStretch()

        box.setLayout(lay)
        return box

    def _build_buttons(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.addStretch()
        ok = QPushButton("OK")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        cancel = QPushButton("Zrušiť")
        cancel.clicked.connect(self.reject)
        row.addWidget(ok)
        row.addWidget(cancel)
        return row

    # =====================
    # HANDLERS
    # =====================

    def _browse_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Vybrať priečinok", "")
        if folder:
            self._custom_edit.setText(folder)
            self._rb_custom.setChecked(True)

    def _on_aa_changed(self, checked: bool):
        if self._tm:
            self._tm.set_antialiasing(checked)

    # =====================
    # VÝSTUP
    # =====================

    def get_settings(self) -> dict:
        if self._rb_origin.isChecked():
            mode, folder = "origin", ""
        elif self._rb_custom.isChecked():
            mode, folder = "custom", self._custom_edit.text()
        else:
            mode, folder = "subfolder", ""

        return {
            "save_mode":       mode,
            "custom_folder":   folder,
            "antialiasing":    self._aa_cb.isChecked(),
            "yolo_foto_scale": self._foto_scale.value(),
            "bezier_radius": self._bezier_size.value(),
        }
