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

## Multiple live shells in Gryth

Install the Gryth frontend you want in the same environment as the terminal
package. From this repository in the workspace, use either pair of commands.

```sh
uv pip install --reinstall-package pyrolyze ../pyrolyze ../pyrolyze-gryth '.[gryth-qt]'
pyrolyze-tty-gryth --backend qt6

uv pip install --reinstall-package pyrolyze ../pyrolyze ../pyrolyze-gryth '.[gryth-tk]'
pyrolyze-tty-gryth --backend tk
```

The [example launcher](gryth_terminals.py) accepts the same arguments.
Qt 6 and the transactional runtime are the defaults. To try Direct Mode,
set `PYROLYZE_RUNTIME_MODE=direct` before launching either backend. Use the
workspace core as shown above. The published PyRolyze 0.1.5 package lacks
the Direct Mode fixes for mounting content and moving tabs between windows.

The desk starts with two equal panes. Choose **New Terminal** for another
shell. Each tab owns a local process, terminal buffer and GRIP context.
Try changing directories in one shell, then float and redock the tab.
Closing it ends only that session. Typing `exit` leaves the output visible
until you close the tab. The demo keeps the layout in memory.

**Settings** supplies the initial light appearance, 100% layout and font
scale 10. Terminals follow the palette's light or dark scheme. The Light
and Dark commands in a terminal popup change the whole desk. Font family,
font zoom, layout zoom and resize policy are per tab. Reset Font Size or
Reset Layout Scale returns that axis to the current Gryth setting.

In **Settings → Plugin colors → Terminal background**, use **Pick…** or enter
a color such as `#203040`. The entry previews the draft against the terminal’s
text color. Confirming the picker updates the desk immediately. Use **Apply**
for typed values. All terminals in this desk follow that
theme's value, including floating tabs. **Reset** restores the plugin default.
Graphite Light uses `#ffffff`, Graphite Dark `#17191e`, Gyldan Dark `#090e15`
and Solarized Light `#fff8e5`. Explicit application backgrounds still take
precedence. Choose a color that contrasts with the theme's foreground.
The example is memory-only. A host with saved appearance settings keeps
overrides between runs.

The plugin uses Gryth’s shared vertical scrollbar and removes the standalone
terminal inset. Its monospaced text follows Gryth body sizing, including both
scale settings. For a 30 ms resize pause measured from the last drag movement,
choose **Animations → Off**. Animated layout changes keep moving the pane
after the pointer stops, restarting the timer.

To embed the [plugin](../pyrolyze_tty/gryth_plugin.py) in another trusted
Tk or Qt 6 desk, register the factory once and open the same tool repeatedly.

```python
from gryth import ToolLink
from pyrolyze_tty.gryth_plugin import TOOL, plugin

desk.add(plugin)
desk.open(ToolLink(TOOL))
desk.open(ToolLink(TOOL))
```

For installed plugin discovery, the entry point is `terminal` in
`gryth.plugins` from `pyrolyze-tty`. Approve a specific installed version.
Each mounted terminal starts a local shell with the application's privileges.
Do not restore untrusted links into a shell-enabled desk.

Run `python examples/test_gryth_terminals.py qt6` or
`python examples/test_gryth_terminals.py tk` in a separate process.
The test opens three shells, changes settings, floats and docks a tab,
checks independent output and verifies shutdown. Tk needs a display.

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
