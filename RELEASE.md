# PyRolyze TTY 0.1.1

PyRolyze TTY provides an embeddable terminal widget for Tk and Qt 6 and
a Gryth plugin. The included launchers demonstrate embedding and local shell I/O.

This patch corrects the minimum versions for PyRolyze (0.1.6), Gryth (0.1.1)
and the Qt 6 and Tk providers (0.1.5). The Gryth demos now install from PyPI
with support for theme colors, shared scrollbars and the navigation overlay.

- For a widget, install `pyrolyze-tty[qt]` or `pyrolyze-tty[tk]`.
- For the [two-pane demo](https://github.com/owebeeone/pyrolyze-tty/blob/v0.1.1/examples/README.md#multiple-live-shells-in-gryth),
  install `pyrolyze-tty[gryth-qt]` or `pyrolyze-tty[gryth-tk]` on Python 3.12 or newer.
- Use **Ctrl+Shift+F** (**Command-F** on macOS) to search. Enter moves to
  the next match and Shift+Enter moves to the previous one.
