# Adding a frontend to PyRolyze TTY

One distribution ships both views. The CLI resolves extras before it imports
a GUI. Keep the base import and each renderer independent of other toolkits.
The Qt widget keeps its historical name. The Tk widget is a frame around a
canvas. AppKit is deferred.

| Shared behavior | Frontend responsibility |
|---|---|
| Ghostty owns cells, modes, cursor, reflow and replies. The snapshot copies strings, RGB hex colors and bold state. | Convert colors locally. Calculate cell metrics with the actual fixed font, paint backgrounds before text, clip at grid edges, then draw the cursor. |
| The key encoder accepts a symbolic key, committed text and a control flag. | Translate native events and claim Tab before normal focus traversal. Qt on macOS and Tk expose physical Control differently. |
| Shared sizing subtracts the 24-pixel border and rounds down to whole cells. | Start a timer only if idle (40 or 100 ms), or restart it for pause mode (30 ms), apply the latest client bounds on expiry, and keep fractional space copper. |
| POSIX process startup, bounded reads and ConPTY framing are shared. | Qt uses socket notifiers or QProcess. Tk schedules a nonblocking port poll on the UI thread. Each owns its own timer cancellation and event loop. |

## PyRolyze components

The interactive launchers mount a shell window and connect the transport.
In `pyrolyze_tty/shell_ui.py` and `pyrolyze_tty/tk_ui.py`, the window
component owns the terminal surface through mount and unmount callbacks.
Each window declares its own font and resize choices in `terminal_menu`.
Font, theme and resize choices are local to that window. Both hosts use
PyRolyze scrollbars outside the grid and the unified theme context.
The Qt grid lives inside a declared container so layout reconciliation
keeps the scrollbar on the right when the theme changes.

Selection endpoints use screen coordinates. During each write or resize
the viewport tracks the endpoints through Ghostty, including the original
word bounds for double-click dragging. It releases native references before
the next event. A selection survives reflow and output if its text is still
present. Input, screen switches, eviction and overwrites clear it.

Qt exposes menus and actions directly. Tk has a menu widget but its radio
entries are commands on that widget. The PyRolyze radio and separator
components use mount effects to install them. The adapter in
`pyrolyze_tty/tk_popup.py` mounts the popup separately from the packed
frame and releases the menu and all its entries on unmount. Both terminal
widgets still paint directly and can be embedded without the demo menus.

## AppKit starting point

Use a PyRolyze AppKit view host with a custom NSView. Keep the terminal
on the main thread. A Cocoa timer can drive the same open_port interface
as Tk. Send keys and Ghostty replies through send, pass the final geometry
to resize, and feed nonempty poll results to Ghostty. An empty byte string
means idle and None means EOF. Stop the timer before closing the port and
detach the reply callback before freeing the terminal.

Validate flipped coordinates, Retina backing scale, font baselines, first
responder behavior, physical Control versus Command and text composition.
Keep units consistent between view sizes and cell metrics. Tk's inner canvas
provides clipping. AppKit can use a graphics context clip instead. A new
backend should not require edits to Ghostty or either existing PyRolyze host.

## Lessons from testing

- A toolkit can be importable without a working display. Tk on the Pi
  required an X display even though Qt worked directly on Wayland. On
  Windows SSH, an unmapped Tk window still accepted canvas draw commands
  and ConPTY output. A desktop check remains necessary for keyboard focus.
- Some relocatable Python environments failed during two-step Tcl/Tk
  initialization. The Tk host adapter temporarily supplies the interpreter's
  Tcl script directory when present and no override was configured.
- A full output pipe can block shutdown after the main loop stops.
  The polling adapter drains the helper output while waiting for termination.
- Compare visible buffer rows after a resize, including the painted filler
  rows in Vim. Updating only the cursor or status line is insufficient.

## Wheel test results

Separate Tk, Qt and combined installations selected the expected backend
on macOS. The Tk-only install had no PySide6. The combined install also
ran the Tk shell command without importing Qt. The existing Qt suite
passed on macOS, Raspberry Pi Linux, Windows and WSL.

- The Tk and Qt suites passed on macOS in both PyRolyze runtime modes.
- Both ran on the Windows desktop with native Vim. Windows SSH session
  zero does not map Tk windows, so it cannot verify desktop focus.
- The Pi used its external XFS volume. The Tk menu test skipped the
  alternate font check because the host lacked a second recognized face.
- WSL passed with Qt offscreen and Tk on an isolated X display. Earlier
  grouped runs on WSLg lost their X connection when Weston restarted
  after signal 11. The cause remains unresolved.
