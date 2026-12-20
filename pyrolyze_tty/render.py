"""Render a finite byte stream using the selected frontend."""
import argparse
import sys

from . import Terminal
from .app import choose_backend


def main():
    parser = argparse.ArgumentParser(description="Read VT bytes from stdin through EOF.")
    parser.add_argument("--backend", choices=("qt", "tk"))
    parser.add_argument("--png", help="Save a Qt widget capture and exit")
    args = parser.parse_args()
    backend = choose_backend(parser, args.backend)
    if args.png and backend != "qt":
        parser.error("PNG export requires the 'pyrolyze-tty[qt]' extra")
    with Terminal(cols=50, rows=13) as terminal:
        while chunk := sys.stdin.buffer.read(8192):
            terminal.feed(chunk)
        if backend == "tk":
            from .tk_app import view
            with view(terminal) as (window, grid):
                window.mainloop()
            return 0

        from PySide6.QtWidgets import QApplication
        from .widget import Grid
        app = QApplication([sys.argv[0]])
        grid = Grid(terminal)
        if args.png:
            if not grid.grab().save(args.png, "PNG"):
                parser.error("could not save PNG")
            return 0
        grid.show()
        return app.exec()


if __name__ == "__main__":
    sys.exit(main())
