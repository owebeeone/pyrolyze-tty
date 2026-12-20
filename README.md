# pyrolyze-tty

A PySide6 terminal widget backed by Ghostty and a PyRolyze Qt 6 demo with
a local interactive PTY. Tested on Apple Silicon macOS with Python 3.12.
The shell demo needs POSIX PTYs and zsh or sh. The pinned pyghostty wheel
provides libghostty-vt and the low-level CFFI bindings used to read cells.

## Install and run

From the member root with uv installed, run

```sh
uv venv --python 3.12
source .venv/bin/activate
uv pip install .
pyrolyze-tty
```

Alternatively, install a built wheel with
`uv pip install dist/pyrolyze_tty-0.1.0-py3-none-any.whl`.
After installation, `python -m pyrolyze_tty` also opens the shell.
Commands run as the current user in the launch directory. The demo starts
zsh with user startup files disabled or falls back to sh.

Try `echo $((7*6))`, resize the window and run `stty size`. Type `exit`
or close the window to end the session. Copper marks everything outside
the grid, including the 24-pixel margins and leftover partial cells.
During a drag the current grid stays in place. After 60 ms without another
resize event, Ghostty and the PTY switch to the final whole-cell dimensions
together. This avoids flooding foreground programs with intermediate sizes.

![Local shell and grid boundary](padding.png)

## Embed the widget

The caller owns the terminal and transport. This standalone example displays
a byte stream without spawning a shell.

```python
from PySide6.QtWidgets import QApplication
from pyrolyze_tty import Terminal, TerminalWidget

app = QApplication([])
with Terminal(cols=80, rows=18) as terminal:
    widget = TerminalWidget(terminal)
    try:
        widget.input_bytes.connect(print)
        widget.size_changed.connect(lambda cols, rows: print(cols, rows))
        widget.feed(b"\\x1b[32mReady\\x1b[0m\\r\\n")
        widget.show()
        app.exec()
    finally:
        widget.detach()
```

Call `feed(bytes)` on the GUI thread. Connect `input_bytes` to the
transport writer for keystrokes and Ghostty replies. Initialize the peer
with the same dimensions, then use `size_changed(columns, rows)` for
updates. POSIX `tcsetwinsize` takes rows first. Keep the terminal alive
while the widget is in use. Call `detach()` before releasing the terminal.
See `pyrolyze_tty/app.py` for a nonblocking PTY and PyRolyze host example.

## Build and test

```sh
uv build
QT_QPA_PLATFORM=offscreen python -m unittest -v
python demo.py | QT_QPA_PLATFORM=offscreen pyrolyze-tty-render --png capture.png
```

The renderer reads a finite VT stream through EOF. Omit `--png` to open a
window. The source launchers `python app.py` and `python probe.py` remain
available. The tests exercise Qt pixels, keyboard input, terminal replies,
PTY geometry, rapid resize and shutdown. With Vim installed, a real empty
buffer is resized from 62 × 13 to 122 × 43 in 30 steps. The test checks all
40 expected filler rows before sending any further keys.

## Limits

The widget scans the entire grid on refresh. Large screens and heavy output
can lag. It supports basic text, arrows, Tab, Backspace, control letters,
bold, inverse, indexed and RGB colors, and a steady bar cursor. It assumes
up to 32 code points per cell. Complex shaping, clipboard integration,
scrollback navigation, graphics and shared sessions are outside this demo.
