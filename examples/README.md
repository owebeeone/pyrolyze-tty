# Embedding PyRolyze TTY

These demos show how to host the PyRolyze TTY widget in Tk or Qt 6 and
how to register it as a Gryth plugin. The launchers start local shells
so you can try input, selection, search and resizing in a working host.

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

Both examples use the same components as the installed demo. PyRolyze
mounts each surface and its menu. Qt exposes actions directly. Tk uses
a [popup adapter](../pyrolyze_tty/tk_popup.py) for native radio entries.

## Multiple live shells in Gryth

The plugin uses theme colors and shared scrollbars, and this demo uses the
navigation overlay. These APIs are missing from pyrolyze-gryth 0.1.0 on PyPI.
Use the workspace versions of pyrolyze-gryth (`f2b1fa8`), pyrolyze (`4009100`)
and the matching Qt 6 (`70dff14`) or Tk (`593224b`) provider. From the
pyrolyze-tty checkout with those sibling repositories, choose a backend.

```sh
uv pip install --reinstall-package pyrolyze ../pyrolyze ../pyrolyze-qt6 ../pyrolyze-gryth '.[gryth-qt]'
pyrolyze-tty-gryth --backend qt6

uv pip install --reinstall-package pyrolyze ../pyrolyze ../pyrolyze-tk ../pyrolyze-gryth '.[gryth-tk]'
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

Click **☰ Terminals** in the title area to slide the original Gryth navigation
over the shells. It includes tab actions, Settings, **New Terminal**, and the
window list. Click the title button again or **Close menu** to slide it closed.
Choosing an action also closes the panel. The Qt and Tk versions use the same
navigation and follow the animation speed in Settings.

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

## Search and text rules

Run either terminal example and use **Find…** from the right-click menu.
For two panes with predictable contents, use the GRIP example above. Add
`line`, then `Test`, choose **All terminals** and switch between **Selected
term** and **All terms**. The terminal name, local occurrence and combined
position identify the active match. A click selects the match after the
double-click interval so a double-click can still select a word.

### Drive search from the host

A bound controller handle exposes its session through `handle.search`.
Use the owning UI thread. Both panes below share one desk, as in
[the GRIP example](panes_ui.py). A GRIP input changes the target set and
queries. Neither a Find window nor a simulated keystroke is needed.

```python
from panes_ui import PLAN, SEARCH
from pyrolyze_tty.controller import Action, Command
from pyrolyze_tty.search import SearchPlan, Term

build, test = panes
terms = (Term("rows", "line", "#ffd76a"), Term("suite", "Test", "#85dfc9"))
plan = SearchPlan(terms, (build.search.id, test.search.id))
build.taps[PLAN].set(plan)
```

Read the following in a later UI callback after the search fact arrives.
Each summary contains the term, status, current hit, count, generation
and revision. Counts stay provisional while the status is `searching`.
Edit a failed query or submit it again to retry.

```python
summary = test.taps[SEARCH].get()
page = test.search.page("rows", offset=0, limit=10)
if len(page) >= 7:
    test.handle.execute(Command(Action.REVEAL, page[6]))
    test.handle.execute(Command(Action.NEXT_MATCH))
```

In Gryth, read the tab's `SESSION` tap for the shell and use
`shell.search.desk.apply(plan)`. The plugin exposes `SEARCH` summaries
and the latest `MATCH` and `RULE` events in each tab context. An activation
carries the hit and local total. Its spans are zero-based
`(retained_row, start_column, exclusive_end)` tuples. Check for
`Result.STALE` after output, resize, query changes, rebind or close.
Get a fresh page before acting again. A detached tab retains its session.
A replacement tab has a new ID.

For one terminal, submit `Command(Action.SET_TERMS, terms)`. For several,
use one `SearchPlan` with unique term IDs and the selected session IDs.
Edit or remove a term by replacing the collection. Set `desk.active` to
a term ID or `desk.all_terms = True` for combined navigation. Results
follow pane registration order, then row, column and configured term
order. Use `FIND`, `HIDE_FIND`, `NEXT_MATCH`, `PREVIOUS_MATCH` and
`CLEAR_SEARCH` as one-shot actions. Send commands through the live handle
once per user gesture. Keep raw terminal bytes outside GRIP.

### Register a source-location menu

This example replaces the built-in rules on one session. The host supplies
`show_location` and decides which paths its application may access.

```python
from pyrolyze_tty.rules import Rule, Style

location = Rule("source", "regex", r"(?P<path>src/[\w/.-]+):(?P<line>\d+)",
                Style(foreground="#2997da", underline=True), ("context",))

def actions(info):
    fields = dict(info.named)
    return {"inspect": ("Inspect location",
                        lambda: show_location(fields["path"], int(fields["line"])))}

handle.search.set_rules((location,), actions)
```

Right-click `src/main.py:42` to request the menu. The host receives a
`rule` event with the rule ID, text, captures, destination, range, gesture,
modifiers, grid-relative pixel coordinates and one-use token. The provider
returns trusted action IDs mapped to labels and callbacks. An empty mapping
lets the usual context menu handle the click. The menu sends a fresh
`MENU_CHOICE` with `(token, action_id)` or `(token, None)` for dismissal.
Expired choices cannot run a callback. Treat all terminal data as untrusted.

Use `set_rules(())` to disable detection and `set_rules(DEFAULT_RULES)`
from `pyrolyze_tty.rules` to restore web links and OSC 8. A literal rule
can supply styling alone. Earlier rules win per style attribute. Search
highlights overlay rules without modifying terminal contents.

Regex rules use Python syntax and an isolated worker. Guard executable
startup with `if __name__ == "__main__"` when using them. Limits are 4 KiB
per pattern, 64 KiB per logical line, 256 matches per rule per line,
100 ms per worker request after startup, 256 KiB per reply and 64 KiB of
captures per activation. A timed-out rule stays disabled until resubmitted.
The widget and `rule_error` controller fact report failures. The built-in
web links and Find work without that worker or GRIP.
