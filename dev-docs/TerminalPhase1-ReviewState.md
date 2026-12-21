# TerminalPhase1 — STATE-AXIS REVIEW

**Review object:** `pyrolyze-tty` phase 1 at `258088d8181add1bbc790630e0efac6165068052`, committed, 2026-12-19  
**Baseline:** Member `ddcff75a7159c1a881da518c4628a2168c8aeff9`, workspace `135fee5f8a01cc069efd3ce465dbed83c237f268`  
**Date:** 2026-12-19  
**Axis:** Interaction state, input ownership, teardown and failure recovery. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — Four P2 findings block. I pre-commit to GO on a revision resolving P2-1 through P2-4 as specified.

---

## 0. Evidence base

Verified both HEADs before and after inspection. Only unrelated untracked shared-terminal documents appeared in member status. Read `git diff` across the specified range, including all three test files, and inspected the implementation ranges below. Read `TerminalFollowUpRequirements.md` R1–R3, `FrontendBoundary.md` and README selection contracts at `a9e76269b97b365443a31da55dc236e409b7abd2`, plus baseline design §1, implementation plan phase 1 and review decision. No tests run under the inspection-only mandate.

## Problem, requirement provenance, and scope

The operator authorized R1–R2 implementation in this member to resolve inactive-window focus, cursor ambiguity and missing history selection. Existing toolkit adapters and Ghostty provide the necessary paths. No dependency or infrastructure changes are prerequisites. Native activation assistance stays within the adapter. Other repositories remain reference-only. Findings concern local interaction behavior and the agreed desktop gate, independent of later GRIP or mapping work.

## 1. Findings

### [P2-1] Embedded Tk terminals receive no right-click activation

`pyrolyze_tty/tk_widget.py:35–58,76–96`, `tk_popup.py:79–90`, `tk_ui.py:82–86`. The architectural root is ownership of the context gesture exclusively by an optional demo menu. Embed two plain `TkTerminalWidget` instances without `Popup`, focus A, then right-click B. No binding calls B’s `activate()`. On Aqua, Control-click can instead start selection through the ordinary left binding. This violates R1 activation and preservation for embedded terminals. Move gesture recognition and activation to the widget, with optional menu posting. Test both bare and hosted widgets with B preselected, verifying selection and subsequent typing.

### [P2-2] Qt consumes host context events it never dispatched

`pyrolyze_tty/widget.py:193–204,269–273`. `_context_press` records any secondary press, though only `CustomContextMenu` receives an early dispatch. With `DefaultContextMenu`, a host subclass overriding `contextMenuEvent` gets activation on press but loses the corresponding mouse context event before `super().event()`. The same suppression bypasses `ActionsContextMenu`. This regresses existing embedding behavior. Suppress only a counterpart already handled by the early dispatch. Test native default and actions policies alongside the existing exactly-once custom case.

### [P2-3] Select All leaves the previous drag live

`pyrolyze_tty/viewport.py:190–222`, `widget.py:205–214`, `tk_widget.py:35–37,89–96`. The architectural root is split gesture state. Begin a left drag, press Select All while holding the button, move one cell, then release. `_word_anchor` clears but `_dragging` remains true. Motion replaces the full-history extent with the pointer position, truncating Copy. Design §1 explicitly requires clearing drag anchors. Cancel the active drag when selecting all in both adapters. Test ordinary and word drags through movement and release after the shortcut, then verify a fresh drag still works.

### [P2-4] Tk shortcuts bypass suspension and teardown

`pyrolyze_tty/tk_widget.py:51–58,98–149,233–241`. Tk chooses the more specific shortcut binding instead of generic `_key`, the only handler checking `_menu_open`, `_confirming` and `_attached`. With focus still on the canvas during an owned popup, deliver the Paste shortcut using safe clipboard text. The direct `paste` binding calls `_send` despite suspension. After `detach()` and before widget destruction, Select All still accesses the caller-owned terminal. Guard every keyboard entry point through one shared eligibility check, keeping menu commands separately invokable. Extend the existing mocked-popup test with Paste, Select All and paging, and repeat after detach with terminal access instrumented. Expect no input or state access.

## 2. Invariant analysis

The shared viewport preserves scroll offset and uses inclusive screen bounds. Partial tracking failure frees acquired references in `finally` and executes the pending write once. Qt teardown cancels pending context activation, and Tk cancels pending polling. Both confirmation paths reject acceptance after detach. No persistent state or restart protocol changed.

## 3. Risks and next action

The inspected tests synthesize Qt events and replace Tk’s native popup. They cannot establish the desktop gate independently. Correct the four local defects and provide the design’s real cross-application activation, navigation, Paste, drag and idle-cursor evidence before advancing.
