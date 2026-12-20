import sys
from contextlib import contextmanager

import pyrolyze  # Install the component import hook before importing shell_ui.
from pyrolyze_qt6.native_host import mount_root

from . import Terminal
from .shell_ui import TerminalSurface, shell_window

if sys.platform == "win32":
    from .windows_pty import connect
else:
    from .posix_pty import connect


@contextmanager
def session(shell=None, *, theme="dark"):
    with Terminal(cols=80, rows=18) as terminal:
        surface = TerminalSurface(terminal, theme)
        root = mount_root(shell_window, surface)
        try:
            grid = surface.grid
            root.widget.resize(grid.width() + surface.bar.sizeHint().width(), grid.height())
            root.widget.show()
            grid.setFocus()
            with connect(grid, shell) as child:
                yield root, grid, child
        finally:
            root.close()


def run(shell):
    with session(shell) as (root, grid, child):
        result = root.host.exec()
        return result or child.poll() or 0
