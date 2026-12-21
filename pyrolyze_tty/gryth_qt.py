#@pyrolyze
"""Dockable Qt terminal."""
from PySide6.QtCore import QMargins, QTimer, Qt as NativeQt
from pyrolyze.api import mount, pyrolyze, use_memo
from pyrolyze_qt6.generated_library import PySide6UiLibrary as Qt

from .gryth_view import PaneGeometry, ScrollingPane
from .shell_ui import TerminalSurface, terminal_menu
from .widget import TerminalWidget


class PaneGrid(PaneGeometry, TerminalWidget):
    pass


class Surface(ScrollingPane, TerminalSurface):
    widget_type = PaneGrid

    def __init__(self, tab, shell):
        super().__init__(shell.terminal)
        self.tab, self.shell = tab, shell

    def attach(self, container):
        super().attach(container)
        self.grid.input_bytes.connect(self.shell.send)
        self.shell.attach(self.grid, self.tab)
        if self.tab.read(self.tab.keys.FOCUSED):
            self.grid.setFocus()
        if self.shell.timer is None:
            timer = self.shell.timer = QTimer()
            shell = self.shell

            def pump():
                shell.poll()
                if shell.finished or shell.closed:
                    timer.stop()

            timer.timeout.connect(pump)
            timer.start(16)
            self.shell.stack.callback(timer.stop)

    def detach(self, container):
        grid = getattr(self, "grid", None)
        if grid is not None:
            self.shell.detach(grid)


@pyrolyze
def pane(tab, shell):
    surface = use_memo(lambda: Surface(tab, shell), deps=(tab, shell))
    with Qt.CQWidget():
        with Qt.CQHBoxLayout(contentsMargins=QMargins(), spacing=0):
            Qt.CQWidget(on_mount=surface.attach, on_unmount=surface.detach)
            Qt.CQScrollBar(orientation=NativeQt.Orientation.Vertical, on_mount=surface.mount_bar,
                            on_unmount=surface.unmount_bar)
        with mount(Qt.mounts.action):
            terminal_menu(surface, None)
