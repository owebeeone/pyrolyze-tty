"""One helper per Windows session so native handles die with the shell."""
import json
import sys
from contextlib import contextmanager
from pathlib import Path

from PySide6.QtCore import QProcess, QTimer


class ConPTY:
    def __init__(self, grid):
        self.grid = grid
        self.process = QProcess()
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.ForwardedErrorChannel)
        self.timer = QTimer()
        self.timer.timeout.connect(self.drain)
        self.returncode = None

    def start(self, shell):
        helper = Path(__file__).with_name("_conpty.py")
        cols, rows = self.grid.terminal.size
        self.process.start(sys.executable, ["-I", "-u", str(helper), shell or "powershell",
                                            str(cols), str(rows)])
        if not self.process.waitForStarted(5000):
            raise OSError(self.process.errorString())
        self.grid.input_bytes.connect(self.send)
        self.grid.size_changed.connect(self.resize)
        self.timer.start(16)

    def command(self, value):
        # Newline-delimited JSON keeps resize messages in order with user input.
        if self.process.state() == QProcess.ProcessState.Running:
            self.process.write((json.dumps(value) + "\n").encode("ascii"))

    def send(self, data):
        if data:
            self.command(data.decode("utf-8"))

    def resize(self, cols, rows):
        self.command([cols, rows])

    def poll(self):
        if self.process.state() == QProcess.ProcessState.NotRunning:
            self.returncode = self.process.exitCode()
        return self.returncode

    def drain(self):
        data = bytes(self.process.readAllStandardOutput())
        if data:
            self.grid.feed(data)
        if self.poll() is not None:
            self.timer.stop()
            self.grid.window().close()

    def close(self):
        self.timer.stop()
        self.grid.input_bytes.disconnect(self.send)
        self.grid.size_changed.disconnect(self.resize)
        self.process.closeWriteChannel()
        if self.poll() is None and not self.process.waitForFinished(3000):
            self.process.kill()
            self.process.waitForFinished(2000)
            raise RuntimeError("ConPTY helper failed to stop")
        self.poll()


@contextmanager
def connect(grid, shell):
    child = ConPTY(grid)
    child.start(shell)
    try:
        yield child
    finally:
        child.close()
