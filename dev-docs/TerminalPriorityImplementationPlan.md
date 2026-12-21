# PyRolyze TTY implementation plan

**Status — all three phases implemented and reviewed.** The original
checklist below records planned work. For results, exclusions and evidence,
see [focus and selection](TerminalPhase1-ReviewDecision.md),
[GRIP and input](TerminalPhase2-ReviewDecision.md) and
[independent scaling](TerminalPhase3-ReviewDecision.md).

Build the three groups in the [approved design](TerminalPriorityDesign.md)
at revision `d69fe66b784af0a3f33ce1c39b6b8393ed692ac1`. The
[review decision](TerminalPriorityDesign-ReviewDecision.md) records what
was accepted. This checklist turns the [delivery plan](TerminalPriorityPlan.md)
into individually testable changes. It does not reopen the design or imply
that any implementation has passed review.

## Scope and first step

Future edits belong to this member's shared terminal logic, Qt and Tk adapters,
PyRolyze components, tests, examples, docs and optional packaging metadata.
GRIP, Gryth, PyRolyze, Ghostty, GWZ and the PTY implementations are
reference-only. Keep current widget constructors, callbacks, both installation
extras and standalone operation. Test the installed APIs before proposing any
external change. No plugin, shared sessions, AppKit frontend, link rules or
search in this work.

**Defer performance work.** The preliminary redraw timings alone do not
justify batching, changed-row rendering or canvas caching. If an actual
workflow lags, record the reproducer, platform, grid dimensions, selection
state and observed effect. Keep optimization separate from this rollout.
Retain existing load and shutdown checks and observe large-selection behavior.

Start with **1A**. Use separate test windows and synthetic data. Record the
baseline revision, toolkit versions and existing suite results. The first
deliverable is a reproducible cross-window test and evidence of where focus
goes. Do not change all focus paths on the assumption that they fail alike.

## Phase 1 — Focus, cursor and Select All

### 1A · Reproduce and correct activation (R1)

- [ ] Extend the mapped scenarios in [test_shell.py](../test_shell.py) and
  [test_tk.py](../test_tk.py). Start in A, right-click inactive B, navigate
  and dismiss, then type. Repeat with Paste, left drag, word drag and focus
  leaving the menu. Test two panes, two windows and a separate foreground app.
- [ ] Trace activation, menu ownership and focus restoration separately.
  Update the affected widget and popup adapters. Coalesce duplicate native
  context gestures, including Mac Control-click. Confirm ownership before
  posting. Cancel on denial, timeout, teardown or superseding interaction.
- [ ] Demonstrate that B receives subsequent typing without another click.
  Neither shell receives menu navigation. Paste runs once, selection survives
  right-click, and a delayed dismissal cannot steal focus back.

### 1B · Draw actual keyboard focus (R1, after 1A)

- [ ] Feed surface focus and window activation into the existing cursor
  painters in [widget.py](../pyrolyze_tty/widget.py) and
  [tk_widget.py](../pyrolyze_tty/tk_widget.py). Invalidate on focus changes
  without waiting for output. Respect hidden and offscreen cursors.
- [ ] Check active bar and inactive hollow outline on idle shells in both
  themes, including moving between panes, opening a menu and returning.
  Confirm the character inside the outline remains legible.

### 1C · Select the entire active screen history (R2, independent of 1B)

- [ ] Add the shared operation in [viewport.py](../pyrolyze_tty/viewport.py).
  Reuse tracked endpoints, visible highlights, plain-text formatting and
  Copy availability. Retain scroll position. Do not copy automatically.
- [ ] Connect both PyRolyze menus and shortcuts. Use Command-A on macOS
  and Ctrl-Shift-A elsewhere. Preserve shell Ctrl-A.
- [ ] Extend [test_viewport.py](../test_viewport.py) with mid-history,
  empty and whitespace-only content, hard and soft wraps, wide glyphs,
  alternate screen, appended output, reflow and eviction. Confirm the
  selected snapshot excludes later lines. Verify actual Copy in both hosts.

**Exit 1.** Pass the design's desktop gate and selection cases. Keep working
local operations available to standalone users when introducing the dispatcher.

## Phase 2 — GRIP, mappings and terminal input

### 2A · Introduce the shared action path (R4, after exit 1)

- [ ] Put the toolkit-independent controller and immutable event types in
  the member. Implement bind, configure, execute and close with pane identity,
  generation and serial checks. Keep geometry scheduling on the surface.
- [ ] Route Select All and Copy through this path first, then the other
  built-ins. Pick exactly one request handler per live binding. Deliver
  committed facts separately. Reject stale and duplicate replies, protect
  against reentrant teardown and recheck ownership after Paste confirmation.
- [ ] Test two identical requests, unchanged configuration, callback failure,
  detach during dispatch, close to standalone and immediate rebind. Verify
  zero input bytes for successful local actions as well as failed ones.

### 2B · Prove hosted and standalone operation (R4, after 2A)

- [ ] Add a two-pane PyRolyze example with a real GRIP session, per-pane
  contexts, model intent methods, input taps and subscriptions. Keep bridge
  imports optional. Document how to bind, change configuration and unbind.
