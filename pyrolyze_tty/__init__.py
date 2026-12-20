"""Qt 6 terminal widget backed by Ghostty."""
from pyghostty import Terminal

from .widget import TerminalWidget

__all__ = ["Terminal", "TerminalWidget"]
