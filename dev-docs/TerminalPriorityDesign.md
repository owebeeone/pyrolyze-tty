# Terminal priorities · proposed design

**Draft for review, R1–R5.** Implements the intent of the [accepted plan](TerminalPriorityPlan.md)
and its [review clarifications](TerminalPriorityPlan-ReviewDecision.md) on paper.
The [requirements](TerminalFollowUpRequirements.md) control outcomes. The
interfaces, defaults and precedence here are proposals. This is a future
member-only change. No runtime edits, publication or external prerequisites
are authorized by this document. Search, links, remote sessions, a Gryth
plugin and an AppKit frontend remain separate.

## User walkthrough

Launch either [existing example](../examples/README.md) using its current extra.
Start with two panes or windows. Click or drag in B to type there. A hollow
cell shows inactivity, a bar shows the typing target. Right-click B for
Select All, Copy, Paste, family, theme, resize and scale controls. Escape
dismisses the menu. Select All includes retained history. Copy is enabled
only for copyable text. Ctrl-A still reaches the shell.

| Operation | macOS | Windows and Linux |
|---|---|---|
| Select All, Copy, Paste | Command plus A, C, V respectively | Ctrl-Shift plus A, C, V respectively |
| Font increase, decrease, reset | Command plus =, minus, 0 | Ctrl-Shift plus =, minus, 0 |
| Layout increase, decrease, reset | Menu or custom binding | Menu or custom binding |
| Scroll one viewport | Shift-Page Up or Shift-Page Down | Same |
| Local pointer override in a mouse-aware program | Shift with gesture | Same |

Bind the logical equals key in the table, including the plus produced by
Shift on a US keyboard. Show effective accelerators, including overrides,
in each pane. Reset each scale from the menu to undo zoom. Existing startup
choices remain unchanged. No new CLI or persistent settings.

## 1 · Interaction and selection

### Activation belongs to the native adapter

Use a shared pane controller for decisions and keep toolkit event handling in
`widget.py`, `tk_widget.py`, `shell_ui.py`, `tk_ui.py` and `tk_popup.py`.
Track the current mount token, whether the top level is active, the actual
focus owner, and any owned menu or confirmation. Keep this state per view.
Never infer activation solely from a widget's remembered focus.

1. On a user press starting selection or a context gesture, request top-level
   activation immediately and focus the terminal. Qt requests window activation
   and widget focus. Tk targets the toplevel and canvas from the user gesture.
   Preserve right-click selection. Coalesce a native secondary press and its
   context event into one popup, including Mac Control-click. Preserve the
   selection anchor and latest pointer position while activation is pending.
2. Confirm application, window and surface ownership through native events.
   If the platform sends an activation click without a widget event, test its
   supported first-click hooks in the adapter. Do not assume replay. Post the
   menu once on confirmation, anchored at the original screen point. Discard
   pending work on denial, foreign focus, superseding gesture, detach or
   timeout (proposed 500 ms). Never synthesize keystrokes or repeatedly raise
   a window. Record a failed activation as a failed desktop check.
3. While a menu or dialog owns input, suspend terminal key handling. Let
   native navigation consume arrows, Enter and Escape including their releases.
   Distinguish transfer to an owned popup from genuine deactivation. Bind
   callbacks to the originating mount and interaction token. On close, restore
   focus only if the same window still owns the interaction and the action
   has not chosen a different target. Cancel on foreign activation. A late
   callback cannot reclaim focus or paste into a replacement view.
4. Repaint on activation, focus, popup and cursor visibility changes even
   without output. Show the bar only when the terminal itself owns keyboard
   input, otherwise an inset one-pixel hollow cell. Hidden or offscreen cursor
   wins over both styles. Use theme cursor color above selection and text.
   Update a Tk cursor item or invalidate Qt cursor bounds. Preserve render-only
   preview behavior. Keep this focus policy independent of application cursor
   shapes for this increment.

**Desktop gate.** With a separate application active, right-click B without
a preceding left click. Navigate, cancel, repeat with one harmless Paste,
type, then switch away during a popup. Verify actual recipients and idle
cursor pixels in light and dark themes. Repeat starting a left drag and a
word drag in inactive B, release and type without another click. Verify
B alone receives typing. Include two panes in one window. A synthetic
widget event without desktop activation cannot close this gate.

### Select All belongs to the shared viewport

