# TerminalPhase1 — CODE-AXIS REVIEW

**Review object:** `pyrolyze-tty` remediation 1 at `2287876714a3fb30f25ae014535287e49ae06e74`, under review.
**Baseline:** Member `258088d8181add1bbc790630e0efac6165068052`, workspace `ccae76b7311c1fef71fa8a983c62231cf8d58619`.
**Date:** 2026-12-19
**Axis:** Interfaces, ownership and compatibility. Independent, adversarial, read-only. The parallel axis contributed no evidence. Filed verbatim by the lane owner.

**Verdict: GO** — All three prior findings closed. No new architectural defects identified.

---

## 0. Evidence base

Both HEADs matched before and after inspection. Read README cold, prior Code review, remediation plan, `git diff` runtime and test changes, R1–R2 and frontend boundary at `a9e76269`, design §1 and implementation plan Phase 1 with decision at `ddcff75a`. No tests permitted.

## Problem, requirement provenance, and scope

The operator authorized member-only fixes for misdirected typing, cursor feedback and full-history selection. Local adapters suffice. Dependencies remain reference-only. README covers defaults, dismissal and clearing. Overrides follow in Phase 2.

## 1. Prior finding closure

| ID | Retraced counterexample and correction |
|---|---|
| P2-1 | Closed. `tk_widget.py` 41–55, 104–120 activates before bare host bindings or mounted popup, preserving selection. |
| P2-2 | Closed. `widget.py` 193–205, 270–274 passes subclass and Actions events through while suppressing duplicate custom requests. |
| P3-1 | Closed. `viewport.py` 190–203 cancels ordinary and word drags before replacing endpoints. |

## 2. Invariant analysis

`test_shell.py` 37–174 and `test_tk.py` 71–199 cover these paths and fresh drags. Tk shortcut gating also blocks modal and detached dispatch. Detach unregisters context callbacks.

## 3. Risks and next action

Confirm Exit 1 desktop evidence before Phase 2. Mocked Tk menus and directed Qt events cannot establish cross-application keyboard delivery.
