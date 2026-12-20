import argparse
import sys

from PySide6.QtWidgets import QApplication

from .widget import Grid, Terminal


def main():
    parser = argparse.ArgumentParser(description="Read VT bytes from stdin through EOF.")
    parser.add_argument("--png", help="Save a Qt widget capture and exit")
    args = parser.parse_args()
    app = QApplication([sys.argv[0]])
    with Terminal(cols=50, rows=13) as terminal:
        while chunk := sys.stdin.buffer.read(8192):
            terminal.feed(chunk)
        grid = Grid(terminal)
        if args.png:
            if not grid.grab().save(args.png, "PNG"):
                parser.error("could not save PNG")
            return 0
        grid.show()
        return app.exec()


if __name__ == "__main__":
    sys.exit(main())
