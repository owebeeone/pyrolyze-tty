"""Open a PyRolyze Tk terminal with its own font and resize menu."""
from pyrolyze_tty.tk_app import session


if __name__ == "__main__":
    with session() as (window, grid, child):
        window.title("PyRolyze TTY · Tk")
        window.mainloop()