Add `Viewport.select_all()`. Read the active screen's scroll state and
column count together on the UI thread. Set inclusive screen endpoints
from (row 0, column 0) to (total rows minus one, columns minus one).
Use only the alternate screen's own rows when active. Clear stale word and
drag anchors. Empty bounds or empty formatted content clear selection.
Keep the viewport offset. Reuse `selected_text()` with unwrap enabled,
`_update_copy()` and visible-only `highlight()`. Do not write the clipboard
until Copy. The operation selects a snapshot, never automatically appended
lines. Retain existing tracked-reference mutation behavior for output,
resize, eviction and screen changes. Release refs on every path. Clear an
invalid selection safely if a reference is unavailable.

Use the same operation from menus, shortcuts and later commands. Test
offscreen endpoints, empty and whitespace rows, hard breaks versus wraps,
wide glyphs, reflow, alternate screen, eviction and Copy availability.
Measure formatting time during continuous output with a large selection.
The existing before/after text comparison scales with selection size.
Keep this visible in performance results before considering optimization.

## 2 · Pane actions, GRIP and terminal input

### Host contract

The shared controller is toolkit independent. Preserve existing constructors,
transport signals, scroll and copy callbacks. Offer an optional controller
binding on the UI thread. A standalone widget gets a local controller by
default. No second owner of the shell or native terminal is introduced.

| Proposed operation | Contract |
|---|---|
| `bind(pane_id, on_event, config)` | Attach once, return a handle with a unique mount generation. Supply current focus, copy, viewport and scale facts on initial subscription. |
| `handle.configure(config)` | Replace a validated immutable snapshot of host action IDs, mappings, theme, family, resize mode and base scales. Identical values have no effects. |
| `handle.execute(command)` | Deliver one typed command to that live pane, never to the current global focus. Return applied, unavailable, invalid or stale. |
| `handle.close()` | Invalidate before teardown. Repeated close is safe. Rebinding uses a fresh generation. |

The host declares an immutable set of case-sensitive, nonempty
`host_action_ids` in each configuration, empty by default. IDs belong to
one binding generation, separate from built-in names. The host callback
implements their behavior. Validate every host target against the incoming
set at bind and configure time. Reject an invalid initial bind without
displacing local routing. Replace IDs and mappings atomically, removing a
registration only alongside all references. Validate queued requests against
the same configuration revision before delivery. Expire superseded requests.
Close drops registrations. Standalone mode has no host IDs.

A bound handle replaces local request routing, never layers a second
dispatcher on it. Reject a second live binding. Explicit unbind via close
restores a fresh local controller if the widget remains attached. Widget
detach instead disables all routing. Invalidate queued tasks, callbacks,
captures and binding-owned timers first. Release subscriptions and
binding encoder resources. Surface geometry timers survive controller
replacement. Only widget detach cancels all timers before transport shutdown.

Each immutable event carries pane ID, generation, monotonic per-mount serial
and a tagged payload. Facts are FocusChanged, CopyAvailableChanged,
ViewportChanged (offset, visible, total) and ScaleChanged (effective pair).
ActionRequested carries a built-in command and arguments or registered host
action ID, with source menu or shortcut. Send no raw keystrokes, clipboard
data, selection content or shell stream through GRIP.

```mermaid
flowchart LR
    W[Terminal] -->|facts and requests| M[Pane model]
    M -->|input taps| G[GRIP state]
    G -->|use_grip| V[PyRolyze view]
    V -->|configure| W
    M -->|execute once| W
    W <-->|bytes| S[Shell transport]
```

For a hosted example, use the application's existing GRIP session and a
named child context per pane. Keep the optional adapter in the example or
a lazily imported member module. Set pane input taps from committed facts.
The PyRolyze component reads configuration via `use_grip`, subscribes and
unsubscribes with its mount lifecycle, and applies configuration after
render. Observe Copy availability for menu enablement. Do not derive a
command from a boolean or execute during rendering. For a theme choice the
model updates the configuration tap. For Copy it calls execute once with
the originating request token. The local model performs equivalent actions
without GRIP.

Serialize UI operations. Publish facts after mutation and reference release,
coalescing unchanged values. Consume a matched gesture before invoking
external code. Each request permits one synchronous reply through its
origin handle. Consume its serial before executing and reject duplicate,
expired or wrong-generation replies. Independent programmatic commands
have their own invocations. Queue nested notifications until dispatch
unwinds. Recheck mount and input ownership after external calls or dialogs.
On failure report an action ID and reason without content. No retry or
fallthrough. Never send a stale command to the current pane. Preserve
`paste_bytes` confirmation and bracketed encoding, cancelling after loss of
the originating interaction, session change, or detach.