- [ ] Drive focus, Copy availability and viewport facts from B. Observe
  only B's state changing. Invoke Copy twice and trigger a rerender. Expect
  two operations, no replay and no raw shell or clipboard content in GRIP.
  Verify teardown removes callbacks and rebind gets an initial snapshot.
- [ ] Run the standalone examples in separate Tk-only and Qt-only installs
  without GRIP. Check for accidental cross-toolkit imports.

### 2C · Configure mappings and key ownership (R3, after 2A)

- [ ] Normalize logical keys, physical identity, modifiers, repeats, release
  and text commits. Replace overlapping native shortcuts with one dispatch.
  Preserve composition, AltGr, Tab and the distinction between Command and Control.
- [ ] Validate host action IDs and mappings together. Support built-ins,
  host actions, replacement keys, trusted bytes and explicit pass-through.
  Empty overrides restore defaults. Never remap generated input recursively.
- [ ] Run the registration and lost-release traces from the design. Reject
  a typo without losing the last good mapping. Transfer focus with a held
  shortcut, release elsewhere and press again. Expect one action per fresh
  press, no orphan input and no inherited registration on a replacement pane.
  Verify an application-only action emits zero bytes and a remap emits once.

### 2D · Encode keys and pointer input (R3, after 2C)

- [ ] First exercise the installed Ghostty key and mouse encoders using
  synthetic foreground input. Record mode, input, expected and observed
  result. Use the binding where verified. Isolate and test any necessary
  member-local fallback. Report gaps explicitly.
- [ ] Cover Home, End, Page Up and Down, F1–F12, modified arrows, cursor
  modes, text entry and Ctrl-A/C. Check PTY bytes and ConPTY foreground
  behavior. Confirm normal replies bypass mappings.
- [ ] Route mouse input according to the active reporting mode and latch
  the gesture's owner. Test buttons, motion, wheel, SGR coordinates,
  Shift-local override, native popup suppression, outside drags, mode
  changes, lost focus and detach. Exercise native Vim with mouse on and off.

**Exit 2.** Run 2B again with the full 2C–2D dispatcher. Compare Tk and Qt
results for identical inputs. Require the design's dispatch, registration
and lost-release checks before using the shared actions for scale controls.

## Phase 3 — Font and layout scale

### 3A · Centralize geometry at current defaults (R5, after exit 2)

- [ ] Replace scattered padding, spacing and font calculations with one
  per-surface metrics snapshot. Keep 24-pixel insets, 17-pixel font and
  4-pixel line spacing at defaults. Measure toolkit fonts after resolution.
- [ ] Use the same snapshot for layout, grid dimensions, painting, cursor,
  highlighting and input. Subtract the inset only once. Preserve the
  host-owned scrollbar allocation. Compare default geometry before and after.

### 3B · Add independent controls and host settings (R5, after 3A)

- [ ] Validate Gryth-compatible layout and font values atomically using
  the design's tick ranges. Keep independent pane overrides. Route increase,
  decrease and reset through both menus, the keymap and GRIP. Show effective
  values, bounds and accelerators. Keep font family independent.
- [ ] Demonstrate two panes tracking different host changes. Reset one axis
  to the latest host base without disturbing the other. Test extrema,
  fractional steps, invalid values and repeated resets in each toolkit.

### 3C · Reconcile pending resize and scale changes (R5, after 3B)

- [ ] Apply current bounds and effective values together. Refresh pixel metrics
  even when counts do not change. Notify the child only for changed counts.
  Surface resize failure and suspend input to a desynchronized session.
- [ ] Close or rebind during a pending resize and stop moving. Require final
  metrics and at most one necessary child resize. Repeat with detach and
  require no late callback. Exercise stale Aqua tracking timers.
- [ ] Verify hit tests at the newly painted centers of adjacent glyphs and
  inset edges, including high DPI. Check reflow, selection, cursor, font
  and theme changes, scrollbar placement and child dimensions during output.

**Exit 3.** Pass both geometry and handoff traces on the shipped examples.
Keep the existing shell alive through all successful changes.

## Verification and handoff at each exit

From the member root with the appropriate extra installed, run Tk and Qt
in separate processes. These commands cover automated checks only.

```sh
python -m unittest -v test_tk
QT_QPA_PLATFORM=offscreen python -m unittest -v test_probe test_shell test_viewport
```

Run new controller and integration tests alongside those suites as introduced.
Use the [platform matrix](TerminalPriorityPlan.md#verification-and-handoff)
for macOS, native Windows x64, Pi Linux and WSL. Run both PyRolyze modes on
Mac. Keep Pi work and caches on external XFS and Windows work on its designated
project drive. Use isolated WSL displays for automation. Record mapped desktop
checks separately. Offscreen runs cannot demonstrate activation.

Repeat launch, selection, clipboard safety, Vim redraw, both live resize modes,
Mac Tk held-corner pause and clean shutdown. Test a freshly built wheel from
outside the source tree. Record phase, build, platform, toolkit, expected and
observed result, skips and unresolved risks. Use synthetic data only.

Keep each numbered change independently reviewable. If a phase fails, stop
dependent work, isolate the regression and restore the last passing member
revision in the test environment. Preserve user work and unrelated drafts.
Update examples and migration notes before marking the phase complete.
