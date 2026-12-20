# PyRolyze TTY follow-up requirements

**Draft for review · Tk and Qt · Local and embedded terminals**

This is a gap inventory for Tk and Qt. The immediate priorities are reliable
everyday interaction and host control through GRIP. Standalone terminals
should remain useful without a GRIP session.

This document records the follow-up discussion. It authorizes no implementation.
**R** identifies requested behavior, **P** a proposed design or default, and
**Q** a decision still open. Acceptance examples describe future tests.

## Scope and priorities

The target is one PyRolyze TTY package with independently installable Tk and
Qt frontends. Preserve the [existing frontend boundary](FrontendBoundary.md),
interactive shells, selectable resize timing, themes, and selection through
scrolling and reflow. Both toolkits should expose the same logical behavior.

| Priority | Requirements | Outcome |
|---|---|---|
| Top | R1 · Focus and cursor, R2 · Select All | See which terminal receives input, activate it on right-click and select its full history. |
| Top | R4 · GRIP events and commands | Let the host observe and control each pane consistently. |
| Top | R3 · Terminal input and mappings, R5 · Font and layout scale | Support familiar keys, mouse input, configurable actions and independent Gryth-compatible scales. |
| Likely wanted | R8 · Links and application-defined text rules | Let the host style matches and offer context-specific PyRolyze menus through GRIP. |
| Nice to have | R6–R7 · Scrollback search | Search one or more panes for multiple terms with a PyRolyze Find window. |

These priorities express interest, not a delivery schedule. Link handling
can stand alone. Its styling and menu actions do not require Find, indexing
scrollback or navigating results. Search-related events in R4 apply only
if search is added.

Search merits its own work item. One host searching several local panes does
not require a shared terminal service. Remote sessions, a Gryth plugin,
direct AppKit support and host window management are separate projects.
Gryth, GRIP, PyRolyze, Ghostty, the transports and GWZ are references for
this draft. No dependency or infrastructure changes are assumed.

## R1 · Focus and cursor

- Activate the clicked terminal window and focus its surface when selection
  starts or the user right-clicks. Preserve an existing selection on right-click.
- While the popup is open, route arrows, Enter and Escape to the menu. After
  dismissal or a local action, return typing to the originating terminal.
  An action that deliberately opens a different view may transfer focus there.
- Show a vertical bar with keyboard focus and a hollow cell outline without
  it. Repaint on focus changes even when the shell is idle. Keep the underlying
  character readable and respect an application hiding the cursor.

**Acceptance.** Start in window A, right-click inactive terminal B, navigate
the menu and dismiss it. Type in B without another click. A receives no keys.
Repeat with Paste and with A in a different application. Check actual keyboard
delivery and cursor appearance, including on macOS. A widget focus flag alone
cannot demonstrate window activation.

## R2 · Select All

Expose Select All through both PyRolyze menus and the keymap. Include the
active terminal's retained scrollback and visible contents, including rows
outside the viewport. Update Copy availability and use the existing plain-text
copy behavior. Preserve logical text across soft wraps.

**P.** Default to Command-A on macOS and Ctrl-Shift-A on Windows and Linux.
Keep Ctrl-A available to programs. Test from the middle of history with a
line wider than the viewport, then resize, scroll and copy.

## R3 · Terminal input and configurable mappings

- Provide xterm-compatible Home, End, Page Up, Page Down, function keys and
  modified arrows. Respect terminal modes and distinguish modifiers when the
  protocol allows. Shell and editor commands remain the program's choice.
- Support mouse reporting when the foreground application requests it.
  Forward requested clicks, releases, motion and wheel input. Preserve local
  selection and scrolling otherwise, with a way to override reporting.
- Accept a host-supplied, per-terminal keymap in one format for both toolkits.
  A binding may invoke a built-in terminal operation, request a host action,
  or send a remapped key or input sequence. Unmapped keys retain defaults.
  A consumed local shortcut must never also send bytes to the shell.

**Acceptance.** Capture actual input in a foreground program. Distinguish
Left from Ctrl-Left and exercise navigation and function keys. Verify mouse
reporting on and off in a terminal editor. Bind the same shortcut differently
in two panes. Check that changing one mapping leaves the other pane alone.

## R4 · GRIP events, state and commands

Provide a typed event callback per terminal. The application must be able to
identify the originating pane even if focus changes before it handles the
event. Route menu and keyboard requests through the same action model.

```mermaid
flowchart LR
    T["Tk or Qt terminal"] -->|Typed events| M["Pane model"]
    M -->|Update input taps| G["GRIP state"]
    G -->|use_grip| P["PyRolyze components"]
    P -->|Configuration and menu state| T
    M -->|One-shot commands| T
    T <-->|Input and output| S["Local shell via PTY or ConPTY"]
```

| Contract | Examples |
|---|---|
| Terminal reports facts | Focus changed, Copy availability changed, viewport moved, search match activated |
| Terminal requests an action | Copy, open a context menu, invoke a host-defined function |
| Host supplies observable state | Keymap, theme, scales, resize mode, active search terms, text rules |
| Host issues individual commands | Paste, Select All, scroll to bottom, jump to the next match |

**P.** Bind an `on_event(event)` callback to a pane model. Model intent
methods update input taps in that pane's GRIP context. PyRolyze components
observe values with `use_grip`. Execute commands once per request, even when
successive requests are identical. Applying state must not echo the original
action. Keep shell bytes and drawing outside the state graph. A standalone
host supplies default behavior.

