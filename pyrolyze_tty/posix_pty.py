"""POSIX controlling terminal and nonblocking Qt I/O."""
import errno
import os
import pty
import shutil
import subprocess
import sys
import termios
from contextlib import contextmanager

from PySide6.QtCore import QSocketNotifier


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
        # PTYs can return only a kilobyte per read. Paint one snapshot per
        # bounded batch while leaving time for keyboard and resize events.
        data = bytearray()
        eof = False
        while len(data) < 65536:
            try:
                chunk = os.read(self.fd, 65536 - len(data))
            except BlockingIOError:
                break
            except OSError as exc:
                if exc.errno != errno.EIO:
                    raise
                chunk = b""
            if not chunk:
                eof = True
                break
            data.extend(chunk)
        if data:
            self.grid.feed(bytes(data))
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
    # Set the controlling terminal in a fresh interpreter, avoiding Python
    # callbacks between fork and exec in the GUI process.
    shell = shutil.which(shell) if shell else shutil.which("zsh") or shutil.which("sh")
    if not shell:
        raise FileNotFoundError("No supported shell found")
    master, slave = pty.openpty()
    try:
        os.set_blocking(master, False)
        termios.tcsetwinsize(slave, grid.terminal.size[::-1])
        child = subprocess.Popen(
            [sys.executable, "-S", "-c",
             "import os, sys; os.login_tty(int(sys.argv[1])); os.execv(sys.argv[2], sys.argv[2:])",
             str(slave), shell, "-fi" if shell.endswith("zsh") else "-i"],
            pass_fds=(slave,),
            env=dict(os.environ, TERM="xterm-256color", PS1="%F{cyan}%1~%f %# " if shell.endswith("zsh") else "tty $ "),
        )
    except BaseException:
        os.close(master)
        raise
    finally:
        os.close(slave)
    try:
        transport = Transport(grid, master)
        try:
            yield child
        finally:
            transport.close()
    finally:
        os.close(master)
        try:
            child.wait(timeout=1)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()
