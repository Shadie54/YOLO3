from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtWidgets import (
    QMainWindow, QToolBar, QFileDialog, QDockWidget,
    QPlainTextEdit, QLabel, QSlider, QWidget,
    QBoxLayout, QHBoxLayout, QApplication
)
from PyQt6.QtGui import QIcon, QAction, QActionGroup, QKeySequence, QBrush, QPen, QColor
from PyQt6.QtCore import Qt, QSize, QSettings, QRectF

from gui.image_view import ImageView
from gui.panels.text_panel import TextPanel
from gui.panels.dash_panel import DashPanel
from gui.shortcuts import register_shortcuts
from core.tool_manager import ToolManager
from core.undo_stack import UndoStack
from utils.settings import SettingsDialog, DEFAULTS as SETTINGS_DEFAULTS
from utils.image_utils import load_image, collect_images


def _icon(path: Path) -> QIcon:
    return QIcon(str(path)) if path.exists() else QIcon()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("YOLO3")

        # ---- Cesty ----
        if getattr(sys, 'frozen', False):
            # Bežíme ako PyInstaller EXE
            self._base = Path(sys._MEIPASS)
        else:
            # Bežíme ako skript
            self._base = Path(__file__).resolve().parent.parent

        self._icon_dir = self._base / "assets" / "icons"
        self._model_path = self._base / "models" / "best.pt"

        self.setWindowIcon(_icon(self._icon_dir / "yolocat.ico"))

        # ---- Stav ----
        self._load_settings()
        self._image_list: list[Path] = []
        self._current_idx: int = 0
        self._yolo_auto: bool = False
        self._detector = None   # lazy init

        # ---- Centrálny widget ----
        self.view = ImageView()
        self.setCentralWidget(self.view)

        # ---- Core ----
        self._undo_stack = UndoStack(self.view.scene)
        self._tm = ToolManager(
            self.view,
            self._undo_stack,
            log_callback=self._log,
        )
        self.view.tool_manager = self._tm
        self.view.scene.setBackgroundBrush(
            QBrush(QColor(self._settings.get("bg_color", "#3c3c3c")))
        )

        # ---- UI ----
        self._init_log_panel()
        self._init_actions_toolbar()
        self._init_draw_toolbar()
        self._init_brush_toolbar()
        self._init_nav_toolbar()
        self._init_panels()
        self._connect_signals()

        register_shortcuts(self)
        self._restore_geometry()

    # =========================================================
    # LOG
    # =========================================================

    def _init_log_panel(self):
        self._log_edit = QPlainTextEdit()
        self._log_edit.setReadOnly(True)
        self._log_edit.setMaximumBlockCount(500)
        dock = QDockWidget("Log", self)
        dock.setObjectName("log_dock")
        dock.setWidget(self._log_edit)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)

    def _log(self, msg: str):
        self._log_edit.appendPlainText(msg)

    # =========================================================
    # TOOLBARS
    # =========================================================

    def _make_toolbar(self, name: str, obj_name: str) -> QToolBar:
        tb = QToolBar(name)
        tb.setObjectName(obj_name)
        tb.setIconSize(QSize(42, 42))
        tb.setMovable(True)
        tb.setFloatable(True)
        return tb

    def _init_actions_toolbar(self):
        tb = self._make_toolbar("Akcie", "tb_actions")
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, tb)

        # Otvoriť priečinok
        act = QAction(_icon(self._icon_dir / "open.png"), "Otvoriť priečinok", self)
        act.setToolTip("Otvoriť priečinok (Ctrl+O)")
        act.triggered.connect(self.open_folder)
        tb.addAction(act)

        # Nastavenia
        act = QAction(_icon(self._icon_dir / "settings.png"), "Nastavenia", self)
        act.setToolTip("Nastavenia")
        act.triggered.connect(self._open_settings)
        tb.addAction(act)

        # YOLO
        self._yolo_act = QAction(_icon(self._icon_dir / "yolo.png"), "YOLO detekcia", self)
        self._yolo_act.setToolTip("Zapnúť / vypnúť automatickú YOLO detekciu")
        self._yolo_act.setCheckable(True)
        self._yolo_act.toggled.connect(self._on_yolo_toggled)
        tb.addAction(self._yolo_act)

        # Uložiť
        act = QAction(_icon(self._icon_dir / "save.png"), "Uložiť", self)
        act.setToolTip("Uložiť obrázok (Ctrl+S)")
        act.triggered.connect(self.save_image)
        tb.addAction(act)

    def _init_draw_toolbar(self):
        from PyQt6.QtWidgets import QToolButton, QMenu
        from tools.select import SelectMode

        tb = self._make_toolbar("Nástroje", "tb_draw")
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, tb)

        self._tool_actions: dict[str, QAction] = {}
        group = QActionGroup(self)
        group.setExclusive(True)

        # --- Mouse ---
        act = QAction(_icon(self._icon_dir / "mouse.png"), "Mouse", self)
        act.setCheckable(True)
        act.setToolTip("Mouse (M)")
        act.triggered.connect(lambda checked: self._tm.set_tool(None))
        group.addAction(act)
        tb.addAction(act)
        self._tool_actions["MOUSE"] = act

        # --- Select — hneď za Mouse, pravý klik = menu režimov ---
        self._select_btn = QToolButton()
        self._select_btn.setIcon(_icon(self._icon_dir / "lasso.png"))
        self._select_btn.setToolTip("Výber (S)\nPravý klik — zmena režimu")
        self._select_btn.setIconSize(QSize(42, 42))
        self._select_btn.setFixedSize(QSize(48, 48))

        select_menu = QMenu(self)
        act_wand = select_menu.addAction(
            _icon(self._icon_dir / "wand.png"), "Magic Wand"
        )
        act_lasso = select_menu.addAction(
            _icon(self._icon_dir / "lasso.png"), "Laso (voľný ťah)"
        )
        act_poly = select_menu.addAction(
            _icon(self._icon_dir / "polylasso.png"), "Polygonálne laso"
        )
        act_rect = select_menu.addAction(
            _icon(self._icon_dir / "select.png"), "Obdĺžnik"
        )
        act_lasso.setCheckable(True)
        act_poly.setCheckable(True)
        act_rect.setCheckable(True)
        act_lasso.setChecked(True)
        act_wand.setCheckable(True)
        _mode_icons = {
            SelectMode.MAGIC_WAND: "wand.png", 
            SelectMode.LASSO: "lasso.png",
            SelectMode.POLYGON: "polylasso.png",
            SelectMode.RECT: "select.png",

        }

        def _set_mode(mode: SelectMode, act_checked):
            self._tm.set_tool("SELECT")
            self._tm.current_tool_obj.set_mode(mode)
            for a in (act_lasso, act_poly, act_rect):
                a.setChecked(a == act_checked)
            self._select_btn.setIcon(_icon(self._icon_dir / _mode_icons[mode]))

        act_lasso.triggered.connect(lambda: _set_mode(SelectMode.LASSO,   act_lasso))
        act_poly.triggered.connect( lambda: _set_mode(SelectMode.POLYGON, act_poly))
        act_rect.triggered.connect( lambda: _set_mode(SelectMode.RECT,    act_rect))
        act_wand.triggered.connect(lambda: _set_mode(SelectMode.MAGIC_WAND, act_wand))

        self._select_btn.clicked.connect(lambda: self._tm.set_tool("SELECT"))
        self._select_btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._select_btn.customContextMenuRequested.connect(
            lambda pos: select_menu.exec(self._select_btn.mapToGlobal(pos))
        )
        tb.addWidget(self._select_btn)

        # --- Zvyšné nástroje ---
        tools = [
            ("pencil.png",      "Pencil",          "PENCIL"),
            ("line.png",        "Line",            "LINE"),
            ("polyline.png",    "Polyline",        "POLYLINE"),
            ("line_dashed.png", "Polyline dashed", "POLYLINE_DASHED"),
            ("polycurve.png",   "Polycurve",       "POLYCURVE"),
            ("eraser.png",      "Eraser",          "ERASER"),
            ("text.png",        "Text",            "TEXT"),
        ]

        for icon_name, label, tool_name in tools:
            act = QAction(_icon(self._icon_dir / icon_name), label, self)
            act.setCheckable(True)
            act.setToolTip(label)
            act.setData(tool_name)
            act.triggered.connect(lambda checked, tn=tool_name: self._tm.set_tool(tn))
            group.addAction(act)
            tb.addAction(act)
            self._tool_actions[tool_name] = act

        tb.addSeparator()

        fwd_act = QAction(_icon(self._icon_dir / "bring_forward.png"), "Preniesť dopredu", self)
        fwd_act.setToolTip("Preniesť vybraný objekt dopredu")
        fwd_act.triggered.connect(self._bring_forward)
        tb.addAction(fwd_act)

        bwd_act = QAction(_icon(self._icon_dir / "send_backward.png"), "Poslať dozadu", self)
        bwd_act.setToolTip("Poslať vybraný objekt dozadu")
        bwd_act.triggered.connect(self._send_backward)
        tb.addAction(bwd_act)

        tb.addSeparator()

        # --- Undo / Redo ---
        undo_act = QAction(_icon(self._icon_dir / "undo.png"), "Undo", self)
        undo_act.setToolTip("Späť (Ctrl+Z)")
        undo_act.triggered.connect(self._undo_stack.undo)
        tb.addAction(undo_act)

        redo_act = QAction(_icon(self._icon_dir / "redo.png"), "Redo", self)
        redo_act.setToolTip("Znova (Ctrl+Y)")
        redo_act.triggered.connect(self._undo_stack.redo)
        tb.addAction(redo_act)

        self._undo_act = undo_act
        self._redo_act = redo_act

    def _init_brush_toolbar(self):
        tb = self._make_toolbar("Brush", "tb_brush")
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, tb)

        container = QWidget()
        self._brush_layout = QBoxLayout(QBoxLayout.Direction.TopToBottom)
        self._brush_layout.setContentsMargins(4, 4, 4, 4)

        self._brush_slider = QSlider(Qt.Orientation.Vertical)
        self._brush_slider.setMinimum(1)
        self._brush_slider.setMaximum(30)
        self._brush_slider.setValue(self._tm.brush_size)
        self._brush_slider.setToolTip("Veľkosť štetca")

        self._brush_label = QLabel(str(self._tm.brush_size))
        self._brush_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._brush_label.setStyleSheet(
            "background: rgba(0,0,0,160); color: white; "
            "font-weight: bold; padding: 2px; border-radius: 3px;"
        )

        self._brush_slider.valueChanged.connect(self._on_brush_changed)
        self._brush_layout.addWidget(self._brush_slider)
        self._brush_layout.addWidget(self._brush_label)
        container.setLayout(self._brush_layout)
        tb.addWidget(container)
        tb.orientationChanged.connect(self._on_brush_tb_orientation)

    def _init_nav_toolbar(self):
        tb = self._make_toolbar("Navigácia", "tb_nav")
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, tb)

        prev_act = QAction(_icon(self._icon_dir / "left.png"), "Predchádzajúci", self)
        prev_act.setToolTip("Predchádzajúci obrázok")
        prev_act.triggered.connect(self.go_prev)
        tb.addAction(prev_act)

        self._nav_label = QLabel("0 / 0")
        self._nav_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._nav_label.setMinimumWidth(60)
        tb.addWidget(self._nav_label)

        next_act = QAction(_icon(self._icon_dir / "right.png"), "Nasledujúci", self)
        next_act.setToolTip("Nasledujúci obrázok")
        next_act.triggered.connect(self.go_next)
        tb.addAction(next_act)

    # =========================================================
    # PANELS
    # =========================================================

    def _init_panels(self):
        self.text_panel = TextPanel(self)
        self.dash_panel = DashPanel(self)

    def _connect_signals(self):
        """Prepojí signály medzi core a GUI."""
        self._tm.tool_changed.connect(self._on_tool_changed)
        self._undo_stack.changed.connect(self._update_undo_buttons)

    # =========================================================
    # SIGNAL HANDLERS
    # =========================================================

    def _on_tool_changed(self, tool_name: str):
        """Aktualizuje highlight tlačidiel a viditeľnosť panelov."""
        # Highlight QAction tlačidiel
        key = tool_name if tool_name else "MOUSE"
        for name, act in self._tool_actions.items():
            act.setChecked(name == key)

        # Highlight Select tlačidla — stylesheet namiesto setChecked
        self._select_btn.setStyleSheet(
            "QToolButton { border: 2px solid #0078d4; border-radius: 4px; }"
            if tool_name == "SELECT" else ""
        )

        # Panely
        if tool_name == "TEXT":
            text_tool = self._tm.current_tool_obj
            self.text_panel.disconnect_all()
            if text_tool:
                self.text_panel.connect_tool(text_tool)
            self.text_panel.show_centered_above(self.view)
            self.dash_panel.setVisible(False)
        elif tool_name == "POLYLINE_DASHED":
            self.dash_panel.disconnect_all()
            self.dash_panel.connect_tool_manager(self._tm)
            self.dash_panel.show_centered_above(self.view)
            self.text_panel.setVisible(False)
        else:
            self.text_panel.setVisible(False)
            self.dash_panel.setVisible(False)

    def _update_undo_buttons(self):
        self._undo_act.setEnabled(self._undo_stack.can_undo)
        self._redo_act.setEnabled(self._undo_stack.can_redo)

    def _on_brush_changed(self, val: int):
        self._tm.brush_size = val
        self._brush_label.setText(str(val))

    def _on_brush_tb_orientation(self, orientation):
        if orientation == Qt.Orientation.Vertical:
            self._brush_slider.setOrientation(Qt.Orientation.Vertical)
            self._brush_layout.setDirection(QBoxLayout.Direction.TopToBottom)
        else:
            self._brush_slider.setOrientation(Qt.Orientation.Horizontal)
            self._brush_layout.setDirection(QBoxLayout.Direction.LeftToRight)

    def _on_yolo_toggled(self, checked: bool):
        self._yolo_auto = checked
        self._log(f"YOLO auto: {'ON' if checked else 'OFF'}")
        if checked and self._image_list:
            self._run_yolo()

    # =========================================================
    # VRSTVY
    # =========================================================
    def _show_layer_feedback(self, item):
        from PyQt6.QtWidgets import QGraphicsSimpleTextItem, QGraphicsRectItem
        from PyQt6.QtGui import QFont, QBrush, QColor, QPen
        from PyQt6.QtCore import QTimer, QRectF
        from PyQt6.QtCore import Qt

        # Zmaž VŠETKY staré labely — nie len posledný
        self._hide_layer_feedback()

        label = QGraphicsSimpleTextItem(f"  vrstva {int(item.zValue())}  ")
        label.setFont(QFont("Arial", 9))
        label.setBrush(QBrush(QColor(255, 255, 255)))

        bg = QGraphicsRectItem(label.boundingRect())
        bg.setBrush(QBrush(QColor(0, 0, 0, 180)))
        bg.setPen(QPen(Qt.PenStyle.NoPen))

        pos = item.sceneBoundingRect().topLeft()
        label.setPos(pos.x(), pos.y() - 20)
        bg.setPos(pos.x(), pos.y() - 20)
        bg.setZValue(9998)
        label.setZValue(9999)

        self.view.scene.addItem(bg)
        self.view.scene.addItem(label)

        # Ulož oba ako zoznam — nie jednotlivé atribúty
        self._layer_feedback_items = [label, bg]

        # Zruš starý timer ak beží
        if hasattr(self, "_layer_timer") and self._layer_timer:
            self._layer_timer.stop()

        self._layer_timer = QTimer(self)
        self._layer_timer.setSingleShot(True)
        self._layer_timer.timeout.connect(self._hide_layer_feedback)
        self._layer_timer.start(1500)

    def _hide_layer_feedback(self):
        for item in getattr(self, "_layer_feedback_items", []):
            if item and item.scene():
                self.view.scene.removeItem(item)
        self._layer_feedback_items = []

    def _bring_forward(self):
        print(f"[layer] selected: {self.view.scene.selectedItems()}")
        for item in self.view.scene.selectedItems():
            item.setZValue(item.zValue() + 1)
            self._show_layer_feedback(item)

    def _send_backward(self):
        for item in self.view.scene.selectedItems():
            item.setZValue(item.zValue() - 1)
            self._show_layer_feedback(item)

    # =========================================================
    # NAVIGÁCIA
    # =========================================================

    def open_folder(self):
        # Načítaj poslednú zložku ako štartovací bod
        last = QSettings().value("last_folder", "")
        folder = QFileDialog.getExistingDirectory(self, "Otvoriť priečinok", last)
        if not folder:
            return
        QSettings().setValue("last_folder", folder)  #  uloženie posledného priečinka
        self._image_list = collect_images(folder)
        if not self._image_list:
            self._log("Žiadne obrázky nenájdené")
            return
        self._current_idx = 0
        self._show_image()
        self._log(f"Otvorený priečinok: {folder} ({len(self._image_list)} obrázkov)")

    def _show_image(self):
        if not self._image_list:
            return
        # Skry panely pri prepnutí obrázka
        self.text_panel.setVisible(False)
        self.dash_panel.setVisible(False)

        path = self._image_list[self._current_idx]
        img = load_image(path)
        if img is None:
            self._log(f"Nepodarilo sa načítať: {path.name}")
            return

        self.view.set_image(img)

        # Aktualizuj titulok okna — feedback od kolegov
        self.setWindowTitle(f"YOLO3 — {path}")

        # Aktualizuj navigačný label
        self._nav_label.setText(f"{self._current_idx + 1} / {len(self._image_list)}")

        if self._yolo_auto:
            self._run_yolo()

    def go_prev(self):
        if self._image_list and self._current_idx > 0:
            self._current_idx -= 1
            self._show_image()

    def go_next(self):
        if self._image_list and self._current_idx < len(self._image_list) - 1:
            self._current_idx += 1
            self._show_image()

    # =========================================================
    # ULOŽENIE
    # =========================================================

    def save_image(self):
        if not self._image_list:
            self._log("Žiadny obrázok na uloženie")
            return

        path = self._image_list[self._current_idx]
        save_path = self._resolve_save_path(path)
        if not save_path:
            return

        # Zmeň príponu podľa nastaveného formátu
        fmt = self._settings.get("save_format", "jpg")
        save_path = save_path.with_suffix(f".{fmt}")

        img = self.view.render_to_image()
        if img is None:
            self._log("Render zlyhal")
            return

        if fmt == "jpg":
            quality = self._settings.get("jpeg_quality", 95)
            ok = img.save(str(save_path), "JPEG", quality)
        else:
            ok = img.save(str(save_path), "PNG")

        if ok:
            self._log(f"Uložené: {save_path}")
        else:
            self._log(f"Uloženie zlyhalo: {save_path}")

    def _resolve_save_path(self, src: Path) -> Path | None:
        mode = self._settings.get("save_mode", "subfolder")
        if mode == "origin":
            return src
        elif mode == "custom":
            folder = Path(self._settings.get("custom_folder", ""))
            if not folder.exists():
                self._log(f"Vlastný priečinok neexistuje: {folder}")
                return None
            return folder / src.name
        else:  # subfolder
            folder = src.parent / src.parent.name
            folder.mkdir(exist_ok=True)
            return folder / src.name

    def _save_settings(self):
        s = QSettings()
        s.setValue("app_settings", self._settings)

    def _load_settings(self):
        s = QSettings()
        saved = s.value("app_settings")
        if saved:
            self._settings = {**SETTINGS_DEFAULTS, **saved}
        else:
            self._settings = dict(SETTINGS_DEFAULTS)

    # =========================================================
    # YOLO
    # =========================================================

    def _get_detector(self):
        """Lazy init detektora."""
        if self._detector is None:
            from yolo.detector import YoloDetector
            self._detector = YoloDetector(self._model_path)
        return self._detector

    def _run_yolo(self):
        if not self._image_list:
            return

        from PyQt6.QtWidgets import QApplication
        from items.yolo_box import YoloBox
        from PyQt6.QtCore import QRectF

        if self._detector is None:
            self._log("YOLO: načítavam model...")
            self.setWindowTitle(f"{self.windowTitle()} — načítavam model...")
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            QApplication.processEvents()

        path = self._image_list[self._current_idx]
        img = load_image(path)
        if img is None:
            QApplication.restoreOverrideCursor()
            return

        try:
            detector = self._get_detector()
            detections = detector.detect(
                img,
                conf_threshold=self._settings.get("yolo_conf", 0.25)
            )
        except Exception as e:
            self._log(f"YOLO chyba: {e}")
            QApplication.restoreOverrideCursor()
            self.setWindowTitle(f"YOLO3 — {path}")
            return
        finally:
            QApplication.restoreOverrideCursor()

        self.setWindowTitle(f"YOLO3 — {path}")

        # Zmaž staré boxy
        for item in self.view.scene.items():
            if isinstance(item, YoloBox):
                self.view.scene.removeItem(item)

        foto_scale = self._settings.get("yolo_foto_scale", 2.4)
        count = 0
        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            label = det["label"]
            if label.lower() == "foto":
                x2 = x1 + (x2 - x1) * foto_scale
            box = YoloBox(
                QRectF(x1, y1, x2 - x1, y2 - y1),
                label=label,
                pixmap_item=self.view.pixmap_item,
            )
            self.view.scene.addItem(box)
            count += 1

        self._log(f"YOLO: {count} detekcií")

    # =========================================================
    # NASTAVENIA
    # =========================================================

    def _open_settings(self):
        dlg = SettingsDialog(self, settings=self._settings, tool_manager=self._tm)
        if dlg.exec():
            self._settings = dlg.get_settings()
            self._tm.bezier_radius = self._settings.get("bezier_radius", 3)
            self._tm.set_antialiasing(self._settings.get("antialiasing", True))

            # Farba pozadia
            from PyQt6.QtGui import QColor, QBrush
            self.view.scene.setBackgroundBrush(
                QBrush(QColor(self._settings.get("bg_color", "#3c3c3c")))
            )

            self._save_settings()
            self._log("Nastavenia uložené")

    # =========================================================
    # GEOMETRIA OKNA
    # =========================================================

    def _restore_geometry(self):
        s = QSettings()
        if geo := s.value("geometry"):
            self.restoreGeometry(geo)
        if state := s.value("windowState"):
            self.restoreState(state)

    def closeEvent(self, event):
        s = QSettings()
        s.setValue("geometry", self.saveGeometry())
        s.setValue("windowState", self.saveState())
        self._save_settings() # uloží nastavenia
        super().closeEvent(event)