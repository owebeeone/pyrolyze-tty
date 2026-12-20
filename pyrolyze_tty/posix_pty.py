"""POSIX controlling terminal and nonblocking Qt I/O."""
import os
import termios
from contextlib import contextmanager

from PySide6.QtCore import QSocketNotifier

from .posix_session import read_output, spawn


class Transport:
    def __init__(self, grid, fd):
        self.grid = grid
        self.fd = fd
        self.reader = QSocketNotifier(fd, QSocketNotifier.Type.Read, grid)
        self.reader.activated.connect(self.receive)
        self.writer = QSocketNotifier(fd, QSocketNotifier.Type.Write, grid)
        self.writer.setEnabled(False)
        self.writer.activated.connect(self.flush_input)
        self.pending = bytearray()
        grid.input_bytes.connect(self.send)
        grid.size_changed.connect(self.resize_pty)

    def resize_pty(self, cols, rows):
        termios.tcsetwinsize(self.fd, (rows, cols))

    def receive(self):
        data, eof = read_output(self.fd)
        if data:
            self.grid.feed(data)
        if eof:
            self.reader.setEnabled(False)
            self.grid.window().close()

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
            self.grid.window().close()
            return
        del self.pending[:count]
        self.writer.setEnabled(bool(self.pending))

    def close(self):
        self.grid.input_bytes.disconnect(self.send)
        self.grid.size_changed.disconnect(self.resize_pty)
        self.reader.setEnabled(False)
        self.writer.setEnabled(False)


@contextmanager
def connect(grid, shell):
    with spawn(grid.terminal.size, shell) as (child, master):
        transport = Transport(grid, master)
        try:
            yield child
        finally:
            transport.close()
