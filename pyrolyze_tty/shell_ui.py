#@pyrolyze
"""PyRolyze components for the Qt terminal and its per-window popup."""
from functools import partial
from pyrolyze.unified.context_keys import UNIFIED_THEME
from pyrolyze.api import app_context_override, use_app_context, use_state, keyed, mount, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from PySide6.QtCore import QMargins, QSignalBlocker, Qt as NativeQt
from PySide6.QtGui import QActionGroup, QFontDatabase
from PySide6.QtWidgets import QVBoxLayout

from .controller import Action, Command
from .menu import EDIT_ITEMS, SCALE_ITEMS, presentation
from .theme import bind_theme
from .core import ResizeMode, font_choices
from .widget import TerminalWidget, default_font


@pyrolyze
def terminal_menu(surface, choose_theme):
    theme = use_app_context(UNIFIED_THEME)
    families = font_choices(default_font().family(), QFontDatabase.families())
    with Qt.CQAction("Terminal", objectName="terminalAction"):
        with Qt.CQMenu("Terminal", on_mount=surface.mount_menu, on_aboutToShow=surface.prepare_menu):
            with mount(Qt.mounts.action):
                for action, label in keyed(EDIT_ITEMS, key=lambda item: item[0].name):
                    Qt.CQAction(label, enabled=action != Action.COPY,
                                 on_mount=partial(surface.mount_command, action),
                                 on_triggered=partial(surface.invoke, action))
                Qt.CQAction("", separator=True)
                for family in keyed(families, key=lambda name: name):
                    Qt.CQAction(family, checkable=True, checked=family == families[0],
                                 on_triggered=partial(surface.set_font, family))
                Qt.CQAction("", separator=True)
                for action, label in keyed(SCALE_ITEMS, key=lambda item: item[0].name):
                    Qt.CQAction(label, on_mount=partial(surface.mount_command, action),
                                 on_triggered=partial(surface.invoke, action))
                Qt.CQAction("", separator=True)
                Qt.CQAction("Light", checkable=True, checked=theme == "light",
                             on_triggered=partial(surface.request_theme, choose_theme, "light"))
                Qt.CQAction("Dark", checkable=True, checked=theme == "dark",
                             on_triggered=partial(surface.request_theme, choose_theme, "dark"))
                Qt.CQAction("", separator=True)
                for mode in keyed(tuple(ResizeMode), key=lambda item: item.name):
                    Qt.CQAction(mode.label, checkable=True, checked=mode == ResizeMode.PAUSE,
                                 on_triggered=partial(surface.set_mode, mode))


@pyrolyze
def shell_window(surface):
    theme, choose_theme = use_state(surface.theme)
    with app_context_override[UNIFIED_THEME](theme):
        terminal_view(surface, choose_theme)


@pyrolyze
def terminal_view(surface, choose_theme):
    bind_theme(surface)
    with Qt.CQMainWindow(windowTitle="PyRolyze TTY", minimumWidth=360, minimumHeight=180):
        with Qt.CQWidget(objectName="terminalHost"):
            with Qt.CQHBoxLayout(contentsMargins=QMargins(), spacing=0):
                Qt.CQWidget(objectName="terminalSurface", on_mount=surface.attach,
                            on_unmount=surface.detach)
                Qt.CQScrollBar(orientation=NativeQt.Orientation.Vertical, objectName="terminalScroll",
                                on_mount=surface.mount_bar, on_valueChanged=surface.scroll)
        with mount(Qt.mounts.action):
            terminal_menu(surface, choose_theme)


class TerminalSurface:
    widget_type = TerminalWidget

    def __init__(self, terminal, theme="dark"):
        self.theme = theme
        self.terminal = terminal
        self.commands = {}

    def attach(self, container):
        # Only PyRolyze children belong in the reconciled horizontal layout.
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        self.grid = self.widget_type(self.terminal)
        layout.addWidget(self.grid)
        self.grid.set_theme(self.theme)
        self.grid.setContextMenuPolicy(NativeQt.ContextMenuPolicy.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self.popup)

    def mount_bar(self, bar):
        self.bar = bar
        self.grid.on_scroll = self.sync_bar
        self.sync_bar(self.grid.scroll_state)

    def sync_bar(self, state):
        with QSignalBlocker(self.bar):
            self.bar.setRange(0, state.bottom)
            self.bar.setPageStep(state.visible)
            self.bar.setValue(state.offset)

    def scroll(self, row):
        self.grid.scroll_to(row)

    def detach(self, container):
        self.grid.detach()

    def mount_menu(self, menu):
        self.menu = menu
        group = QActionGroup(menu)
        for action in menu.actions():
            if action.isSeparator():
                group = QActionGroup(menu)
            else:
                group.addAction(action)

    def mount_command(self, action, item):
        self.commands[action] = item

    def invoke(self, action):
        if action == Action.PASTE:
            self.grid.setFocus()
        self.grid.request(Command(action))

    def prepare_menu(self):
        for action, label in EDIT_ITEMS + SCALE_ITEMS:
            item = self.commands[action]
            text, enabled, accelerator = presentation(self.grid, action, label)
            # The controller owns keyboard dispatch. Only display the shortcut.
            item.setText(f"{text}\t{accelerator}" if accelerator else text)
            item.setEnabled(enabled)

    def popup(self, pos):
        self.grid.request_context(pos, self.menu)

    def set_theme(self, theme):
        self.theme = theme
        if hasattr(self, "grid"):
            self.grid.set_theme(theme)

    def request_theme(self, choose_theme, theme):
        self.grid.choose_theme = choose_theme
        self.grid.request(Command(Action.THEME, theme))

    def set_font(self, family):
        self.grid.request(Command(Action.FAMILY, family))

    def set_mode(self, mode):
        self.grid.request(Command(Action.RESIZE_MODE, mode))
