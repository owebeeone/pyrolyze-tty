import shutil
import termios
import time
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from PySide6.QtWidgets import QApplication

from pyrolyze_tty import Terminal, TerminalWidget
from pyrolyze_tty.app import session


def wait_until(condition):
    deadline = time.monotonic() + 4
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
            changes = []
            grid.size_changed.connect(lambda cols, rows: changes.append(
                (grid.terminal.size, termios.tcgetwinsize(grid.fd))))
            for step in range(1, 31):
                root.widget.resize(48 + (80 + step) * grid.cw, 48 + (18 + step) * grid.ch)
            wait_until(lambda: changes)
            self.assertEqual(changes, [((110, 48), (48, 110))])

    @unittest.skipUnless(shutil.which("vim"), "requires Vim")
    def test_vim_redraw_after_drag(self):
        with session() as (root, grid, child):
            terminal = grid.terminal
            wait_until(lambda: terminal.text().strip())
            enter(grid, "vim -Nu NONE -i NONE -n -c 'set shortmess+=I laststatus=2 "
                        "noruler statusline=%{&columns}x%{&lines}' -c 'normal! gg'")
            wait_until(lambda: "80x18" in terminal.text().splitlines())

            def resize(cols, rows):
                root.widget.resize(48 + cols * grid.cw, 48 + rows * grid.ch)

            resize(62, 13)
            wait_until(lambda: "62x13" in terminal.text().splitlines())
            for step in range(1, 31):
                resize(62 + 2 * step, 13 + step)
                QTest.qWait(5)
            # No keyboard input until all 40 empty-buffer markers are visible.
            wait_until(lambda: "122x43" in terminal.text().splitlines())
            self.assertEqual(terminal.text().splitlines()[1:41], ["~"] * 40)
            image = grid.grab().toImage()
            scale = image.devicePixelRatio()

            def first_cell(row):
                return image.copy(round(24 * scale), round((24 + row * grid.ch) * scale),
                                  round(grid.cw * scale), round(grid.ch * scale))

            marker = first_cell(1)
            self.assertNotEqual(marker, first_cell(42))
            for row in range(2, 41):
                self.assertEqual(first_cell(row), marker)
            enter(grid, ":q!")
            wait_until(lambda: "122x43" not in terminal.text())
