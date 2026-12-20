"""Run a local interactive shell in PyRolyze TTY."""
import argparse
import sys
from importlib.util import find_spec

SHELLS = ("powershell", "cmd") if sys.platform == "win32" else ("zsh", "sh")


def choose_backend(parser, requested):
    for name, modules in (("qt", ("pyrolyze_qt6", "PySide6")),
                          ("tk", ("pyrolyze_tk", "tkinter", "_tkinter"))):
        if requested in (None, name) and all(find_spec(module) for module in modules):
            return name
    if requested == "tk" or (not requested and find_spec("pyrolyze_tk")):
        parser.error("Tk needs Python with tkinter and the 'pyrolyze-tty[tk]' extra")
    if requested == "qt":
        parser.error("install 'pyrolyze-tty[qt]' to use Qt")
    parser.error("install 'pyrolyze-tty[tk]' or 'pyrolyze-tty[qt]' to run the demo")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shell", choices=SHELLS)
    parser.add_argument("--backend", choices=("qt", "tk"), help="prefer Qt when both are installed")
    args = parser.parse_args()
    if choose_backend(parser, args.backend) == "tk":
        from .tk_app import run
    else:
        from .qt_app import run
    return run(args.shell)
