# Terminal priorities · delivery plan

**Draft for review.** The user requested a plan for three groups, independent
reviews of the plan, then a design and another review only after plan approval.
This document covers R1–R5 of [the gap inventory](TerminalFollowUpRequirements.md).
The user identified keyboard focus leaking to a previously active window,
requested an inactive outline and active bar, Select All, per-terminal mappings
including built-in functions, GRIP access for applications, and independent
Gryth-compatible scales. The chosen order follows that discussion. Defaults
below are proposals for design review. Approval here authorizes design only.

## Boundaries and gates

- Deliver this plan, review evidence and conditional design in member
  developer docs. Future implementation would touch only PyRolyze TTY shared
  logic, Tk and Qt adapters, demo components, examples, tests and packaging.
  Keep one distribution and both independently installable extras. Existing
  GRIP, Gryth, PyRolyze, Ghostty, GWZ and shell transports are references.
  Try supported APIs first. Report a demonstrated external gap separately.
- Preserve [the frontend boundary](FrontendBoundary.md). No new service,
  plugin, remote session, AppKit frontend, link rules, Find UI, typography
  project or rendering rewrite. No publication or dependency repo changes.
- Review this combined plan on consistency and safety against the original
  request and inventory. Both must approve the same revision across all three
  phases before design begins. Repeat for the combined design with a surface
  walkthrough. Record independent verdicts and resolve blockers before any
  approval. Production changes require a separate decision.
- For future delivery, keep each phase independently testable and reversible.
  Capture baseline behavior on the same machines before the first change.
  Revert the affected member change if it fails its exit checks. Keep later
  phases off a failing base. Do not replace existing sessions for testing.

## 1 · Focus, cursor and Select All (R1, R2)

**Problem.** Existing tests check focus within one window. The reported
failure crosses windows. Both renderers draw a steady bar. Both menus lack
Select All. The shared viewport already tracks screen-relative endpoints.

1. Reproduce with two mapped windows, logging activation, menu and actual
   input destination using synthetic test data only. Compare Tk and Qt with
   a second process active. Identify whether native activation, menu capture
   or focus restoration fails before changing adapters.
2. Handle activation, menu ownership, dismissal, foreground loss and focus
   repaint in the widget and popup adapters. Preserve right-click selection.
   Keep program-hidden cursors hidden. No redraw should depend on shell output.
3. Add one shared Select All operation over retained and visible text on the
   current screen. Reuse wrapped selection formatting and Copy availability.
   Connect both PyRolyze menus and shortcuts. Start with Command-A on macOS,
   Ctrl-Shift-A elsewhere, preserving Ctrl-A. Retain local entry points for
   phase 2. Check cost of large selections on output and reflow.

**Exit.** With A active, right-click B, navigate with arrows and close with
Escape. Repeat with Enter on Paste using harmless text. Verify no events leak
to A or to B's shell during menu navigation. Verify intended Paste only once,
subsequent typing in B and no focus theft on switching away. Check idle cursor
pixels in both themes. Test Select All from mid-history, empty content, soft
wraps, alternate screen, resize and eviction. Check copied text and disabled
Copy after clearing. Preserve word drag and clipboard safeguards.

## 2 · GRIP events, mapping and input (R3, R4)

**Problem.** Menus currently call toolkit-specific methods, modifier information
is lost and pointer handling is local. Host apps need a common action path.
Build on phase 1's working controls rather than coupling fixes to GRIP.

1. Use Select All and Copy as the first end-to-end demonstration. Separate
   per-pane facts from action requests and direct commands. Exercise a real
   GRIP input tap and PyRolyze subscription, including teardown, alongside a
   standalone host. Retain existing callbacks and keep shell traffic private
   to the transport. No GRIP dependency for standalone use.
2. Normalize both toolkit inputs. Specify binding precedence, replacement,
   clearing, defaults, failure behavior and per-pane overrides. Route menu
   and keyboard actions through one dispatcher. Separate built-in actions,
   application callbacks and remapped input. Do not evaluate mapping text.
3. Probe the installed Ghostty key and mouse encoders against the active
   modes and a byte-capturing foreground program before choosing an adapter.
   Symbol availability alone is insufficient. If a path fails, test a
   member-local translation for affected cases. Document unsupported modes.
   Cover navigation, function keys, modified arrows, committed text and
   mouse press, release, motion and wheel. Define local override, menu and
   selection precedence, including focus loss during a gesture.

**Exit.** Two panes can remap one key independently. Two Copy requests execute
twice and a rerender executes none. Verify failed actions, unmount and stale
requests cannot leak input or affect another pane. Verify key sequences and
mouse modes on real PTYs and ConPTY, plus editor behavior. Check local
override, ordinary scrolling, shortcuts, Ctrl-C, Ctrl-A and bracketed paste.
Run both standalone extras without GRIP and a hosted example with GRIP.

## 3 · Independent font and layout scale (R5)

**Problem.** Font family can change but text size and layout scale lack
independent controls. Gryth already has two settings. Use them as references
without introducing a plugin dependency.

1. Map the inventory's Gryth units, defaults, bounds and increments to shared
   per-pane values. Define hosted overrides, reset, simultaneous changes and
   invalid settings. Route controls through phase 2 actions and subscriptions.
2. Apply layout scale once to owned geometry and font scale once to base
   font metrics. Centralize inset and cell calculations for sizing, clipping,
   cursor, selection and mouse hit tests. Preserve family, theme and shell.
   Resolve interactions with pending resizes and host-owned scrollbars.
3. Add both PyRolyze menus and configurable shortcuts. Demonstrate two
   hosted panes and a standalone terminal with matching effective settings.

**Exit.** Exercise independent values, extrema, fractional steps, repeated
reset, host changes and per-pane isolation. Check the same character under
the pointer, selection, scrollbar placement and matching Ghostty and child
dimensions after changes. Repeat during output, font switches and drag.

## Verification and handoff

Use existing integration tests first. Extend test_viewport.py for shared
invariants, test_shell.py and test_tk.py for hosts, test_probe.py for Qt
painting. Add narrow tests only for cases these paths cannot exercise.
Run Tk and Qt in separate processes using the [documented commands](../README.md).
Verify both PyRolyze runtime modes on Mac. Test Tk and Qt on macOS, Windows
x64, Raspberry Pi Linux and WSL. Use the Pi external XFS volume for all work,
including caches and scratch, and the designated Windows project drive.
Use isolated displays for automation and a mapped interactive desktop for
focus claims. Treat untested native behavior as outstanding, not a pass.
Use native Windows Vim for ConPTY. Record environmental skips separately.

At every exit repeat standalone launch, input, selection, scrollback, shell
shutdown, Vim redraw and the 30 ms held-corner pause on Mac Tk, plus both
live resize choices. Record platform, versions, observed events, synthetic
byte traces, geometry and pass/fail per requirement. Never log real shell
traffic or clipboard contents. Include migration notes and runnable examples
with each delivered phase. Check packaging from outside the checkout.
