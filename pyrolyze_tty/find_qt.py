"""Qt adapter for the PyRolyze Find window and terminal rule menu."""

from pyrolyze.api import UIElement as E
from pyrolyze_qt6.engine import PySide6WidgetEngine
from pyrolyze_qt6.generated_library import PySide6UiLibrary as QtUI
from PySide6.QtCore import QEvent, QObject, QPoint, Qt
from PySide6.QtWidgets import QComboBox, QLabel, QLineEdit, QPushButton


class Controls(QObject):
    def __init__(self, panel):
        super().__init__()
        self.panel = panel
        self.engine = PySide6WidgetEngine(QtUI.WIDGET_SPECS)
        buttons = {
            "Previous": lambda: panel.step(-1),
            "Next": lambda: panel.step(1),
            "+": panel.add,
            "Remove": panel.remove,
            "Clear all": panel.clear,
            "Close": panel.close,
        }

        def button(label):
            return E("QPushButton", {"text": label})

        def combo(name):
            return E("QComboBox", {"objectName": name, "accessibleName": name})

        def row(*children):
            return E("QHBoxLayout", {}, children)

        layout = E(
            "QVBoxLayout",
            {},
            (
                row(
                    E("QLineEdit", {"placeholderText": "Find in terminal…"}),
                    button("Previous"),
                    button("Next"),
                ),
                row(combo("term"), combo("color"), button("+"), button("Remove")),
                row(combo("pane"), combo("scope"), button("Clear all"), button("Close")),
                E("QLabel", {"text": "0 matches"}),
            ),
        )
        self.node = self.engine.mount(E("QWidget", {"windowTitle": "Find"}, (layout,)))
        self.window = self.node.widget
        self.window.setParent(panel.grid.window(), Qt.WindowType.Tool)
        self.window.installEventFilter(self)
        self.entry = self.window.findChild(QLineEdit)
        self.entry.installEventFilter(self)
        self.entry.textEdited.connect(panel.edit)
        self.label = self.window.findChild(QLabel)
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setWordWrap(True)
        self.combos = {}
        for combo in self.window.findChildren(QComboBox):
            name = combo.objectName()
            self.combos[name] = combo
            combo.setMinimumContentsLength(10)
            combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            combo.activated.connect(lambda i, name=name: panel.select(name, i))
        for b in self.window.findChildren(QPushButton):
            callback = buttons[b.text()]
            b.clicked.connect(lambda checked=False, callback=callback: callback())
        self.window.resize(480, 155)
        self.window.show()

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Close and not self.panel.closed:
            event.ignore()
            self.panel.close()
            return True
        if event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                self.panel.close()
                return True
            if event.key() in (Qt.Key.Key_Enter, Qt.Key.Key_Return):
                self.panel.step(-1 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1)
                return True
        return False

    def focus(self):
        self.window.raise_()
        self.window.activateWindow()
        self.entry.setFocus()

    def query(self):
        return self.entry.text()

    def text(self, value):
        self.entry.setText(value)
        self.entry.selectAll()

    def options(self, name, labels, index):
        box = self.combos[name]
        if labels != [box.itemText(i) for i in range(box.count())]:
            box.clear()
            box.addItems(labels)
        box.setCurrentIndex(index)

    def status(self, text):
        self.label.setText(text)

    def close(self):
        self.window.hide()
        self.window.removeEventFilter(self)
        self.entry.removeEventFilter(self)
        self.engine.unmount(self.node)


def menu(grid, point, title, actions, choose):
    engine = PySide6WidgetEngine(QtUI.WIDGET_SPECS)
    items = [E("QAction", {"text": title.replace("&", "&&"), "enabled": False})]
    items.extend(E("QAction", {"text": label}) for label, _ in actions.values())
    node = engine.mount(E("QMenu", {}, tuple(items)))
    popup = node.widget
    try:
        grid.retire_input()
        choices = dict(zip(popup.actions()[1:], actions))
        selected = popup.exec(grid.mapToGlobal(QPoint(*point) + QPoint(grid.padding, grid.padding)))
        choose(choices.get(selected))
    finally:
        engine.unmount(node)
