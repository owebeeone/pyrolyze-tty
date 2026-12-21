"""PyRolyze Tk host for an interactive terminal or finite replay."""
import os
import sys
import tkinter
from contextlib import contextmanager
from pathlib import Path

import pyrolyze  # Install the component import hook before importing tk_ui.
from pyrolyze_tk.native_host import mount_root

from . import Terminal
from .tk_ui import TerminalSurface, shell_window
from .transport import open_port


@contextmanager
def tk_scripts():
    # Some relocatable Python builds look for Tcl scripts under the venv
    # instead of the interpreter when the host calls loadtk in two steps.
    scripts = Path(sys.base_prefix) / "lib" / f"tcl{tkinter.TclVersion}"
    supply_path = "TCL_LIBRARY" not in os.environ and (scripts / "init.tcl").is_file()
    if supply_path:
        os.environ["TCL_LIBRARY"] = str(scripts)
    try:
        yield
    finally:
        if supply_path:
            del os.environ["TCL_LIBRARY"]


@contextmanager
def view(terminal, *, theme="dark"):
    with tk_scripts():
        surface = TerminalSurface(terminal, theme)
        root = mount_root(shell_window, surface, title="PyRolyze TTY · Tk")
    try:
        window = root.host.root
        window.protocol("WM_DELETE_WINDOW", window.quit)
        window.minsize(360, 180)
        root.host.show()
        surface.grid.canvas.focus_set()
        yield window, surface.grid
    finally:
        root.close()


@contextmanager
def session(shell=None, *, theme="dark"):
    with Terminal(cols=80, rows=18) as terminal, view(terminal, theme=theme) as (window, grid):
        with open_port(terminal.size, shell) as port:
            grid.on_input = port.send
            grid.on_resize = port.resize
            job = None
            failure = None

            def pump():
                nonlocal job, failure
                job = None
                try:
                    if grid.search.busy():
                        port.flush()
                        job = window.after(12, pump)
                        return
                    data = port.poll()
                    if data is None:
                        window.quit()
                        return
                    if data:
                        grid.feed(data)
                    job = window.after(12, pump)
                except Exception as exc:
                    failure = exc
                    window.quit()

            job = window.after_idle(pump)
            try:
                yield window, grid, port.child
                if failure is not None:
                    raise failure
            finally:
                if job is not None:
                    window.after_cancel(job)


def run(shell):
    with session(shell) as (window, grid, child):
        window.mainloop()
        return child.poll() or 0
