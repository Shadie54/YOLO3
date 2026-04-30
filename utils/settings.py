from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QRadioButton, QLineEdit, QPushButton, QFileDialog,
    QCheckBox, QButtonGroup, QDoubleSpinBox, QGroupBox,
    QSpinBox, QComboBox, QTabWidget, QWidget, QColorDialog,
    QSlider, QFormLayout
)
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtCore import Qt

DEFAULTS: dict = {
    # Ukladanie
    "save_mode":        "subfolder",
    "custom_folder":    "",
    "save_format":      "jpg",
    "jpeg_quality":     100,

    # Kreslenie
    "antialiasing":     True,
    "bezier_radius":    3,
    "bg_color":         "#3c3c3c",   # farba pozadia mimo obrázka

    # YOLO
    "yolo_foto_scale":  2.4,
    "yolo_conf":        0.25,        # minimálna confidence threshold

    # Magic Wand
    "wand_animation":   "pulse",     # "pulse" | "ants"
    "wand_color":       "#0078d4",
    "wand_border_size": 1,           # hrúbka okraja v pixeloch
    "wand_tolerance":   10,          # flood fill tolerancia
    "select_mode": "MAGIC_WAND",   # "LASSO" | "POLYGON" | "RECT" | "MAGIC_WAND"
    # Picture thumbnails
    "thumb_size": 80,
}


