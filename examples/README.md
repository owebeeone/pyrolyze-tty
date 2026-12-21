# PyRolyze terminal examples

Follow the [installation instructions](../README.md#install-and-run) and activate
the virtual environment. From the repository root, run either example.
To compare them side by side, use separate processes.

| | Tk | Qt 6 |
|---|---|---|
| Run | `python examples/tk_terminal.py` | `python examples/qt_terminal.py` |
| Start with the event loop | [Tk launcher](tk_terminal.py) | [Qt launcher](qt_terminal.py) |
| Follow the shell session | [Tk host](../pyrolyze_tty/tk_app.py) | [Qt host](../pyrolyze_tty/qt_app.py) |
| Read the PyRolyze window and menu | [Tk components](../pyrolyze_tty/tk_ui.py) | [Qt components](../pyrolyze_tty/shell_ui.py) |
| Inspect drawing and input | [Tk canvas](../pyrolyze_tty/tk_widget.py) | [Qt widget](../pyrolyze_tty/widget.py) |

Right-click one terminal and choose another font. The other window keeps
its own settings. Drag a corner to compare the default 30 ms pause with
updates every 40 or 100 ms. Type `exit` to end each local shell.

Both examples use the same components as the installed app. PyRolyze
mounts each surface and its menu. Qt exposes actions directly. Tk uses
a [popup adapter](../pyrolyze_tty/tk_popup.py) for native radio entries.

## Two GRIP-controlled panes

Install the optional GRIP bridge alongside either toolkit. For example,
run `uv pip install '.[qt,grip]'` then `python examples/grip_panes.py qt`.
Use `.[tk,grip]` and `python examples/grip_panes.py tk` for Tk.

These are terminal replays with synthetic Build and Test output. They do
not start shells. Select a word or choose Select All, then compare the
Copy buttons. Move focus between panes, scroll and press F2 to change the
focused pane's theme. Each pane has its own GRIP child context. Only the
explicit Copy action writes the clipboard.

[The model](panes_ui.py) registers input taps and responds to terminal
events. The [Tk](tk_panes.py) and [Qt](qt_panes.py) components read those
taps with `use_grip` and apply settings after rendering. The controller
carries facts and individual requests. No terminal text enters the taps.
Run `python examples/test_grip_panes.py tk` or
`python examples/test_grip_panes.py qt` for the integration test.

Choose **Host Size** to switch one pane's GRIP settings between 100% with
font scale 10 and 120% with font scale 12. Try a font shortcut in that pane
first. The layout follows the new host setting while the font keeps its
local override. Choose **Reset Font** to follow the latest host font again.
The title shows both effective values. **Reset Layout** affects only spacing.
