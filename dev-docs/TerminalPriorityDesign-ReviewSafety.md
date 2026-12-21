# TerminalPriorityDesign — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/TerminalPriorityDesign.md`, draft at `2e058498c3f45a05e3985dd6487947f6c35ac84e`  
**Baseline:** Workspace `5b4b799a86362f6729281a4a490e63e3d91d2aa1`, member as above. Sources read with `git show`.  
**Date:** 2026-12-21  
**Axis:** Input ownership, lifecycle, failure recovery, disclosure and reflow. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — two P2 findings block. I pre-commit to GO on a revision that resolves P2-1 and P2-2 as specified.

---

## 0. Evidence base

Verified both HEADs before and after inspection. Member `git status --short` was clean. Read workspace rules, design lines 1–271, plan review decision, all three phases and verification matrix at `fd81eeede656ddd3989a24fd9bd7a7e3667d8fde`, R1–R5, frontend boundary and README at `a9e76269b97b365443a31da55dc236e409b7abd2`. No runtime tests. All three plan clarifications appear at lines 71–77, 257–262 and 206–209.

## Problem, requirement provenance, and scope

The operator reported cross-window keyboard leakage and requested focus indication, full selection, pane-directed host actions, configurable terminal input and independent scales. Existing focus tests, toolkit-specific dispatch and fixed geometry explain the gaps. The design confines proposed remedies to member adapters and shared logic. Only member documentation is authorized now. GRIP, Gryth, PyRolyze, transports, Ghostty and GWZ remain reference-only. Native activation and encoder probes precede any external proposal. No unsupported infrastructure prerequisite found. Both blockers have local remedies.

## 1. Findings

### [P2-1] Keyboard latches have no lost-release transition

Lines 56–62 and 165–185 require owned menus to consume releases and the dispatcher to latch a gesture through release. A host shortcut pressed in B can immediately open a dialog or focus A. Release there, return to B, then press the same shortcut. B never saw the release. Retaining its latch can swallow the new invocation or reuse an obsolete mapping. Clearing it without handling orphan repeats can send the held shortcut to another shell. R1 and R3 require correct recipients and no shell leakage from consumed shortcuts.

Define how the native adapter and dispatcher retire keyboard ownership on focus transfer, popup entry, cancellation and rebind. Suppress orphan repeats and releases, and recognize the next fresh press independently. Test a held host shortcut that transfers focus, releases elsewhere and is pressed again after return. Require one action per fresh press and zero shell bytes in both panes.

### [P2-2] Controller replacement can discard the final resize

Lines 116–121 invalidate timers on close while leaving the widget attached. Lines 246–255 provide no handoff for pending geometry. Resize once in pause mode, close the binding before expiry and leave the window stationary. The fresh local controller can inherit an obsolete grid indefinitely because no further resize event is required. This breaks the existing frontend timing contract and R5’s settled geometry and hit-testing requirements.

Keep resize scheduling with the attached surface or transfer the latest dirty bounds to the successor controller and reconcile once under its effective settings. Keep detach cancellation intact. Test close to standalone and immediate rebind during a pending resize with no further window events. Verify final painted cells, hits and child dimensions, with no stale callback or duplicate child resize.

## 2. Invariant analysis

Generation checks and serial consumption reject stale and duplicate replies. Paste rechecks interaction and session ownership. Explicit pointer cancellation prevents cross-session releases. Selection uses tracked references and excludes clipboard writes until Copy. Synthetic traces and content-free failures limit disclosure. Invalid scale snapshots preserve prior state, and a failed child resize suspends input.

## 3. Risks and next action

Native first-click delivery, encoder coverage and large-history costs still need empirical verification at implementation time. Revise the two lifecycle transitions and their acceptance checks, then re-review the same combined design.
