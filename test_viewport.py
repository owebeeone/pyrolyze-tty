import unittest

from pyrolyze_tty import Terminal
from pyrolyze_tty.core import LIGHT, PALETTE, snapshot
from pyrolyze_tty.viewport import Viewport, paste_bytes


class ViewportTest(unittest.TestCase):
    def test_select_all_history_snapshot(self):
        with Terminal(cols=6, rows=3) as terminal:
            view = Viewport()
            view.terminal = terminal
            view.cw = view.ch = 1
            view.refresh = view.refresh_selection = lambda: None
            changes = []
            view.on_copy_available = changes.append
            for data in (b"", b"   "):
                view.feed(data)
                view.select_all()
                self.assertFalse(view.selection())
            text = "abc界defghi\none\ntwo\nthree\nlast"
            view.feed(b"\r" + text.replace("\n", "\r\n").encode())
            view.scroll_to(1)
            view.select_at(1, 1, start=True, word=True)
            view.select_all()
            self.assertIsNone(view._word_anchor)
            self.assertEqual(view.scroll_state.offset, 1)
            self.assertEqual(view.highlight(), [(0, y, 6) for y in range(3)])
            self.assertEqual(view.selected_text(), text)
            view.feed(b"\r\nnew")
            view.resize_grid(58, 52, lambda *_: None)
            view.scroll_to(0)
            self.assertEqual(view.selected_text(), text)
            self.assertEqual(changes, [True])
            view.feed(b"\x1b[3J")
            self.assertFalse(view.can_copy)
            view.feed(b"\x1b[?1049h\x1b[Halternate")
            view.select_all()
            self.assertEqual(view.selected_text(), "alternate")
            view.feed(b"\x1b[?1049l")
            self.assertFalse(view.selection())
            self.assertEqual(changes, [True, False, True, False])

    def test_selection_tracking_failure_does_not_drop_output(self):
        from unittest.mock import patch
        from ghostty._ffi import GhosttyError
        from pyrolyze_tty.viewport import _track_cell
        with Terminal(cols=6, rows=3) as terminal:
            view = Viewport()
            view.terminal = terminal
            view.refresh = view.refresh_selection = lambda: None
            view.feed(b"abc")
            view.select_all()
            with patch("pyrolyze_tty.viewport._track_cell",
                       side_effect=[_track_cell(terminal, (0, 0)), GhosttyError("unavailable")]):
                view.feed(b"d")
            self.assertFalse(view.can_copy)
            self.assertEqual(terminal.text().strip(), "abcd")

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

    def test_word_drag_and_copy_notifications(self):
        with Terminal(cols=24, rows=3) as terminal:
            terminal.feed(b"one two three")
            view = Viewport()
            view.terminal = terminal
            view.cw = view.ch = 1
            view.refresh_selection = lambda: None
            changes = []
            view.on_copy_available = changes.append
            view.select_at(5, 0, start=True, word=True)
            self.assertEqual(view.selected_text(), "two")
            for x, expected in [(9, "two three"), (1, "one two"), (4, "two")]:
                view.select_at(x, 0)
                self.assertEqual(view.selected_text(), expected)
            view.select_at(20, 0, start=True, word=True)
            self.assertFalse(view.can_copy)
            view.select_at(5, 0, start=True)
            view.select_at(6, 0)
            self.assertEqual(view.selected_text(), "wo")
            view.clear_selection()
            self.assertEqual(changes, [True, False, True, False])

    def test_selection_tracks_reflow_and_output(self):
        with Terminal(cols=16, rows=4) as terminal:
            terminal.feed(b"one two three")
            view = Viewport()
            view.terminal = terminal
            view.cw = view.ch = 1
            view.refresh = view.refresh_selection = lambda: None
            changes = []
            view.on_copy_available = changes.append
            view.select_at(5, 0, start=True, word=True)
            view.select_at(10, 0)
            for cols, rows in ((6, 3), (9, 6), (16, 4)):
                view.resize_grid(48 + cols, 48 + rows, lambda *_: None)
                self.assertEqual(view.selected_text(), "two three")
            view.select_at(1, 0)
            self.assertEqual(view.selected_text(), "one two")
            view.feed(b"\r\nmore" * 20)
            self.assertFalse(view.highlight())
            view.scroll_to(0)
            self.assertEqual(view.highlight(), [(0, 0, 7)])
            self.assertEqual(changes, [True])
            view.feed(b"\x1b[?1049h")
            self.assertEqual(changes, [True, False])

    def test_paste_confirmation(self):
        with Terminal() as terminal:
            self.assertEqual(paste_bytes(terminal, "one\ntwo", lambda: False), b"")
            self.assertEqual(paste_bytes(terminal, "one\ntwo", lambda: True), b"one\rtwo")
            terminal.feed(b"\x1b[?2004h")
            self.assertEqual(paste_bytes(terminal, "é", lambda: False),
                             "\x1b[200~é\x1b[201~".encode())

    def test_light_ansi_contrast(self):
        def luminance(color):
            channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
            return sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722)))

        with Terminal(cols=24, rows=2) as terminal:
            for code in (*range(30, 38), *range(90, 98)):
                terminal.feed(f"\x1b[{code}mX".encode())
            terminal.feed(b"\x1b[93;40mY\x1b[0;38;5;220mZ")
            light, _ = snapshot(terminal, LIGHT)
            dark, _ = snapshot(terminal)
            self.assertEqual([cell[3] for cell in dark[:16]], PALETTE[:16])
            self.assertEqual(light[16], dark[16])
            self.assertEqual(light[17][3], dark[17][3])
            for cell in light[:16]:
                for bg in (LIGHT.background, LIGHT.selection):
                    ratio = (luminance(bg) + 0.05) / (luminance(cell[3]) + 0.05)
                    self.assertGreaterEqual(ratio, 4.5, cell)

    def test_theme_preserves_explicit_colors(self):
        with Terminal(cols=6, rows=2) as terminal:
            terminal.feed(b"a\x1b[38;2;3;4;5mb")
            cells, _ = snapshot(terminal, LIGHT)
            self.assertEqual(cells[0][3:5], (LIGHT.foreground, LIGHT.background))
            self.assertEqual(cells[1][3], "#030405")
