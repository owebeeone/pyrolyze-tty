#@pyrolyze
"""Dockable Tk terminal."""
from pyrolyze.api import mount, pyrolyze, use_memo, use_state
from pyrolyze_tk.generated_library import TkinterUiLibrary as Tk

from .gryth_view import PaneGeometry, ScrollingPane
from .tk_ui import TerminalSurface, terminal_view
from .tk_widget import TkTerminalWidget


class PaneGrid(PaneGeometry, TkTerminalWidget):
    pass


class Surface(ScrollingPane, TerminalSurface):
    widget_type = PaneGrid

    def __init__(self, tab, shell, window):
        super().__init__(shell.terminal)
        self.tab, self.shell, self.window = tab, shell, window

    def attach(self, frame, menu):
        super().attach(frame, menu)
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

    def detach(self, frame):
        grid = getattr(self, "grid", None)
        if grid is not None:
            self.shell.detach(grid)


@pyrolyze
def pane(tab, shell):
    window, set_window = use_state(None)
    with Tk.CTtkFrame(on_mount=lambda frame: set_window(frame.winfo_toplevel())):
        if window is not None:
            surface = use_memo(lambda: Surface(tab, shell, window), deps=(tab, shell, window))
            with mount(Tk.mounts.pack(fill="both", expand=True)):
                terminal_view(surface, None)
