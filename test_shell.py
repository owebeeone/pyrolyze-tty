import shutil
import subprocess
import sys
import time
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from pyrolyze_tty import Terminal, TerminalWidget
from pyrolyze_tty.app import session

WINDOWS = sys.platform == "win32"


def wait_until(condition):
    deadline = time.monotonic() + 12
    while not condition():
        if time.monotonic() > deadline:
            raise AssertionError("Timed out waiting for terminal state")
        QTest.qWait(25)


def enter(grid, command):
    QTest.keyClicks(grid, command)
    QTest.keyClick(grid, Qt.Key.Key_Return)


class ShellTest(unittest.TestCase):
    def test_widget_reply(self):
        app = QApplication.instance() or QApplication([])
        with Terminal(cols=80, rows=18) as terminal:
            widget = TerminalWidget(terminal)
            replies = []
            widget.input_bytes.connect(replies.append)
            try:
                widget.feed(b"\x1b[6n")
                self.assertEqual(replies, [b"\x1b[1;1R"])
            finally:
                widget.detach()
                widget.close()

    def test_interrupt(self):
        with session() as (root, grid, child):
            if WINDOWS:
                wait_until(lambda: ">" in grid.terminal.text())
                prompt = grid.terminal.text().splitlines()[-1]
                enter(grid, "Write-Output (6*7); Start-Sleep 30")
            else:
                wait_until(lambda: grid.terminal.text().strip())
                prompt = grid.terminal.text().splitlines()[-1]
                enter(grid, "echo $((6*7)) && sleep 30")
            wait_until(lambda: "42" in grid.terminal.text().splitlines())
            control = Qt.KeyboardModifier.MetaModifier if sys.platform == "darwin" else Qt.KeyboardModifier.ControlModifier
            QTest.keyClick(grid, Qt.Key.Key_C, control)
            wait_until(lambda: grid.terminal.text().endswith(prompt))
            enter(grid, "9*9" if WINDOWS else "echo $((9*9))")
            wait_until(lambda: "81" in grid.terminal.text().splitlines())

    @unittest.skipIf(WINDOWS, "POSIX shell")
    def test_shell(self):
        with session() as (root, grid, child):
            wait_until(lambda: grid.terminal.text().strip())
            self.assertTrue(grid.hasFocus())
            enter(grid, "echo $((7*6))")
            wait_until(lambda: "42" in grid.terminal.text().splitlines())
            root.widget.resize(grid.width() + 4 * grid.cw + 3, grid.height() + 2 * grid.ch + 7)
            wait_until(lambda: grid.terminal.size == (84, 20))
            image = grid.grab().toImage()
            scale = image.devicePixelRatio()
            right, bottom = 24 + 84 * grid.cw, 24 + 20 * grid.ch
            for x, y in [(23, 100), (100, 23), (right, 100), (100, bottom),
                         (right + 26, bottom + 30)]:
                self.assertEqual(image.pixelColor(round(x * scale), round(y * scale)).name(), "#ab714e")
            for x, y in [(24, 100), (right - 1, 24), (right - 1, bottom - 1)]:
                self.assertEqual(image.pixelColor(round(x * scale), round(y * scale)).name(), "#101620")
            enter(grid, "stty size")
            wait_until(lambda: "20 84" in grid.terminal.text().splitlines())
            enter(grid, "exit")
            wait_until(lambda: not root.widget.isVisible())
        self.assertEqual(child.returncode, 0)

    def test_window_close(self):
        with session() as (root, grid, child):
            wait_until(lambda: grid.terminal.text().strip())
            root.widget.close()
        self.assertIsNotNone(child.poll())

    def test_rapid_resize(self):
        with session() as (root, grid, child):
            wait_until(lambda: grid.terminal.text().strip())
            # Stay inside the 1024 x 768 desktop of a Windows SSH session.
            root.widget.resize(48 + 62 * grid.cw, 48 + 13 * grid.ch)
            wait_until(lambda: grid.terminal.size == (62, 13))
            changes = []
            grid.size_changed.connect(lambda cols, rows: changes.append(grid.terminal.size))
            for step in range(1, 31):
                root.widget.resize(48 + (62 + step) * grid.cw, 48 + (13 + step // 2) * grid.ch)
            wait_until(lambda: changes)
            self.assertEqual(changes, [(92, 28)])

    def test_vim_redraw_after_drag(self):
        editor = "vim" if shutil.which("vim") else "vi"
        if not shutil.which(editor):
            self.skipTest("Vim unavailable")
        version = subprocess.run([editor, "--version"], capture_output=True, timeout=5).stdout
        if b"VIM - Vi IMproved" not in version:
            self.skipTest("requires Vim")
        if WINDOWS and b"MS-Windows" not in version:
            self.skipTest("requires native Windows Vim on PATH")
        with session() as (root, grid, child):
            terminal = grid.terminal
            wait_until(lambda: terminal.text().strip())
            enter(grid, editor + " -Nu NONE -i NONE -n -c 'set shortmess+=I laststatus=2 "
                        "noruler statusline=%{&columns}x%{&lines}' -c 'normal! gg'")

            def redrawn(cols, rows):
                lines = terminal.text().splitlines()
                # Vim Tiny lacks custom statusline expressions.
                return (terminal.size == (cols, rows) and len(lines) >= rows - 1
                        and lines[1:rows - 2] == ["~"] * (rows - 3)
                        and lines[rows - 2].startswith((f"{cols}x{rows}", "[No Name]")))

            wait_until(lambda: redrawn(80, 18))

            def resize(cols, rows):
                root.widget.resize(48 + cols * grid.cw, 48 + rows * grid.ch)

            resize(62, 13)
            wait_until(lambda: redrawn(62, 13))
            cols, rows = (92, 28) if WINDOWS else (122, 43)
            for step in range(1, 31):
                resize(62 + (cols - 62) * step // 30, 13 + (rows - 13) * step // 30)
                QTest.qWait(5)
            # No keyboard input until all empty-buffer markers are visible.
            wait_until(lambda: redrawn(cols, rows))
            image = grid.grab().toImage()
            scale = image.devicePixelRatio()

            def first_cell(row):
                return image.copy(round(24 * scale), round((24 + row * grid.ch) * scale),
                                  round(grid.cw * scale), round(grid.ch * scale))

            marker = first_cell(1)
            self.assertNotEqual(marker, first_cell(rows - 1))
            for row in range(2, rows - 2):
                self.assertEqual(first_cell(row), marker)
            enter(grid, ":q!")
            wait_until(lambda: not redrawn(cols, rows))

    @unittest.skipUnless(WINDOWS, "native ConPTY")
    def test_windows_shells(self):
        for shell in ("cmd", "powershell"):
            with self.subTest(shell=shell), session(shell) as (root, grid, child):
                wait_until(lambda: ">" in grid.terminal.text())
                enter(grid, "set /a 7*6" if shell == "cmd" else "7*6")
                wait_until(lambda: "42" in grid.terminal.text().splitlines())
                root.widget.resize(48 + grid.cw * 96, 48 + grid.ch * 25)
                wait_until(lambda: grid.terminal.size == (96, 25))
                if shell == "powershell":
                    grid.input_bytes.emit("Write-Output ('café' + [char]9731)\r".encode())
                    wait_until(lambda: "café☃" in grid.terminal.text().splitlines())
                    enter(grid, "[Console]::WindowWidth * 100 + [Console]::WindowHeight")
                    wait_until(lambda: "9625" in grid.terminal.text().splitlines())
                enter(grid, "exit")
                wait_until(lambda: not root.widget.isVisible())
            self.assertEqual(child.returncode, 0)

    def test_close_under_load(self):
        with session("cmd" if WINDOWS else "sh") as (root, grid, child):
            wait_until(lambda: grid.terminal.text().strip())
            enter(grid, "for /L %i in (1,1,50000) do @echo burst%i" if WINDOWS
                  else "i=0; while [ $i -lt 50000 ]; do echo burst$i; i=$((i+1)); done")
            wait_until(lambda: any(line.startswith("burst") for line in grid.terminal.text().splitlines()))
            root.widget.close()
        self.assertIsNotNone(child.poll())
