import unittest

from pyrolyze_tty import Terminal
from pyrolyze_tty.core import LIGHT, snapshot
from pyrolyze_tty.viewport import Viewport, paste_bytes


class ViewportTest(unittest.TestCase):
    def test_wrapped_reverse_selection(self):
        with Terminal(cols=5, rows=3) as terminal:
            terminal.feed(b"abcdefgh\r\nxyz\r\nend")
            view = Viewport()
            view.terminal = terminal
            view.cw = view.ch = 1
            view.refresh = view.refresh_selection = lambda: None
            view.scroll_to(-10)
            view.select_at(1, 2, start=True)
            view.select_at(1, 0)
            self.assertEqual(view.selected_text(), "bcdefgh\nxy")
            view.scroll_by(100)
            self.assertEqual(view.scroll_state.offset, 1)
            self.assertEqual(view.selected_text(), "bcdefgh\nxy")

    def test_paste_confirmation(self):
        with Terminal() as terminal:
            self.assertEqual(paste_bytes(terminal, "one\ntwo", lambda: False), b"")
            self.assertEqual(paste_bytes(terminal, "one\ntwo", lambda: True), b"one\rtwo")
            terminal.feed(b"\x1b[?2004h")
            self.assertEqual(paste_bytes(terminal, "é", lambda: False),
                             "\x1b[200~é\x1b[201~".encode())

    def test_theme_preserves_explicit_colors(self):
        with Terminal(cols=6, rows=2) as terminal:
            terminal.feed(b"a\x1b[38;2;3;4;5mb")
            cells, _ = snapshot(terminal, LIGHT)
            self.assertEqual(cells[0][3:5], (LIGHT.foreground, LIGHT.background))
            self.assertEqual(cells[1][3], "#030405")
