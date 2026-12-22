# PyRolyze TTY 0.1.0

Embed a Ghostty-backed terminal in a PyRolyze Tk or Qt 6 application, or
register the terminal tool through the `gryth.plugins` entry point. The
launchers demonstrate embedding and local shell I/O.

- Search multiple terms in live output and retained history. Navigate
  highlights across panes and inspect links before opening them.
- Install the widget with `pip install "pyrolyze-tty[qt]==0.1.0"` or
  `pip install "pyrolyze-tty[tk]==0.1.0"` on Python 3.12 or newer.
- The Gryth plugin needs the newer workspace host for theme colors, shared
  scrollbars and focus handling. The published pyrolyze-gryth 0.1.0 alone
  cannot run it. See the [example setup](https://github.com/owebeeone/pyrolyze-tty/blob/v0.1.0/examples/README.md#multiple-live-shells-in-gryth)
  for the tested workspace revisions and the optional two-pane demo.
