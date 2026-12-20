"""Ghostty terminal core with optional Qt and Tk frontends."""
from ghostty import Terminal

from .core import TerminalTheme

__all__ = ["Terminal", "TerminalTheme"]


def __getattr__(name):
    if name == "TerminalWidget":
        from .widget import TerminalWidget
        return TerminalWidget
    if name == "TkTerminalWidget":
        from .tk_widget import TkTerminalWidget
        return TkTerminalWidget
    raise AttributeError(name)
