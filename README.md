# pyrolyze-tty

**PyRolyze TTY is an embeddable terminal widget and a Gryth plugin.**
Use the [Tk widget](#embed-tk) or [Qt 6 widget](#embed-qt) in your PyRolyze
application, or register the [terminal plugin](examples/README.md#multiple-live-shells-in-gryth)
in a Gryth desktop. Your application owns the terminal session and transport.

The included launchers are demos of embedding, search and local shell I/O.
This package is not a standalone terminal product. The shell choices below
apply to the demos. The pinned libghostty-py wheel bundles
libghostty-vt 1.1.0 and provides the CFFI bindings used to read cells.

| Platform | Transport | Default shell | Alternative |
|---|---|---|---|
| macOS, Linux, WSL | POSIX PTY | zsh if installed, otherwise sh | `--shell sh` |
| Native Windows x64 | ConPTY via pywinpty | Windows PowerShell without profiles | `--shell cmd` |

The Windows adapter is loaded only on Windows. Running a demo inside
WSL uses the Linux path and requires WSLg or another display for a window.
The Windows demo runs ConPTY in a helper per session. Exiting releases
the native handles, and the helper clears inherited Ctrl-C suppression
without changing the embedding application's console policy.

Right-click the terminal surface to change the font for that window.
On macOS the choices are Menlo and Monaco when installed. Other systems
use the default fixed font and a second recognized monospace family if
available. The window stays put and the shell receives the new grid size.

Compare the [runnable Tk and Qt examples](examples/README.md) and follow each window from its PyRolyze menu to the terminal renderer.

For a desktop with multiple live shells, see the
[Gryth terminal plugin](examples/README.md#multiple-live-shells-in-gryth).
The demo opens two independent terminals, supports more tabs and follows Gryth Settings.
Install `pyrolyze-tty[gryth-qt]` or `pyrolyze-tty[gryth-tk]` for the demo.
The extras include the matching desktop provider for the navigation overlay.
The demo requires PyRolyze Gryth 0.1.4 or later. From the source directory,
install the demo with `python -m pip install '.[gryth-qt]'` or `python -m pip install '.[gryth-tk]'`.

## Find text and inspect links

Choose **Find…** from the terminal menu or press **Command-F** on macOS
and **Ctrl+Shift+F** elsewhere. Enter goes forward and Shift-Enter goes
back. Click a highlighted occurrence to see its number. **+** adds another
term with an independent highlight color. Choose **All terms** to step
through them together. In Gryth, **All terminals** includes the open
terminals at the time you make that choice. Reselect it to include new tabs.

**Escape** or **Close** hides Find and keeps the highlights. **Clear all**
removes the search. Ghostty searches retained history and live rows on
the active screen. Literal matches ignore ASCII case, respect non-ASCII
case, span soft wraps and stop at hard line breaks. Counts can change
while output arrives, the grid reflows or old lines leave history.

Click or right-click an underlined HTTP(S) link to inspect the actual
destination, including links with a different displayed label. Choose
**Copy Link Address** or **Open Link** explicitly. Ordinary selection
copies the label. Hold Shift for local mouse handling when an application
has requested mouse events. See the [host API](examples/README.md#search-and-text-rules)
for GRIP control, highlight rules and application menus.

## Install and run

Choose a frontend when installing. A bare install provides the core only.
Existing Qt installations should now request the Qt extra. Tk needs a
Python build with Tcl/Tk and a display. Run `python -m tkinter` to check
that your interpreter can open a window. Tk on Linux uses X11 or XWayland.

Create a virtual environment with `uv venv --python 3.12`
and run one of the following commands.

| Install | Command | Default UI |
|---|---|---|
| Tk only | `uv pip install 'pyrolyze-tty[tk]'` | Tk, no PySide6 dependency |
| Qt only | `uv pip install 'pyrolyze-tty[qt]'` | Qt 6, no PyRolyze Tk dependency |
| Both | `uv pip install 'pyrolyze-tty[qt,tk]'` | Qt 6 |

To try the demo on macOS or Linux run `.venv/bin/pyrolyze-tty`. On Windows use
`.venv\Scripts\pyrolyze-tty.exe`. With both installed, choose a frontend
explicitly using `--backend tk` or `--backend qt`. Each process loads
only its selected toolkit.

For a built wheel, use the same extras, for example
`uv pip install 'dist/pyrolyze_tty-0.1.2-py3-none-any.whl[tk]'`.
After installation, `python -m pyrolyze_tty` also opens the shell.
Commands run as the current user in the launch directory. The demo disables user startup files when starting zsh.

On POSIX try `echo $((7*6))`, resize the window and run `stty size`.
In PowerShell try `7*6` and `[Console]::WindowWidth`. Type `exit`
or close the window to end the session. Copper marks everything outside
the grid, including the 24-pixel margins and leftover partial cells.
By default, the terminal waits for a 30 ms pause in resizing before applying
the latest whole-cell dimensions to Ghostty and the PTY together. To update
while dragging, right-click and choose a 40 ms or 100 ms interval. Each
window has its own setting.

![Local shell and grid boundary](padding.png)

## Selection and history

Click or right-click to focus a terminal. A vertical bar marks the typing
target. An unfocused terminal shows a hollow outline unless the program
has hidden the cursor. Use arrows and Enter in the popup, or Escape to
dismiss it.

Choose Select All, press Command+A on macOS or Ctrl+Shift+A elsewhere,
or call `widget.select_all()`. This selects the active screen and its
retained history without scrolling or changing the clipboard. Ctrl+A
still reaches the shell. Use Copy to put the selected text on the clipboard.

Drag across cells
or double-click a word and drag in either direction to select whole words.
Copy is enabled when the selection contains copyable text. Read
`widget.can_copy` for the initial state and assign a function to
`widget.on_copy_available` to receive a boolean when it changes.

Right-click for Copy and Paste, or use
Command+C/V on macOS and Ctrl+Shift+C/V elsewhere. Ctrl+C still sends
an interrupt. Ghostty encodes bracketed paste when requested by the
foreground program. The demo asks before pasting potentially executable
text such as multiple lines. Scrolling, new output and resizing preserve selected
text while it remains in the buffer. Typing, pasting, switching screens,
overwriting the selection or evicting it from history clears it.

Scroll with the wheel, the vertical scrollbar or Shift+Page Up/Down.
Typing or pasting returns to live output. The terminal keeps its own history.
The host can supply a native scrollbar or omit it. Read `widget.scroll_state`
(offset, visible rows, total rows), assign `widget.on_scroll` to receive
updates and call `widget.scroll_to(row)` or `widget.scroll_by(delta)`.

## Terminal input and pane actions

Home, End, Page Up and Down, F1–F12 and modified arrows use Ghostty's
keyboard encoder. When a terminal program requests mouse reporting it can
receive pointer input instead of scrolling or selecting locally. Hold Shift
to use local gestures such as text selection, right-click and wheel scrolling.

For a custom standalone shortcut, pass a complete immutable configuration.
This example replaces F6 with F2 and maps Ctrl+F7 to Select All.

```python
from pyrolyze_tty.controller import Action, Chord, Command, Config, CTRL

widget.configure_controller(Config(mappings=(
    (Chord("F6"), Chord("F2")),
    (Chord("F7", CTRL), Command(Action.SELECT_ALL)),
)))
```

Use `Config()` to remove overrides. `PassThrough()` bypasses a default
binding. `TrustedBytes` sends literal input and should only come from
trusted application configuration. Modifier flags are SHIFT, CTRL, ALT
and SUPER (Command on macOS). Chords use names such as `Left`, `Enter`
and `PageDown`. Duplicate chords and unregistered host actions are invalid.

For an application model call `widget.bind_controller(pane_id, on_event, config)`
on the UI thread. The callback receives initial facts during binding, then
focus, Copy availability and viewport changes. A request carries the action,
originating pane, binding generation, serial and source. Register host IDs in
`config.host_action_ids` and dispatch their `HostAction` requests in your
callback. For built-ins, reply synchronously using
`handle.execute(event.value, request=event)`. A token is good for one reply.
Use `handle.execute(command)` for independent commands and
`handle.configure(config)` for settings. Close the handle to restore local
routing. Detach the widget before disposing of its caller-owned terminal.

The optional [two-pane example](examples/README.md#two-grip-controlled-panes)
uses GRIP for state and separate invocations for actions. Use the `grip`
extra alongside `tk` or `qt`. Standalone applications do not need GRIP.

## Font size and layout scale

Right-click to change text size or the space around text in one pane.
The menu shows current values, available shortcuts and which changes are
possible. Reset Font Size keeps your chosen family. Reset Layout Scale
only affects the inset and line spacing. Neither restarts the shell.

| Control | macOS | Windows and Linux |
| --- | --- | --- |
| Increase font | Command+= | Ctrl+Shift+= |
| Decrease font | Command+minus | Ctrl+Shift+minus |
| Reset font size | Command+0 | Ctrl+Shift+0 |
| Layout scale | Menu or custom mapping | Menu or custom mapping |

On the Windows desktop tested, Ctrl+Shift+0 did not reach either toolkit.
Use Reset Font Size in the popup or assign another chord. For example, to
bind reset to Ctrl+Shift+F8 and layout increase to F3 in a standalone view,

```python
from pyrolyze_tty.controller import Action, Chord, Command, Config, CTRL, SHIFT

widget.configure_controller(Config(mappings=(
    (Chord("F8", CTRL | SHIFT), Command(Action.FONT_RESET)),
    (Chord("F3"), Command(Action.SCALE_INCREASE)),
)))
```

For hosted panes send a complete snapshot with `handle.configure(config)`.
`Config(scale=1.0, font_scale=10.0)` matches the standalone defaults.
Layout ranges from 0.70 through 1.50 in steps of 0.05. Font scale ranges
from 5 through 15 in steps of 0.5. A valid intermediate value rounds to
the nearest step with ties to even. Invalid settings reject the snapshot.
These are Gryth units. At defaults the inset is 24 logical pixels, line
spacing is 4 and the font is 17 pixels high before toolkit measurement.

An adjustment overrides only that axis. Reset follows its latest host
setting. Read `widget.scales` or observe the controller's `scale` event.
Closing the binding retains the current appearance and restores standalone
reset targets. See the [GRIP panes](examples/README.md#two-grip-controlled-panes)
for independently changing host settings and pane overrides.

## PyRolyze themes

Right-click and choose Light or Dark to switch just that terminal. The shell,
selection and scroll position stay in place. Both demo sessions accept `theme="light"`, `theme="dark"` (default), or
a `TerminalTheme` with background, foreground, cursor, margin and selection
colors. Light mode uses darker versions of the 16 ANSI foreground colors on
the default background. Explicit foreground/background pairs, extended
palette entries and RGB values keep their original colors. In a PyRolyze component
under a `UNIFIED_THEME` override, call `bind_theme(widget)` from
`pyrolyze_tty.theme` to follow changes. Native hosts can call
`widget.set_theme(theme)` directly.

The PyRolyze shell components declare the scrollbar alongside the terminal.
Style Qt's `QScrollBar#terminalScroll` in the host stylesheet or use the Tk
theme's `Vertical.TScrollbar` style. Neither widget installs a global theme.

## Embed Tk

```python
import tkinter as tk
from pyrolyze_tty import Terminal, TkTerminalWidget

root = tk.Tk()
with Terminal(cols=80, rows=18) as terminal:
    widget = TkTerminalWidget(root, terminal, on_input=print, on_resize=print)
    widget.pack(fill="both", expand=True)
    widget.canvas.focus_set()
    widget.feed(b"\x1b[32mReady\x1b[0m\r\n")
    try:
        root.mainloop()
    finally:
        widget.detach()
```

The Tk callbacks receive input bytes and the final column and row counts.
Deliver output to `feed` on the Tk thread. The widget never starts a process
on its own. See `pyrolyze_tty/tk_app.py` for a live shell in a PyRolyze host.

## Embed Qt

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
        widget.feed(b"\x1b[32mReady\x1b[0m\r\n")
        widget.show()
        app.exec()
    finally:
        widget.detach()
```

Call `feed(bytes)` on the GUI thread. Connect `input_bytes` to the
transport writer for keystrokes and Ghostty replies. Initialize the peer
with the same dimensions. On both backends set `widget.on_resize` to a
function accepting columns and rows. It can raise or return False to
report failure. The widget displays `resize_error` and suspends shell input
until a successful resize. Qt's `size_changed` signal remains available
as a notification. Avoid wiring the same transport to both paths. The
Windows helper queues resizes without a completion acknowledgement. The
widget can detect synchronous callback errors. A later ConPTY failure
ends the helper session. POSIX `tcsetwinsize` takes rows first. Keep the terminal alive
while the widget is in use. Call `detach()` before releasing the terminal.
See `pyrolyze_tty/qt_app.py` for the PyRolyze host and the platform-specific
transport modules for the nonblocking PTY and Windows helper examples.

## Build and test

Run the release build from the repository root with Python and `uvx`.
It uses uv 0.14.0 to build a PAX source distribution and a wheel from that
archive. It checks every tar header before copying both files into `dist/`.
Use `--out-dir` to stage the pair separately. Older frontends such as uv
0.10.2 can fail while unpacking the PAX archive. The script does not upload
anything.

```sh
python tools/build_release.py
python -m unittest -v test_search
# Tk extra, with a display
python -m unittest -v test_tk
python examples/test_search_ui.py tk
# Qt extra
QT_QPA_PLATFORM=offscreen python -m unittest -v test_probe test_shell test_viewport test_controller test_transport_input
python examples/test_search_ui.py qt
python demo.py | QT_QPA_PLATFORM=offscreen pyrolyze-tty-render --png capture.png
```

Run Tk and Qt suites in separate processes. On Windows use the virtual
environment Python with the same test modules and Qt's native
Windows platform plugin. The offscreen plugin may lack usable fonts.
For the editor test, put native Windows Vim ahead of MSYS Vim on PATH.

The renderer reads a finite VT stream through EOF. Use
`python demo.py | pyrolyze-tty-render --backend tk` for a Tk window.
PNG export requires Qt. The source launchers `python app.py` and `python probe.py` remain
available. The tests exercise Qt pixels, keyboard input, terminal replies,
Ctrl-C, PTY geometry, rapid resize and shutdown under load. The Vim test
starts at 62 × 13, then grows in 30 steps to 92 × 28 for Tk or Windows
and 122 × 43 for Qt on POSIX. It checks the screen text and painted filler rows before any
further keypress. Git for Windows' MSYS Vim retained stale dimensions in
our ConPTY test. Native Windows Vim redrew correctly.

Tested with Qt 6.12.1 on Apple Silicon macOS, ARM64 Raspberry Pi Linux,
Ubuntu x64 under WSL and native Windows x64. Older Linux systems may need
another compatible Qt 6 release. The tested Linux ARM64 Qt wheels require
glibc 2.39 or later. Windows ARM64 is unverified. The viewport adapter requires a 64-bit ABI.

Tk was tested on macOS, Raspberry Pi Linux and WSLg. Windows SSH session
zero cannot map Tk windows. In that environment only, `TTY_TEST_UNMAPPED=1`
runs the canvas and shell suite with explicit resize requests and skips
native keyboard dispatch. Run normally on a Windows desktop to test focus
and actual window events.

## Limits

The widget scans the entire grid on refresh. Large screens and heavy output
can lag. Text rendering supports
bold, inverse, indexed and RGB colors. It assumes
up to 32 code points per cell. Complex shaping, graphics and shared sessions are outside this demo.
