# TerminalPhase1 — STATE-AXIS REVIEW

**Review object:** `pyrolyze-tty` committed correction `2287876714a3fb30f25ae014535287e49ae06e74`
**Baseline:** Member `258088d8181add1bbc790630e0efac6165068052`, workspace `ccae76b7311c1fef71fa8a983c62231cf8d58619`
**Date:** 2026-12-19
**Axis:** Interaction ownership and teardown. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: GO** — Four prior findings closed. No new findings.

## 0. Evidence base

Both HEADs matched before and after inspection. Only unrelated untracked documents appeared. Inspected `git diff`, prior State review, remediation plan, `test_shell.py:37–173`, `test_tk.py:71–200`, and adapters below. Read requirements R1–R5, boundary and README via `git show` at `a9e76269`, design §1, plan phase 1 and decision at `ddcff75a`. No tests run.

## Problem, requirement provenance, and scope

Operator-authorized R1–R2 cover inactive-window focus and full-history selection. Local adapter and viewport corrections suffice. Dependencies remain reference-only. No new prerequisites.

## 2. Invariant analysis

| Prior finding | Independent retrace and closure |
|---|---|
| P2-1 | `tk_widget.py:41–55,104–120` activates bare and hosted surfaces before host bindings. Aqua Control-click skips selection. |
| P2-2 | `widget.py:193–205,270–274` suppresses only custom dispatch counterparts. Default and actions events reach Qt. |
| P2-3 | `viewport.py:190–202` clears drag and word state. Held-button motion cannot truncate selection. Fresh presses restart dragging. |
| P2-4 | `tk_widget.py:66–71,125–131,168–176` blocks shortcuts and ordinary keys during menus, confirmation and detach. |

Tk detach removes class callbacks and cancels polling (`tk_widget.py:260–270`, `tk_popup.py:42–61`). No new architectural cause or persistent state change.

## 3. Risks and next action

Verify the separate desktop gate before advancing. Synthetic events and mocked Tk posting cannot establish cross-application delivery.