class SettingsDialog(QDialog):
    def __init__(self, parent=None, settings: dict = None, tool_manager=None):
        super().__init__(parent)
        self._tm = tool_manager
        self._s = {**DEFAULTS, **(settings or {})}

        self.setWindowTitle("Nastavenia")
        self.setMinimumWidth(520)
        self.setMinimumHeight(400)

        layout = QVBoxLayout()
        layout.setSpacing(10)
        layout.setContentsMargins(14, 14, 14, 14)

        # Tabs
        self._tabs = QTabWidget()
        self._tabs.addTab(self._build_save_tab(),   "💾  Ukladanie")
        self._tabs.addTab(self._build_draw_tab(),   "✏️  Kreslenie")
        self._tabs.addTab(self._build_yolo_tab(),   "🎯  YOLO")
        self._tabs.addTab(self._build_wand_tab(),   "🪄  Magic Wand")

        layout.addWidget(self._tabs)
        layout.addLayout(self._build_buttons())
        self.setLayout(layout)

    # =====================
    # TAB: UKLADANIE
    # =====================

    def _build_save_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout()
        lay.setSpacing(12)

        # Cieľ ukladania
        dest_box = QGroupBox("Cieľ ukladania")
        dest_lay = QVBoxLayout()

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
            dest_lay.addWidget(rb)

        custom_row = QHBoxLayout()
        self._custom_edit = QLineEdit()
        self._custom_edit.setPlaceholderText("Vyberte priečinok...")
        self._custom_edit.setReadOnly(True)
        browse_btn = QPushButton("Prehľadávať")
        browse_btn.clicked.connect(self._browse_folder)
        custom_row.addWidget(self._custom_edit, stretch=1)
        custom_row.addWidget(browse_btn)
        dest_lay.addLayout(custom_row)

        mode = self._s["save_mode"]
        if mode == "origin":
            self._rb_origin.setChecked(True)
        elif mode == "custom":
            self._rb_custom.setChecked(True)
            self._custom_edit.setText(self._s.get("custom_folder", ""))
        else:
            self._rb_subfolder.setChecked(True)

        dest_box.setLayout(dest_lay)
        lay.addWidget(dest_box)

        # Formát
        fmt_box = QGroupBox("Formát a kvalita")
        fmt_lay = QVBoxLayout()

        self._fmt_group = QButtonGroup(self)
        self._rb_jpg = QRadioButton("JPG — menší súbor, mierna strata kvality")
        self._rb_png = QRadioButton("PNG — bezstratový, väčší súbor")
        self._fmt_group.addButton(self._rb_jpg)
        self._fmt_group.addButton(self._rb_png)
        fmt_lay.addWidget(self._rb_jpg)
        fmt_lay.addWidget(self._rb_png)

        if self._s.get("save_format", "jpg") == "png":
            self._rb_png.setChecked(True)
        else:
            self._rb_jpg.setChecked(True)

        # JPG kvalita
        quality_row = QHBoxLayout()
        quality_row.addWidget(QLabel("Kvalita JPG:"))
        self._quality_slider = QSlider(Qt.Orientation.Horizontal)
        self._quality_slider.setRange(75, 100)
        self._quality_slider.setValue(self._s.get("jpeg_quality", 100))
        self._quality_label = QLabel(str(self._s.get("jpeg_quality", 100)))
        self._quality_label.setFixedWidth(30)
        self._quality_slider.valueChanged.connect(
            lambda v: self._quality_label.setText(str(v))
        )
        quality_row.addWidget(self._quality_slider, stretch=1)
        quality_row.addWidget(self._quality_label)
        fmt_lay.addLayout(quality_row)

        # Skry slider ak PNG
        self._rb_png.toggled.connect(
            lambda checked: self._quality_slider.setEnabled(not checked)
        )
        self._quality_slider.setEnabled(not self._rb_png.isChecked())

        fmt_box.setLayout(fmt_lay)
        lay.addWidget(fmt_box)
        lay.addStretch()
        w.setLayout(lay)
        return w

    # =====================
    # TAB: KRESLENIE
    # =====================

    def _build_draw_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout()
        lay.setSpacing(12)

        # Všeobecné
        gen_box = QGroupBox("Všeobecné")
        gen_lay = QVBoxLayout()

        self._aa_cb = QCheckBox("Vyhladzovanie hrán (antialiasing)")
        self._aa_cb.setChecked(self._s.get("antialiasing", True))
        self._aa_cb.toggled.connect(self._on_aa_changed)
        gen_lay.addWidget(self._aa_cb)

        gen_box.setLayout(gen_lay)
        lay.addWidget(gen_box)

        # Bezier body
        bezier_box = QGroupBox("Bezier body kriviek")
        bezier_lay = QFormLayout()

        self._bezier_size = QSpinBox()
        self._bezier_size.setRange(1, 20)
        self._bezier_size.setValue(self._s.get("bezier_radius", 3))
        self._bezier_size.setToolTip("Veľkosť presúvateľných bodov pri kreslení čiar a kriviek")
        bezier_lay.addRow("Veľkosť bodov (px):", self._bezier_size)

        bezier_box.setLayout(bezier_lay)
        lay.addWidget(bezier_box)

        # Miniatúry
        thumb_box = QGroupBox("Miniatúry obrázkov v paneli")
        thumb_lay = QFormLayout()

        self._thumb_size = QSpinBox()
        self._thumb_size.setRange(60, 200)
        self._thumb_size.setValue(self._s.get("thumb_size", 80))
        self._thumb_size.setSuffix(" px")
        self._thumb_size.setToolTip("Veľkosť miniatúr v paneli obrázkov")
        thumb_lay.addRow("Veľkosť miniatúr:", self._thumb_size)

        thumb_box.setLayout(thumb_lay)
        lay.addWidget(thumb_box)
        # Zobrazenie
        display_box = QGroupBox("Zobrazenie")
        display_lay = QFormLayout()

        bg_row = QHBoxLayout()
        self._bg_color_btn = QPushButton()
        self._bg_color_btn.setFixedSize(48, 24)
        self._bg_color = self._s.get("bg_color", "#3c3c3c")
        self._bg_color_btn.setStyleSheet(
            f"background: {self._bg_color}; border: 1px solid #555;"
        )
        self._bg_color_btn.clicked.connect(self._pick_bg_color)
        bg_row.addWidget(self._bg_color_btn)
        bg_row.addWidget(QLabel("Farba pozadia mimo obrázka"))
        bg_row.addStretch()
        display_lay.addRow("Pozadie:", bg_row)

        display_box.setLayout(display_lay)
        lay.addWidget(display_box)

        lay.addStretch()
        w.setLayout(lay)
        return w

    # =====================
    # TAB: YOLO
    # =====================

    def _build_yolo_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout()
        lay.setSpacing(12)

        det_box = QGroupBox("Detekcia")
        det_lay = QFormLayout()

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
        det_lay.addRow("Koeficient rozšírenia boxu 'foto':", self._foto_scale)

        self._yolo_conf = QDoubleSpinBox()
        self._yolo_conf.setRange(0.05, 1.0)
        self._yolo_conf.setSingleStep(0.05)
        self._yolo_conf.setDecimals(2)
        self._yolo_conf.setValue(self._s.get("yolo_conf", 0.25))
        self._yolo_conf.setToolTip(
            "Minimálna istota detekcie (0.05–1.0).\n"
            "Nižšia hodnota = viac detekcií, viac falošných pozitívov.\n"
            "Vyššia hodnota = menej detekcií, vyššia presnosť."
        )
        det_lay.addRow("Minimálna confidence:", self._yolo_conf)

        det_box.setLayout(det_lay)
        lay.addWidget(det_box)
        lay.addStretch()
        w.setLayout(lay)
        return w

    # =====================
    # TAB: MAGIC WAND
    # =====================

    def _build_wand_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout()
        lay.setSpacing(12)

        # Animácia
        anim_box = QGroupBox("Animácia overlayu")
        anim_lay = QFormLayout()

        self._wand_anim = QComboBox()
        self._wand_anim.addItem("Pulzujúci overlay", "pulse")
        self._wand_anim.addItem("Behajúce mravce (marching ants)", "ants")
        idx = 0 if self._s.get("wand_animation", "pulse") == "pulse" else 1
        self._wand_anim.setCurrentIndex(idx)
        anim_lay.addRow("Typ animácie:", self._wand_anim)

        anim_box.setLayout(anim_lay)
        lay.addWidget(anim_box)

        # Vzhľad
        look_box = QGroupBox("Vzhľad")
        look_lay = QFormLayout()

        # Farba
        color_row = QHBoxLayout()
        self._wand_color_btn = QPushButton()
        self._wand_color_btn.setFixedSize(48, 24)
        self._wand_color = self._s.get("wand_color", "#0078d4")
        self._wand_color_btn.setStyleSheet(
            f"background: {self._wand_color}; border: 1px solid #555;"
        )
        self._wand_color_btn.clicked.connect(self._pick_wand_color)
        color_row.addWidget(self._wand_color_btn)
        color_row.addStretch()
        look_lay.addRow("Farba overlayu:", color_row)

        # Hrúbka okraja
        self._wand_border = QSpinBox()
        self._wand_border.setRange(1, 20)
        self._wand_border.setValue(self._s.get("wand_border_size", 4))
        self._wand_border.setToolTip("Hrúbka zvýraznenia okraja výberu v pixeloch")
        look_lay.addRow("Hrúbka okraja (px):", self._wand_border)

        look_box.setLayout(look_lay)
        lay.addWidget(look_box)

        # Detekcia
        det_box = QGroupBox("Detekcia")
        det_lay = QFormLayout()

        self._wand_tol = QSpinBox()
        self._wand_tol.setRange(0, 100)
        self._wand_tol.setValue(self._s.get("wand_tolerance", 10))
        self._wand_tol.setToolTip(
            "Tolerancia podobnosti farby pri flood fill.\n"
            "0 = len presná zhoda, 100 = vyberá takmer všetko."
        )
        det_lay.addRow("Tolerancia farby:", self._wand_tol)

        det_box.setLayout(det_lay)
        lay.addWidget(det_box)

        lay.addStretch()
        w.setLayout(lay)
        return w

    # =====================
    # BUTTONS
    # =====================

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

    def _pick_wand_color(self):
        color = QColorDialog.getColor(QColor(self._wand_color), self, "Farba Magic Wand overlayu")
        if color.isValid():
            self._wand_color = color.name()
            self._wand_color_btn.setStyleSheet(
                f"background: {self._wand_color}; border: 1px solid #555;"
            )

    def _pick_bg_color(self):
        color = QColorDialog.getColor(QColor(self._bg_color), self, "Farba pozadia")
        if color.isValid():
            self._bg_color = color.name()
            self._bg_color_btn.setStyleSheet(
                f"background: {self._bg_color}; border: 1px solid #555;"
            )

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
            # Ukladanie
            "save_mode":        mode,
            "custom_folder":    folder,
            "save_format":      "png" if self._rb_png.isChecked() else "jpg",
            "jpeg_quality":     self._quality_slider.value(),

            # Kreslenie
            "antialiasing":     self._aa_cb.isChecked(),
            "bezier_radius":    self._bezier_size.value(),
            "thumb_size":       self._thumb_size.value(),
            "bg_color":         self._bg_color,

            # YOLO
            "yolo_foto_scale":  self._foto_scale.value(),
            "yolo_conf":        self._yolo_conf.value(),

            # Magic Wand
            "wand_animation":   self._wand_anim.currentData(),
            "wand_color":       self._wand_color,
            "wand_border_size": self._wand_border.value(),
            "wand_tolerance":   self._wand_tol.value(),
        }