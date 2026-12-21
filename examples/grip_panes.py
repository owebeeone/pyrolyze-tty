"""Launch the two-pane replay example with either toolkit."""
import argparse

import pyrolyze  # Install the compiler hook before importing components.
from panes_ui import mounted_panes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backend", choices=("tk", "qt"))
    backend = parser.parse_args().backend
    with mounted_panes(backend) as (root, panes):
        if backend == "tk":
            window = root.host.root
            window.protocol("WM_DELETE_WINDOW", window.quit)
            window.mainloop()
        else:
            root.host.exec()


if __name__ == "__main__":
    main()
