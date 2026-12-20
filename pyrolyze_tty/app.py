"""Run a local interactive shell in PyRolyze Qt 6."""
import argparse
import sys
from contextlib import contextmanager

import pyrolyze  # Install the component import hook before importing shell_ui.
from pyrolyze_qt6.native_host import mount_root
from PySide6.QtWidgets import QVBoxLayout

from . import Terminal, TerminalWidget
from .shell_ui import shell_window

if sys.platform == "win32":
    from .windows_pty import connect
    SHELLS = ("powershell", "cmd")
else:
    from .posix_pty import connect
    SHELLS = ("zsh", "sh")


@contextmanager
def session(shell=None):
    with Terminal(cols=80, rows=18) as terminal:
        root = mount_root(shell_window)
        try:
            grid = TerminalWidget(terminal)
            layout = QVBoxLayout(root.widget.centralWidget())
            layout.setContentsMargins(0, 0, 0, 0)
            root.widget.resize(grid.size())
            layout.addWidget(grid)
            root.widget.show()
            grid.setFocus()
            try:
                with connect(grid, shell) as child:
                    yield root, grid, child
            finally:
                grid.detach()
        finally:
            root.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shell", choices=SHELLS)
    args = parser.parse_args()
    with session(args.shell) as (root, grid, child):
        result = root.host.exec()
        # Propagate a shell or helper failure, but leave window close successful.
        return result or child.poll() or 0