### Keyboard and pointer routing

1. Exclude foreign windows, owned dialogs and menus. Let the toolkit finish
   composition. Normalize logical key, modifiers, committed text, repeat and
   press/release from Qt and Tk. Distinguish Command and Control on Mac.
   Preserve composed text and AltGr. Translate controls once even when the
   toolkit also provides a text character. Intercept native shortcut handling
   for owned chords only. Replace overlapping Tk bindings and Qt Tab handling
   with one dispatch per physical input.
2. Per-pane overrides precede defaults, then normal encoding. Accept one
   binding per normalized chord in an override snapshot. Targets are typed
   built-ins (including scroll, selection, family, theme, resize and scales),
   registered host IDs, a replacement chord, or explicit trusted bytes.
   Validate the whole table before swapping. Reject duplicates, unknown
   actions and malformed fields with the prior table intact. Empty restores
   defaults. An explicit pass-through suppresses a default and invokes the
   encoder. Never evaluate configuration or recursively remap a replacement.
3. Latch handling through release even when configuration changes. Local
   actions run on first press only. Consume repeat and release. A disabled
   action still consumes the chord. Shell remaps encode once per intended
   press or repeat and respect protocol release support. Text commits and
   terminal replies bypass remapping. Only real user input follows the
   viewport to bottom. Keep replies on their existing transport path.
   Install the latch before dispatch so a callback may transfer focus
   immediately. On keyboard focus transfer, popup/dialog entry, cancellation,
   unbind, rebind or detach, retire the old input epoch and clear its latches.
   Release protocol-held keys only to the original live session if required.
   A receiving surface consumes repeats and releases without a corresponding
   press in its own epoch. Never reinterpret them as new presses. A fresh
   physical press always starts a new latch using the current map even if
   release was lost. Ignore synthetic repeat releases. For owned menus
   suppress downstream release and repeat leakage on dismissal.

   Check native repeat flags and physical key identity. Where Tk presents
   repeat as release/press pairs, collapse same-key pairs with matching
   timestamps before dispatch. Probe platform repeat metadata across focus
   changes, including between processes. If an orphan cannot be distinguished
   from a fresh press, investigate native event hooks in the member adapter
   and mark the affected platform gate open until demonstrated. Do not
   suppress a later genuine press solely because the key was once held.
4. Prefer the installed Ghostty key and mouse encoders. Inspect the binding's
   event setters, initialize per session, refresh from terminal modes before
   encoding and free on detach. Probe key up/down, application cursor mode,
   Home, End, Page Up/Down, F1–F12, Alt/Ctrl/Shift arrows and text. Compare
   captured foreground bytes with expected xterm sequences and editor
   behavior. Where supported routes fail, isolate a tested member-local
   translation for the affected modes. Report remaining gaps instead of
   silently stripping modifiers. No dependency upgrade assumed.
5. Use the existing grid geometry for pointer coordinates. Without reporting,
   use local selection, menu and scroll. With reporting active, give the
   requested buttons, motion and wheel to the application. Shift at gesture
   start forces local interaction. Claim a reported secondary click so it
   cannot also open the popup. Latch owner through release, capture the
   pointer and clamp outside drags to the last valid cell. Cancel on loss,
   mode change or detach. Release reported held buttons before resetting
   where the same session and protocol permit. Never forward a delayed
   release to another session. Test press-only, normal, drag, all-motion and
   SGR coordinate modes with mouse-aware programs. Preserve host scrollbar
   access independently.

**Dispatch gate.** Capture only synthetic input. Two successful Copy gestures
must produce two commands, zero shell bytes and zero replays after a theme
change. A host-only action also emits zero bytes. Paste and shell remaps emit
exactly their intended bytes once. Exercise opposite mappings in A and B,
Ctrl-A, Ctrl-C, Tab, safe and cancelled Paste, invalid maps, callback failure,
detach in a callback, repeated bindings and stale commands. Run with and
without GRIP. Check PTY bytes, ConPTY foreground key behavior and native Vim.

**Registration trace.** Register `build` and its shortcut on B only.
Reject `biuld` on update, retaining B's working map. Invoke once with no
shell bytes. Reject removal while referenced, then remove both atomically.
Verify no exposure to A or a new binding of B.