**Acceptance.** Select text in B. Only B's Copy action becomes available.
Invoke Copy twice, once by menu and once by shortcut. Observe two commands,
no shell input and no replay when the theme changes. Unmounting B stops
callbacks for B.

## R5 · Independent font and layout scale

Expose independent controls through PyRolyze, mapped shortcuts and GRIP.
Support increase, decrease and reset. Keep font family separate. Allow a
future Gryth plugin to consume existing appearance settings directly.

| Gryth setting | Existing range and step | Proposed TTY behavior |
|---|---|---|
| `ZOOM` · Scale | 0.70–1.50 by 0.05, default 1.00 | Scale padding, spacing and control dimensions. |
| `FONT_SCALE` · Font scale | 5–15 by 0.5, default 10 | Apply the value divided by 10 to the base font size and remeasure cells. |

**P.** In a hosted pane, reset returns to current host values. In standalone
mode, reset returns to defaults. Avoid scaling a dimension twice.

**Acceptance.** Change each control in isolation. Keep the shell alive,
preserve selected text, and update Ghostty and the PTY to the same whole-cell
geometry. Verify that the scrollbar stays at the edge and hits still land
on the correct character.

## R6 · Search within one terminal

- Search the retained text model, including offscreen history and visible
  rows. Find logical text across soft wraps. Draw only visible highlights.
  Distinguish the current match from other matches and normal selection.
- Render the Find window declaratively in PyRolyze for Tk and Qt. Offer
  query entry, result count, Next and Previous. Reveal the chosen result.
- Expose search through GRIP even with the Find window closed. Allow the host
  to start, change or clear a query and navigate directly to a result.
  Expose progress, count, current match and location.
- Clicking a highlighted result makes it current and reports the terminal,
  term, match number and text range to the host. Update the Find UI too.

**Acceptance.** Search a long build log while output continues. Navigate
to an offscreen hit. Click the seventh match and verify that both the host
and the Find window show “7 of 23”. Close Find and navigate from the host.
Verify no query text or navigation keys leak into the shell.

## R7 · Concurrent terms across terminals

The host can target one or several terminals with the same query or set
of terms. Each term has its own identity, text, highlight style, count and
current result. Add, update or remove one without resetting the others.
Support several terms simultaneously without a fixed four-term limit.

**P.** Keep results per terminal and term. Let the host combine them in a
stable order and offer navigation within one term or across all active
terms and panes. Use a query revision to discard stale results. A match
number is a display position, not a permanent identity.

**Acceptance.** Search two terminals for `error`, `warning`, `timeout` and
`retry` with four styles. Click the third timeout in Build. The host sees
“Build · timeout · 3 of 4” and its location. Jump to a result in Test.
Remove only `warning`. Resize a pane, append output and close a pane while
a search is running. No stale result should target a different terminal.

## R8 · Links and application-defined text rules

The host supplies named matching rules and controls how matched text looks
and responds. Support literal text, regular expressions with capture groups
and terminal hyperlinks. A rule may set foreground, background or underline
independently, handle clicks or right-clicks, or provide styling alone.
Decorations leave shell bytes, underlying cells and copied text unchanged.

| Example | Host styling | Example PyRolyze menu |
|---|---|---|
| Web link | Underlined | Open Link, Copy Link Address |
| `src/main.py:42` | Blue underline | Open at line 42, Copy path |
| `BUILD-173` | Purple text | View issue, Copy issue ID |
| `ERROR` | Amber background | Show related errors, Filter log |

Send the interaction through the same pane callback and GRIP model. Include
the terminal, rule, matched text, text range, captures, destination if
present, gesture and pointer location. Let the application supply a
context-specific PyRolyze menu. Show the link destination before opening it.
Dismissing the menu performs no action. Preserve the normal menu when no
rule handles a local right-click.

**Acceptance.** A rule such as `(?P<path>[\w./-]+\.py):(?P<line>\d+)`
identifies the path and line separately. Right-click the example and verify
the host receives both fields. Choose Open once, dismiss a second time,
then copy the text and verify it is unchanged.

## Open decisions and verification

- **Q1.** Which mappings win when a host shortcut, local text rule, search
  highlight and application mouse mode compete? Which modifier requests
  local selection? Define behavior for overlapping matches and duplicate bindings.
- **Q2.** Specify search case sensitivity, wrapping, match order, numbering
  across panes, and behavior on overwrite, history eviction and alternate screens.
- **Q3.** Choose limits for regular expression work and long histories.
  Decide which link schemes and host actions are allowed. Treat printed
  terminal text as data, never an instruction to execute.
- **Q4.** Define how explicit program cursor shapes and colors interact with
  focus, selection and theme overrides. Confirm modifier defaults per platform.

Run the relevant scenarios on both frontends on macOS, Windows, Raspberry Pi
Linux and WSL. Use a mapped desktop for activation and input checks. Repeat
the held-corner resize, live-shell and Vim redraw tests. Measure input latency
and redraw work with a large grid and continuous output before setting a
performance budget. The current full-grid scan is a known follow-up.

Other comparison items remain candidates only. These include prompt navigation
and command output selection through shell integration, additional text styles
(italic, underline, strikethrough and dim), ligatures, complex text shaping
and inline graphics. See [Ghostty features](https://ghostty.org/docs/features)
and [scrollback search](https://ghostty.org/docs/install/release-notes/1-3-0#scrollback-search)
for reference behavior.
