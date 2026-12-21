# TerminalPhase1 — CODE-AXIS REVIEW

**Review object:** `pyrolyze-tty` Phase 1 at `258088d8181add1bbc790630e0efac6165068052`, implementation under review, 2026-12-19  
**Baseline:** Member `ddcff75a7159c1a881da518c4628a2168c8aeff9`, workspace `135fee5f8a01cc069efd3ce465dbed83c237f268`. Read via `git show`, `git diff` and numbered source inspection.  
**Date:** 2026-12-19  
**Axis:** Architecture, call sites, compatibility and first-use controls. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — Two P2 findings block. One P3 finding remains.

---

## 0. Evidence base

Verified both HEADs unchanged at start and end. Read README cold, the phase diff including all three test files, `widget.py` 22–315, `tk_widget.py` 10–240, `tk_popup.py` 10–90, both menu hosts, `viewport.py` 64–252 and cursor visibility in `core.py` 95. Checked requirements R1–R5, README selection and FrontendBoundary at `a9e76269b97b365443a31da55dc236e409b7abd2`, baseline design §1, implementation plan Phase 1, exit instructions and review decision. No tests permitted.

## Problem, requirement provenance, and scope

The operator authorized sequential implementation and review. Phase 1 addresses inactive-window keyboard targeting, idle cursor feedback and full-history selection. R1 applies to embedded terminals too. README documents both standalone constructors, menu and shortcut defaults, Escape dismissal and selection clearing. Configurable overrides belong to Phase 2. Local widget corrections suffice. No dependency or infrastructure changes are necessary. The macOS activation helper serves the existing adapters within the member. External projects remain reference-only.

## 1. Findings

### [P2-1] Tk delegates required activation exclusively to the optional menu host

**Architectural root:** `tk_widget.py` 35–56, 76–96, `tk_popup.py` 79–90 and `tk_ui.py` 82–86. The reusable widget owns R1 focus but only `Popup.bind()` installs secondary-click handling. Embed two `TkTerminalWidget` instances as documented, focus A and right-click B on X11. B has no Button-3 activation binding. Typing continues in A. On Aqua, Control-click can instead start selection through Button-1.

Move context gesture recognition and activation into the widget, with optional popup delegation. Test bare sibling widgets and the mounted host, preserving B’s selection, delivering typing only to B and posting once when a menu exists.

### [P2-2] Qt consumes native context events it did not replace

**Architectural root:** `widget.py` 193–204 and 269–273. `_context_press` records any secondary press, while only `CustomContextMenu` emits a replacement request. Embed a `TerminalWidget` using `ActionsContextMenu` with an action, or subclass it with `contextMenuEvent`. Right-click and deliver the native mouse context event. `event()` returns true before QWidget can invoke either handler. Existing host controls disappear.

Suppress only the matching duplicate of an actually dispatched replacement. Preserve native routing for other policies. Regression-test native actions, a subclass handler and the existing single-post PyRolyze case.

### [P3-1] Select All leaves the old pointer drag active

`viewport.py` 190–201 clears `_word_anchor` but leaves `_dragging` true in both adapters. Start a left drag, invoke Select All while holding the button, then move before release. `widget.py` 211–214 or `tk_widget.py` 37 extends from the new origin, truncating the snapshot. Cancel drag state on Select All as specified in design §1. Test motion before release and a fresh drag afterward in both views.

## 2. Invariant analysis

The shared selection path uses active-screen totals, preserves offset and reuses unwrapped formatting. Tracking failures release acquired references in `finally`. Both painters draw above selection and respect hidden cursors. Qt’s shortcut path preserves physical Ctrl-A. Neither Select All menu callback writes the clipboard.

## 3. Risks and next action

Desktop activation remains unverified here. The Tk test replaces `tk_popup`, and directed Qt key events cannot establish actual cross-application delivery. Correct the adapter defects and rerun Phase 1 with mapped desktop evidence before proceeding.
