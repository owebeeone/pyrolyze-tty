import unittest
from importlib.util import find_spec

if not find_spec("pyrolyze_qt6") or not find_spec("PySide6"):
    raise unittest.SkipTest("Qt extra not installed")

from demo import STREAM
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor
from pyrolyze_tty.widget import Grid, Terminal


class RenderTest(unittest.TestCase):
    def test_stream_and_resize(self):
        app = QApplication.instance() or QApplication([])
        with Terminal(cols=50, rows=13) as terminal:
            # Deliberately split VT sequences across writes.
            for start in range(0, len(STREAM), 3):
                terminal.feed(STREAM[start:start + 3])
            grid = Grid(terminal)
            grid.show()
            try:
                app.processEvents()
                self.assertEqual(terminal.text().splitlines()[9].strip(), "ok   24-bit color")
                self.assertEqual(terminal.cursor, (12, 11))
                self.check_capture(grid)
                grid.resize(grid.width() + 5 * grid.cw, grid.height() + grid.ch)
                app.processEvents()
                self.assertEqual(terminal.size, (55, 14))
                self.check_capture(grid)
                terminal.feed(b"\x1b[14;55H")
                grid.refresh()
                self.assertIn("#70e1c0", self.cell_colors(grid, 54, 13))
                self.assertNotIn("#70e1c0", self.cell_colors(grid, 12, 11))
            finally:
                grid.close()

    def cell_colors(self, grid, x, y):
        image = grid.grab().toImage()
        scale = image.devicePixelRatio()
        return {
            image.pixelColor(round((grid.padding + x * grid.cw + dx) * scale),
                             round((grid.padding + y * grid.ch + dy) * scale)).name()
            for dx in range(grid.cw) for dy in range(grid.ch)
        }

    def check_capture(self, grid):
        self.assertEqual(self.cell_colors(grid, 1, 5), {"#cc6666"})
        self.assertIn("#70e1c0", self.cell_colors(grid, 12, 11))
        # Antialiased glyphs can have no fully opaque pixel on Linux.
        for column, expected in [(3, "#b9ca4a"), (7, "#ffae5f")]:
            target = QColor(expected).getRgb()
            colors = self.cell_colors(grid, column, 9)
            distance = min(max(abs(a - b) for a, b in zip(QColor(c).getRgb(), target))
                           for c in colors)
            self.assertLessEqual(distance, 24, expected)


if __name__ == "__main__":
    unittest.main()
