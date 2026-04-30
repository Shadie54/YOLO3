from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtWidgets import QGraphicsItem


class UndoStack(QObject):
    """
    Správa histórie kresliacich akcií.
    Každá položka je QGraphicsItem pridaný do scény.
    Undo = skryje/odstráni položku zo scény.
    Redo = vráti ju späť.
    """

    # Signál vyvolaný pri každej zmene — GUI môže reagovať (napr. enable/disable tlačidlá)
    changed = pyqtSignal()

    MAX_HISTORY = 100

    def __init__(self, scene, parent=None):
        super().__init__(parent)
        self._scene = scene
        self._undo: list[QGraphicsItem] = []
        self._redo: list[QGraphicsItem] = []

    # ---------- PUBLIC API ----------

    def push(self, item: QGraphicsItem):
        """Zaregistruj novú akciu. Vymaže redo históriu."""
        self._undo.append(item)
        self._redo.clear()

        # Limitujeme históriu
        if len(self._undo) > self.MAX_HISTORY:
            self._undo.pop(0)

        self.changed.emit()

    def undo(self):
        if not self._undo:
            return
        item = self._undo.pop()
        self._redo.append(item)
        try:
            if item.scene():
                self._scene.removeItem(item)
        except RuntimeError:
            pass
        self.changed.emit()

    def redo(self):
        if not self._redo:
            return
        item = self._redo.pop()
        self._undo.append(item)
        try:
            if not item.scene():
                self._scene.addItem(item)
        except RuntimeError:
            pass
        self.changed.emit()

    def clear(self):
        """Vymaž celú históriu — volá sa pri otvorení nového obrázka."""
        self._undo.clear()
        self._redo.clear()
        self.changed.emit()

    # ---------- PROPERTIES ----------

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    @property
    def undo_count(self) -> int:
        return len(self._undo)