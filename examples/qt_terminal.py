"""Open a PyRolyze Qt terminal with its own font and resize menu."""
from pyrolyze_tty.qt_app import session


if __name__ == "__main__":
    with session() as (root, grid, child):
        root.widget.setWindowTitle("PyRolyze TTY · Qt")
        root.host.exec()
