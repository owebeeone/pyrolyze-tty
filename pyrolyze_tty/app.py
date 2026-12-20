"""Local macOS PTY demo hosted by PyRolyze Qt6."""
import argparse
import errno
import os
import pty
import shutil
import subprocess
import sys
import termios
from contextlib import contextmanager

import pyrolyze  # Install the component import hook before importing shell_ui.
from pyrolyze_qt6.native_host import mount_root
from PySide6.QtCore import QSocketNotifier
from PySide6.QtWidgets import QVBoxLayout

from . import Terminal, TerminalWidget
from .shell_ui import shell_window


class Console(TerminalWidget):
    def __init__(self, terminal, fd):
        super().__init__(terminal)
        self.fd = fd
        self.reader = QSocketNotifier(fd, QSocketNotifier.Type.Read, self)
        self.reader.activated.connect(self.receive)
        self.writer = QSocketNotifier(fd, QSocketNotifier.Type.Write, self)
        self.writer.setEnabled(False)
        self.writer.activated.connect(self.flush_input)
        self.pending = bytearray()
        self.input_bytes.connect(self.send)
        self.size_changed.connect(self.resize_pty)

    def resize_pty(self, cols, rows):
        termios.tcsetwinsize(self.fd, (rows, cols))

    def receive(self):
        try:
            data = os.read(self.fd, 65536)
        except BlockingIOError:
            return
        except OSError as exc:
            if exc.errno != errno.EIO:
                raise
            data = b""
        if data:
            self.feed(data)
        else:
            self.reader.setEnabled(False)
            self.window().close()

    def send(self, data):
        self.pending.extend(data)
        self.writer.setEnabled(True)

    def flush_input(self):
        try:
            count = os.write(self.fd, self.pending)
        except BlockingIOError:
            return
        except OSError:
            self.writer.setEnabled(False)
            self.window().close()
            return
        del self.pending[:count]
        self.writer.setEnabled(bool(self.pending))

    def detach(self):
        self.reader.setEnabled(False)
        self.writer.setEnabled(False)
        super().detach()


@contextmanager
def session():
    # Set the controlling terminal in a fresh interpreter, avoiding Python
    # callbacks between fork and exec in the GUI process.
    shell = shutil.which("zsh") or shutil.which("sh")
    master, slave = pty.openpty()
    try:
        os.set_blocking(master, False)
        termios.tcsetwinsize(slave, (18, 80))
        child = subprocess.Popen(
            [sys.executable, "-S", "-c",
             "import os, sys; os.login_tty(int(sys.argv[1])); os.execv(sys.argv[2], sys.argv[2:])",
             str(slave), shell, "-fi"],
            pass_fds=(slave,),
            env=dict(os.environ, TERM="xterm-256color", PS1="%F{cyan}%1~%f %# " if shell.endswith("zsh") else "tty $ "),
        )
    except BaseException:
        os.close(master)
        raise
    finally:
        os.close(slave)
    try:
        with Terminal(cols=80, rows=18) as terminal:
            root = mount_root(shell_window)
            try:
                grid = Console(terminal, master)
                layout = QVBoxLayout(root.widget.centralWidget())
                layout.setContentsMargins(0, 0, 0, 0)
                root.widget.resize(grid.size())
                layout.addWidget(grid)
                root.widget.show()
                grid.setFocus()
                try:
                    yield root, grid, child
                finally:
                    grid.detach()
            finally:
                root.close()
    finally:
        os.close(master)
        try:
            child.wait(timeout=1)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    with session() as (root, grid, child):
        return root.host.exec()
