from PyQt6.QtGui import QShortcut, QKeySequence
from PyQt6.QtCore import Qt


def register_shortcuts(main_window):
    """
    Registruje všetky klávesové skratky aplikácie.
    Volá sa po inicializácii MainWindow.
    """
    tm = main_window.view.tool_manager
    view = main_window.view

    _shortcuts = []

    def add(key: str, callback):
        sc = QShortcut(QKeySequence(key), main_window)
        sc.setContext(Qt.ShortcutContext.ApplicationShortcut)
        sc.activated.connect(callback)
        _shortcuts.append(sc)

    def _delete_selected(tm):
        from items.bezier_point import BezierPoint
        scene = tm.view.scene
        for item in scene.selectedItems():
            if not isinstance(item, BezierPoint):
                scene.removeItem(item)

    # ---- Nástroje ----
    def set_tool(name):
        tm.set_tool(name)
        # tool_changed signál sa postará o highlight — žiadny ďalší kód tu

    add("M",      lambda: set_tool(None))
    add("Escape", lambda: set_tool(None))
    add("C",      lambda: set_tool("PENCIL"))
    add("E",      lambda: set_tool("ERASER"))
    add("L",      lambda: set_tool("LINE"))
    add("P",      lambda: set_tool("POLYLINE"))
    add("D",      lambda: set_tool("POLYLINE_DASHED"))
    add("V",      lambda: set_tool("POLYCURVE"))
    add("T",      lambda: set_tool("TEXT"))
    add("S",      lambda: set_tool("SELECT"))

    # ---- Akcie ----
    add("Ctrl+Z", view.tool_manager.undo_stack.undo)
    add("Ctrl+Y", view.tool_manager.undo_stack.redo)
    add("Ctrl+O", main_window.open_folder)
    add("Ctrl+S", main_window.save_image)
    add("Space",  view.fit_image)
    add("Delete", lambda: _delete_selected(tm))
    add("Left", main_window.go_prev)
    add("Right", main_window.go_next)

    # Ulož referenciu aby GC nezmazal skratky
    main_window._shortcuts = _shortcuts
