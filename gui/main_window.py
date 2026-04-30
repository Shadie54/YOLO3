from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtWidgets import (
    QMainWindow, QToolBar, QFileDialog, QDockWidget,
    QPlainTextEdit, QLabel, QSlider, QWidget,
    QBoxLayout, QHBoxLayout, QApplication, QMessageBox
)
from PyQt6.QtGui import QIcon, QAction, QActionGroup, QBrush, QColor, QPen, QFont
from PyQt6.QtCore import Qt, QSize, QSettings, QRectF, QTimer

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
    """
    Hlavné okno aplikácie YOLO3.

    Zodpovednosť:
    - inicializácia UI (toolbary, panely, status bar)
    - navigácia medzi obrázkami
    - ukladanie obrázkov
    - správa nastavení
    - YOLO detekcia
    """

    def __init__(self):
        super().__init__()
        self.setWindowTitle("YOLO3")

        self._base     = self._resolve_base_path()
        self._icon_dir = self._base / "assets" / "icons"
        self._model_path = self._base / "models" / "best.pt"
        self.setWindowIcon(_icon(self._icon_dir / "yolocat.ico"))

        # Stav aplikácie
        self._load_settings()
        self._image_list: list[Path] = []
        self._current_idx: int = 0
        self._yolo_auto: bool = False
        self._detector = None
        self._dirty = False
        self._clean_undo_count = 0
        self._layer_feedback_items: list = []
        self._layer_timer: QTimer | None = None

        # Core
        self.view = ImageView()
        self.setCentralWidget(self.view)
        self._undo_stack = UndoStack(self.view.scene)
        self._tm = ToolManager(self.view, self._undo_stack, log_callback=self._log)
        self.view.tool_manager = self._tm

        # UI inicializácia
        self._init_log_panel()
        self._init_actions_toolbar()
        self._init_draw_toolbar()
        self._init_brush_toolbar()
        self._init_nav_toolbar()
        self._init_panels()
        self._init_status_bar()
        self._connect_signals()

        register_shortcuts(self)
        self._apply_settings()
        self._restore_select_mode()
        self._restore_geometry()

    # =========================================================
    # INICIALIZÁCIA — helpers
    # =========================================================

    @staticmethod
    def _resolve_base_path() -> Path:
        if getattr(sys, "frozen", False):
            return Path(sys._MEIPASS)
        return Path(__file__).resolve().parent.parent

    def _apply_settings(self):
        """Aplikuje všetky nastavenia na UI a core. Volá sa pri štarte aj po zmene."""
        self._tm.bezier_radius = self._settings.get("bezier_radius", 3)
        self._tm.set_antialiasing(self._settings.get("antialiasing", True))
        self.view.scene.setBackgroundBrush(
            QBrush(QColor(self._settings.get("bg_color", "#3c3c3c")))
        )

    def _restore_select_mode(self):
        """Obnoví posledný použitý režim Select toolu."""
        from tools.select import SelectMode
        saved = self._settings.get("select_mode", "LASSO")
        try:
            mode = SelectMode[saved]
            self._tm.tools["SELECT"].set_mode(mode)
            self._select_btn.setIcon(_icon(self._icon_dir / self._mode_icons[mode]))
        except KeyError:
            pass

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
    # TOOLBARY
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

        actions = [
            ("open.png",     "Otvoriť priečinok (Ctrl+O)", self.open_folder),
            ("settings.png", "Nastavenia",                 self._open_settings),
            ("save.png",     "Uložiť obrázok (Ctrl+S)",    self.save_image),
        ]
        for icon_name, tooltip, slot in actions:
            act = QAction(_icon(self._icon_dir / icon_name), tooltip, self)
            act.setToolTip(tooltip)
            act.triggered.connect(slot)
            tb.addAction(act)

        # YOLO — checkable
        self._yolo_act = QAction(_icon(self._icon_dir / "yolo.png"), "YOLO detekcia", self)
        self._yolo_act.setToolTip("Zapnúť / vypnúť automatickú YOLO detekciu")
        self._yolo_act.setCheckable(True)
        self._yolo_act.toggled.connect(self._on_yolo_toggled)
        tb.addAction(self._yolo_act)

    def _init_draw_toolbar(self):
        from PyQt6.QtWidgets import QToolButton, QMenu
        from tools.select import SelectMode

        tb = self._make_toolbar("Nástroje", "tb_draw")
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, tb)

        self._tool_actions: dict[str, QAction] = {}
        group = QActionGroup(self)
        group.setExclusive(True)

        # Mouse
        act = QAction(_icon(self._icon_dir / "mouse.png"), "Mouse", self)
        act.setCheckable(True)
        act.setToolTip("Mouse  [M / Esc]")
        act.triggered.connect(lambda checked: self._tm.set_tool(None))
        group.addAction(act)
        tb.addAction(act)
        self._tool_actions["MOUSE"] = act

        # Select — QToolButton s kontextovým menu
        self._select_btn = QToolButton()
        self._select_btn.setIcon(_icon(self._icon_dir / "lasso.png"))
        self._select_btn.setToolTip("Výber  [S]\nPravý klik — zmena režimu")
        self._select_btn.setIconSize(QSize(42, 42))
        self._select_btn.setFixedSize(QSize(48, 48))

        self._mode_icons = {
            SelectMode.MAGIC_WAND: "wand.png",
            SelectMode.LASSO:      "lasso.png",
            SelectMode.POLYGON:    "polylasso.png",
            SelectMode.RECT:       "select.png",
        }

        select_menu = QMenu(self)
        select_group = QActionGroup(self)
        select_group.setExclusive(True)

        select_items = [
            (SelectMode.MAGIC_WAND, "wand.png",     "Magic Wand"),
            (SelectMode.LASSO,      "lasso.png",     "Laso (voľný ťah)"),
            (SelectMode.POLYGON,    "polylasso.png", "Polygonálne laso"),
            (SelectMode.RECT,       "select.png",    "Obdĺžnik"),
        ]
        for mode, icon_name, label in select_items:
            a = select_menu.addAction(_icon(self._icon_dir / icon_name), label)
            a.setCheckable(True)
            select_group.addAction(a)
            a.triggered.connect(lambda checked, m=mode, ac=a: self._set_select_mode(m, ac))

        self._select_btn.clicked.connect(lambda: self._tm.set_tool("SELECT"))
        self._select_btn.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._select_btn.customContextMenuRequested.connect(
            lambda pos: select_menu.exec(self._select_btn.mapToGlobal(pos))
        )
        tb.addWidget(self._select_btn)

        # Kresliace nástroje
        tools = [
            ("pencil.png",      "Pencil  [C]",          "PENCIL"),
            ("line.png",        "Line  [L]",             "LINE"),
            ("polyline.png",    "Polyline  [P]",         "POLYLINE"),
            ("line_dashed.png", "Polyline Dashed  [D]",  "POLYLINE_DASHED"),
            ("polycurve.png",   "Polycurve  [V]",        "POLYCURVE"),
            ("eraser.png",      "Eraser  [E]",           "ERASER"),
            ("text.png",        "Text  [T]",             "TEXT"),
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

        # Vrstvy
        for icon_name, tooltip, slot in [
            ("bring_forward.png", "Preniesť dopredu", self._bring_forward),
            ("send_backward.png", "Poslať dozadu",    self._send_backward),
        ]:
            act = QAction(_icon(self._icon_dir / icon_name), tooltip, self)
            act.setToolTip(tooltip)
            act.triggered.connect(slot)
            tb.addAction(act)

        tb.addSeparator()

        # Undo / Redo
        self._undo_act = QAction(_icon(self._icon_dir / "undo.png"), "Undo", self)
        self._undo_act.setToolTip("Späť (Ctrl+Z)")
        self._undo_act.triggered.connect(self._undo_stack.undo)
        tb.addAction(self._undo_act)

        self._redo_act = QAction(_icon(self._icon_dir / "redo.png"), "Redo", self)
        self._redo_act.setToolTip("Znova (Ctrl+Y)")
        self._redo_act.triggered.connect(self._undo_stack.redo)
        tb.addAction(self._redo_act)

    def _set_select_mode(self, mode, act_checked):
        from tools.select import SelectMode
        self._tm.set_tool("SELECT")
        self._tm.current_tool_obj.set_mode(mode)
        act_checked.setChecked(True)
        self._select_btn.setIcon(_icon(self._icon_dir / self._mode_icons[mode]))
        self._settings["select_mode"] = mode.name
        self._save_settings()

    def _init_brush_toolbar(self):
        tb = self._make_toolbar("Brush", "tb_brush")
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, tb)

        container = QWidget()
        self._brush_layout = QBoxLayout(QBoxLayout.Direction.TopToBottom)
        self._brush_layout.setContentsMargins(4, 4, 4, 4)

        self._brush_slider = QSlider(Qt.Orientation.Vertical)
        self._brush_slider.setRange(1, 30)
        self._brush_slider.setValue(self._tm.brush_size)
        self._brush_slider.setToolTip("Veľkosť štetca")
        self._brush_slider.valueChanged.connect(self._on_brush_changed)

        self._brush_label = QLabel(str(self._tm.brush_size))
        self._brush_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._brush_label.setStyleSheet(
            "background: rgba(0,0,0,160); color: white; "
            "font-weight: bold; padding: 2px; border-radius: 3px;"
        )

        self._brush_layout.addWidget(self._brush_slider)
        self._brush_layout.addWidget(self._brush_label)
        container.setLayout(self._brush_layout)
        tb.addWidget(container)
        tb.orientationChanged.connect(self._on_brush_tb_orientation)

    def _init_nav_toolbar(self):
        tb = self._make_toolbar("Navigácia", "tb_nav")
        self.addToolBar(Qt.ToolBarArea.LeftToolBarArea, tb)

        prev_act = QAction(_icon(self._icon_dir / "left.png"), "Predchádzajúci", self)
        prev_act.setToolTip("Predchádzajúci obrázok  [←]")
        prev_act.triggered.connect(self.go_prev)
        tb.addAction(prev_act)

        self._nav_label = QLabel("0 / 0")
        self._nav_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._nav_label.setMinimumWidth(60)
        tb.addWidget(self._nav_label)

        next_act = QAction(_icon(self._icon_dir / "right.png"), "Nasledujúci", self)
        next_act.setToolTip("Nasledujúci obrázok  [→]")
        next_act.triggered.connect(self.go_next)
        tb.addAction(next_act)

    # =========================================================
    # PANELY
    # =========================================================

    def _init_panels(self):
        self.text_panel = TextPanel(self)
        self.dash_panel = DashPanel(self)

    # =========================================================
    # SIGNÁLY
    # =========================================================

    def _connect_signals(self):
        self._tm.tool_changed.connect(self._on_tool_changed)
        self._undo_stack.changed.connect(self._update_undo_buttons)
        self._undo_stack.changed.connect(self._mark_dirty)

    # =========================================================
    # SIGNAL HANDLERS
    # =========================================================

    def _on_tool_changed(self, tool_name: str):
        key = tool_name if tool_name else "MOUSE"
        for name, act in self._tool_actions.items():
            act.setChecked(name == key)

        self._select_btn.setStyleSheet(
            "QToolButton { border: 2px solid #0078d4; border-radius: 4px; }"
            if tool_name == "SELECT" else ""
        )

        if tool_name == "TEXT":
            self.text_panel.disconnect_all()
            if self._tm.current_tool_obj:
                self.text_panel.connect_tool(self._tm.current_tool_obj)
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
        is_vertical = orientation == Qt.Orientation.Vertical
        self._brush_slider.setOrientation(
            Qt.Orientation.Vertical if is_vertical else Qt.Orientation.Horizontal
        )
        self._brush_layout.setDirection(
            QBoxLayout.Direction.TopToBottom if is_vertical
            else QBoxLayout.Direction.LeftToRight
        )

    def _on_yolo_toggled(self, checked: bool):
        self._yolo_auto = checked
        self._log(f"YOLO auto: {'ON' if checked else 'OFF'}")
        if checked and self._image_list:
            self._run_yolo()

    # =========================================================
    # VRSTVY
    # =========================================================

    def _bring_forward(self):
        for item in self.view.scene.selectedItems():
            item.setZValue(item.zValue() + 1)
            self._show_layer_feedback(item)

    def _send_backward(self):
        for item in self.view.scene.selectedItems():
            item.setZValue(item.zValue() - 1)
            self._show_layer_feedback(item)

    def _show_layer_feedback(self, item):
        self._hide_layer_feedback()

        label = QLabel()  # použijeme QGraphicsSimpleTextItem
        from PyQt6.QtWidgets import QGraphicsSimpleTextItem, QGraphicsRectItem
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
        self._layer_feedback_items = [label, bg]

        if self._layer_timer:
            self._layer_timer.stop()
        self._layer_timer = QTimer(self)
        self._layer_timer.setSingleShot(True)
        self._layer_timer.timeout.connect(self._hide_layer_feedback)
        self._layer_timer.start(1500)

    def _hide_layer_feedback(self):
        for item in self._layer_feedback_items:
            if item and item.scene():
                self.view.scene.removeItem(item)
        self._layer_feedback_items = []

    # =========================================================
    # NAVIGÁCIA
    # =========================================================

    def open_folder(self):
        last = QSettings().value("last_folder", "")
        folder = QFileDialog.getExistingDirectory(self, "Otvoriť priečinok", last)
        if not folder:
            return
        QSettings().setValue("last_folder", folder)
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
        self.text_panel.setVisible(False)
        self.dash_panel.setVisible(False)

        path = self._image_list[self._current_idx]
        img = load_image(path)
        if img is None:
            self._log(f"Nepodarilo sa načítať: {path.name}")
            return

        self.view.set_image(img)
        self.setWindowTitle(f"YOLO3 — {path}")
        self._nav_label.setText(f"{self._current_idx + 1} / {len(self._image_list)}")
        self._update_status_size()
        self._status_path.setText(str(path)) # aktualizuj path pre status bar
        self._mark_clean()

        if self._yolo_auto:
            self._run_yolo()

    def go_prev(self):
        if not self._confirm_discard():
            return
        if self._image_list and self._current_idx > 0:
            self._current_idx -= 1
            self._show_image()

    def go_next(self):
        if not self._confirm_discard():
            return
        if self._image_list and self._current_idx < len(self._image_list) - 1:
            self._current_idx += 1
            self._show_image()

    # =========================================================
    # UKLADANIE
    # =========================================================

    def save_image(self):
        if not self._image_list:
            self._log("Žiadny obrázok na uloženie")
            return

        path = self._image_list[self._current_idx]
        save_path = self._resolve_save_path(path)
        if not save_path:
            return

        fmt = self._settings.get("save_format", "jpg")
        save_path = save_path.with_suffix(f".{fmt}")

        img = self.view.render_to_image()
        if img is None:
            self._log("Render zlyhal")
            return

        ok = (
            img.save(str(save_path), "JPEG", self._settings.get("jpeg_quality", 95))
            if fmt == "jpg"
            else img.save(str(save_path), "PNG")
        )

        if ok:
            self._log(f"Uložené: {save_path}")
            self._mark_clean()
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
        else:
            folder = src.parent / src.parent.name
            folder.mkdir(exist_ok=True)
            return folder / src.name

    # =========================================================
    # NASTAVENIA
    # =========================================================

    def _open_settings(self):
        dlg = SettingsDialog(self, settings=self._settings, tool_manager=self._tm)
        if dlg.exec():
            self._settings = dlg.get_settings()
            self._apply_settings()
            self._save_settings()
            self._log("Nastavenia uložené")

    def _save_settings(self):
        QSettings().setValue("app_settings", self._settings)

    def _load_settings(self):
        saved = QSettings().value("app_settings")
        self._settings = {**SETTINGS_DEFAULTS, **(saved or {})}

    # =========================================================
    # YOLO
    # =========================================================

    def _get_detector(self):
        if self._detector is None:
            from yolo.detector import YoloDetector
            self._detector = YoloDetector(self._model_path)
        return self._detector

    def _run_yolo(self):
        if not self._image_list:
            return

        from items.yolo_box import YoloBox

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
            detections = self._get_detector().detect(
                img, conf_threshold=self._settings.get("yolo_conf", 0.25)
            )
        except Exception as e:
            self._log(f"YOLO chyba: {e}")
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
    # DIRTY FLAG — sledovanie neuložených zmien
    # =========================================================

    def _mark_dirty(self):
        if self._undo_stack.undo_count != self._clean_undo_count:
            if not self._dirty:
                self._dirty = True
                self.setWindowTitle(self.windowTitle() + " *")
        else:
            self._mark_clean()

    def _mark_clean(self):
        self._dirty = False
        self._clean_undo_count = self._undo_stack.undo_count
        if self._image_list:
            self.setWindowTitle(f"YOLO3 — {self._image_list[self._current_idx]}")

    def _confirm_discard(self) -> bool:
        if not self._dirty:
            return True
        reply = QMessageBox.question(
            self,
            "Neuložené zmeny",
            "Máte neuložené zmeny. Chcete ich uložiť pred pokračovaním?",
            QMessageBox.StandardButton.Save |
            QMessageBox.StandardButton.Discard |
            QMessageBox.StandardButton.Cancel,
        )
        if reply == QMessageBox.StandardButton.Save:
            self.save_image()
            return True
        return reply == QMessageBox.StandardButton.Discard

    # =========================================================
    # STATUS BAR
    # =========================================================

    def _init_status_bar(self):
        sb = self.statusBar()
        self._status_tool = QLabel("Nástroj: Mouse")
        self._status_zoom = QLabel("Zoom: 100%")
        self._status_coords = QLabel("X: 0  Y: 0")
        self._status_size = QLabel("")
        self._status_path = QLabel("")

        # Ľavá strana — nástroj, zoom, súradnice, rozmery
        for lbl in (self._status_tool, self._status_zoom,
                    self._status_coords, self._status_size):
            lbl.setMinimumWidth(140)
            sb.addWidget(lbl)

        #  Cesta k súboru
        sb.addWidget(self._status_path)
        # pripoj signál na aktualizáciu súradníc
        self.view.mouse_moved.connect(self._update_status_coords)

    def _update_status_tool(self, tool_name: str):
        self._status_tool.setText(f"Nástroj: {tool_name or 'Mouse'}")

    def _update_status_coords(self, scene_pos):
        self._status_coords.setText(f"X: {int(scene_pos.x())}  Y: {int(scene_pos.y())}")
        self._status_zoom.setText(f"Zoom: {int(self.view.transform().m11() * 100)}%")

    def _update_status_size(self):
        if self.view.pixmap_item:
            px = self.view.pixmap_item.pixmap()
            self._status_size.setText(f"{px.width()} × {px.height()} px")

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
        if not self._confirm_discard():
            event.ignore()
            return
        s = QSettings()
        s.setValue("geometry", self.saveGeometry())
        s.setValue("windowState", self.saveState())
        self._save_settings()
        super().closeEvent(event)