#@pyrolyze
"""Dockable Tk terminal."""
from pyrolyze.api import pyrolyze, use_memo

from .gryth_view import PaneGeometry, ScrollingPane
from .tk_ui import TerminalSurface, terminal_view
from .tk_widget import TkTerminalWidget


class PaneGrid(PaneGeometry, TkTerminalWidget):
    pass


class Surface(ScrollingPane, TerminalSurface):
    widget_type = PaneGrid

    def __init__(self, tab, shell):
        super().__init__(shell.terminal)
        self.tab, self.shell = tab, shell

    def attach(self, frame):
        super().attach(frame)
        self.grid.scrollbar = self.bar
        shell = self.shell
        self.grid.on_input = shell.send
        shell.attach(self.grid, self.tab)
        if self.tab.read(self.tab.keys.FOCUSED):
            self.grid.canvas.focus_set()
        if shell.timer is None:
            root = frame.nametowidget(".")

            def pump():
                shell.poll()
                if not shell.closed and not shell.finished:
                    shell.timer = root.after(16, pump)

            shell.timer = root.after(16, pump)
            shell.stack.callback(lambda: root.after_cancel(shell.timer))

    def detach_grid(self, grid):
        self.shell.detach(grid)


@pyrolyze
def pane(tab, shell):
    surface = use_memo(lambda: Surface(tab, shell), deps=(tab, shell))
    terminal_view(surface, None)
