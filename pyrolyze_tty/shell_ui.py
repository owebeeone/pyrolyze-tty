#@pyrolyze
"""PyRolyze components for the Qt terminal and its per-window popup."""
from functools import partial
from pyrolyze.unified.context_keys import UNIFIED_THEME
from pyrolyze.api import app_context_override, keyed, mount, pyrolyze
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt
from PySide6.QtCore import QMargins, QSignalBlocker, Qt as NativeQt
from PySide6.QtGui import QActionGroup, QFontDatabase

from .theme import bind_theme
from .core import ResizeMode, font_choices
from .widget import TerminalWidget, default_font


@pyrolyze
def terminal_menu(surface):
    families = font_choices(default_font().family(), QFontDatabase.families())
    with Qt.CQAction("Terminal", objectName="terminalAction"):
        with Qt.CQMenu("Terminal", on_mount=surface.mount_menu):
            with mount(Qt.mounts.action):
                Qt.CQAction("Copy", on_triggered=surface.copy)
                Qt.CQAction("Paste", on_triggered=surface.paste)
                Qt.CQAction("", separator=True)
                for family in keyed(families, key=lambda name: name):
                    Qt.CQAction(family, checkable=True, checked=family == families[0],
                                 on_triggered=partial(surface.set_font, family))
                Qt.CQAction("", separator=True)
                for mode in keyed(tuple(ResizeMode), key=lambda item: item.name):
                    Qt.CQAction(mode.label, checkable=True, checked=mode == ResizeMode.PAUSE,
                                 on_triggered=partial(surface.set_mode, mode))


@pyrolyze
def shell_window(surface):
    with app_context_override[UNIFIED_THEME](surface.theme):
        terminal_view(surface)


@pyrolyze
def terminal_view(surface):
    bind_theme(surface)
    with Qt.CQMainWindow(windowTitle="PyRolyze TTY", minimumWidth=360, minimumHeight=180):
        with Qt.CQWidget(objectName="terminalHost"):
            with Qt.CQHBoxLayout(contentsMargins=QMargins(), spacing=0, on_mount=surface.attach,
                                  on_unmount=surface.detach):
                Qt.CQScrollBar(orientation=NativeQt.Orientation.Vertical, objectName="terminalScroll",
                                on_mount=surface.mount_bar, on_valueChanged=surface.scroll)
        with mount(Qt.mounts.action):
            terminal_menu(surface)


class TerminalSurface:
    def __init__(self, terminal, theme="dark"):
        self.theme = theme
        self.terminal = terminal

    def attach(self, layout):
        self.grid = TerminalWidget(self.terminal)
        layout.insertWidget(0, self.grid, 1)
        self.grid.on_scroll = self.sync_bar
        self.grid.set_theme(self.theme)
        self.grid.setContextMenuPolicy(NativeQt.ContextMenuPolicy.CustomContextMenu)
        self.grid.customContextMenuRequested.connect(self.popup)

    def mount_bar(self, bar):
        self.bar = bar

    def sync_bar(self, state):
        with QSignalBlocker(self.bar):
            self.bar.setRange(0, state.bottom)
            self.bar.setPageStep(state.visible)
            self.bar.setValue(state.offset)

    def scroll(self, row):
        self.grid.scroll_to(row)

    def detach(self, layout):
        self.grid.detach()

    def mount_menu(self, menu):
        self.menu = menu
        group = QActionGroup(menu)
        for action in menu.actions():
            if action.isSeparator():
                group = QActionGroup(menu)
            else:
                group.addAction(action)

    def popup(self, pos):
        self.menu.popup(self.grid.mapToGlobal(pos))

    def set_theme(self, theme):
        self.theme = theme
        if hasattr(self, "grid"):
            self.grid.set_theme(theme)

    def copy(self):
        self.grid.copy()

    def paste(self):
        self.grid.paste()

    def set_font(self, family):
        self.grid.set_font_family(family)

    def set_mode(self, mode):
        self.grid.resize_mode = mode