**Lost-release trace.** Hold a host shortcut in B that opens a dialog or
activates A, allow repeats, release elsewhere and return. Press again.
Expect exactly one host invocation per fresh press and zero input bytes
in both shells. Repeat across popup dismissal, cancellation and rebind
with a different action. No retired latch may swallow the new press.

## 3 · Geometry and independent scale

The host supplies base Scale and Font scale in Gryth units. Represent layout
as integer ticks 14–30 divided by 20, default 20. Represent font scale as
ticks 10–30 divided by 2, default 20. Validate finite values in range before
normalizing to the nearest tick using Gryth's ties-to-even rule. Reject an
invalid snapshot atomically. Each axis has a nullable pane override. Plus
and minus step from its effective value and disable at bounds. Reset clears
only that override. A changed host base updates unoverridden axes immediately.
Reset to the latest host values or standalone defaults. Display effective
values and enable reset whenever an override exists.

Compute once from the unscaled base, in toolkit logical pixels. For layout
factor L and font value F use nearest whole pixels with half rounded up.

| Metric | Formula |
|---|---|
| Inset per side | round(24 × L) |
| Normal and bold fixed font | round(17 × F / 10) pixels in the chosen family |
| Line spacing | round(4 × L), with top offset half rounded down |
| Cell width and height | Measured fixed advance and measured line height plus spacing, each at least one |
| Columns and rows | Floor of available dimension minus both insets, divided by cell dimension, minimum one cell |

Measure after resolving the font using Qt font metrics or Tk negative pixel
sizes. A size step can map to the same pixel value. Keep the logical setting.
Scale only terminal-owned spacing and controls. Host scrollbars and menus
keep native sizing. Do not apply host scale twice. Exclude the scrollbar
allocation from available bounds. Use the same immutable metrics for initial
size, Qt translation and baseline, Tk canvas placement, selection, cursor,
clipping, scroll and input. Qt subtracts inset once. Tk canvas coordinates
are already local. Reject clicks in padding. Clip the minimum grid if needed.

The attached surface owns dirty bounds, geometry revision, scheduler and
last successful grid notification. Callbacks resolve the current controller
at execution and never capture a retired binding. Closing to standalone
retains the last effective geometry as its local starting values. On close
or bind, mark geometry dirty and schedule one reconciliation with the
current resize policy even without another window event. Coalesce immediate
rebind and local handoff in the same turn. Invalidate prior timer revisions
only when scheduling their successor or flushing synchronously. Recheck
the revision and attachment on expiry. Detach discards dirty work.

Recompute from the newest bounds, family, display metrics and effective scales
as one UI-thread operation. Invalidate obsolete pending callbacks including
Aqua tracking timers. Keep existing 30 ms pause and 40/100 ms live policies
for ordinary window drags. An explicit scale change flushes current bounds
once. Resize Ghostty through tracked selection mutation, refreshing cell pixel
dimensions even if the row and column count stays equal. Notify the same PTY
only for a changed grid. Redraw and refresh scrollbar and hit tests even when
counts are unchanged. Reject unmeasurable fonts before committing. If a PTY
resize fails, expose the failure and stop input to that broken session until
resynchronized or explicitly closed. Never silently replace the shell.

**Geometry gate.** Use adjacent distinct glyphs. Recompute each target center
after every scale change and test the glyph actually painted there, plus both
sides of each inset. A stationary pointer may now hit another character.
Test min/max, fractional steps, invalid input, both reset orders, simultaneous
host changes, font changes, pending drags, high DPI, reflow, scrollbar edge,
unchanged grid with new metrics and child dimensions after settling.

**Handoff trace.** Resize once in pause mode. Close the binding before
expiry. With no further resize events check the painted grid, hits and child
dimensions after settling. Repeat with an immediate new binding, different
scales and a queued old timer. Expect only the final geometry and a single
child resize if counts changed, none if unchanged. Repeat with a full
detach and expect no callbacks or child resize.

## Evidence required for implementation

Use the [plan matrix](TerminalPriorityPlan.md#verification-and-handoff) for
all three gates. Record platform-specific limitations separately from passes.
Include a two-pane GRIP example and standalone examples. A design GO accepts
no runtime claim. Existing encoder symbols are evidence for a feasibility
test only. A missing native input hook or binding feature requires concrete
evidence and a localized alternative before proposing external work.
