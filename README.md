# pyrolyze-tty

A PySide6 terminal widget backed by Ghostty and a PyRolyze Qt 6 demo with
a local interactive shell. The pinned libghostty-py wheel bundles
libghostty-vt 1.1.0 and provides the CFFI bindings used to read cells.

| Platform | Transport | Default shell | Alternative |
|---|---|---|---|
| macOS, Linux, WSL | POSIX PTY | zsh if installed, otherwise sh | `--shell sh` |
| Native Windows x64 | ConPTY via pywinpty | Windows PowerShell without profiles | `--shell cmd` |

The Windows adapter is loaded only on Windows. Running the app inside
WSL uses the Linux path and requires WSLg or another display for a window.
The Windows demo runs ConPTY in a helper per session. Exiting releases
the native handles, and the helper clears inherited Ctrl-C suppression
without changing the embedding application's console policy.

## Install and run

From the member root with uv installed, run

```sh
uv venv --python 3.12
source .venv/bin/activate
uv pip install .
pyrolyze-tty
```

On Windows, run the following in PowerShell from the member root.

```powershell
uv venv --python 3.13
uv pip install .
.venv\Scripts\pyrolyze-tty.exe
```

Alternatively, install a built wheel with
`uv pip install dist/pyrolyze_tty-0.1.0-py3-none-any.whl`.
After installation, `python -m pyrolyze_tty` also opens the shell.
Commands run as the current user in the launch directory. The demo disables user startup files when starting zsh.

On POSIX try `echo $((7*6))`, resize the window and run `stty size`.
In PowerShell try `7*6` and `[Console]::WindowWidth`. Type `exit`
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
See `pyrolyze_tty/app.py` for the PyRolyze host and the platform-specific
transport modules for the nonblocking PTY and Windows helper examples.

## Build and test

```sh
uv build
QT_QPA_PLATFORM=offscreen python -m unittest -v
python demo.py | QT_QPA_PLATFORM=offscreen pyrolyze-tty-render --png capture.png
```

On Windows run `.venv\Scripts\python.exe -m unittest -v` with Qt's native
Windows platform plugin. The offscreen plugin may lack usable fonts.
For the editor test, put native Windows Vim ahead of MSYS Vim on PATH.

The renderer reads a finite VT stream through EOF. Omit `--png` to open a
window. The source launchers `python app.py` and `python probe.py` remain
available. The tests exercise Qt pixels, keyboard input, terminal replies,
Ctrl-C, PTY geometry, rapid resize and shutdown under load. The Vim test
starts at 62 × 13, then grows in 30 steps to 122 × 43 on POSIX or 92 × 28
on Windows. It checks the screen text and painted filler rows before any
further keypress. Git for Windows' MSYS Vim retained stale dimensions in
our ConPTY test. Native Windows Vim redrew correctly.

Tested with Qt 6.12.1 on Apple Silicon macOS, ARM64 Raspberry Pi Linux,
Ubuntu x64 under WSL and native Windows x64. Older Linux systems may need
another compatible Qt 6 release. The tested Linux ARM64 Qt wheels require
glibc 2.39 or later. Windows ARM64 and 32-bit Linux are unverified.

## Limits

The widget scans the entire grid on refresh. Large screens and heavy output
can lag. It supports basic text, arrows, Tab, Backspace, control letters,
bold, inverse, indexed and RGB colors, and a steady bar cursor. It assumes
up to 32 code points per cell. Complex shaping, clipboard integration,
scrollback navigation, graphics and shared sessions are outside this demo.
