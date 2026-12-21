# TerminalPhase2 — STATE-AXIS REVIEW

**Review object:** `pyrolyze-tty` phase 2 at `f521306ae6f5334d789177708564544f48808755`, committed.
**Baseline:** Member `ee6de64bee7ee9b417706418c63beb291a894cb6`, workspace `e2f5f7e369fc94d47d95d95e38949e2c0977f399`. Both HEADs verified unchanged at entry and exit.
**Date:** 2026-12-21
**Axis:** State transitions, ownership, teardown and recovery. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — Four P2 findings block.

---

## 0. Evidence base

Inspected `git diff`, `git show` and numbered sources. Read R3–R4, frontend and README contracts at `a9e76269`, design §2, plan 2A–2D and decision at `ddcff75a`. Traced controller, adapters, viewport, GRIP example, `test_controller.py:93–227` and `test_transport_input.py:15–95`. No tests run.

## Problem, requirement provenance, and scope

The operator authorized phase 2 pane actions, GRIP and terminal input within `pyrolyze-tty`. Existing Ghostty encoders and optional GRIP integration support localized fixes. Dependencies remain reference-only. No infrastructure prerequisite established.

## 1. Findings

### [P2-1] Architectural root — paste requests survive retirement of their input epoch

`controller.py:179–194,218–240`, `input.py:27–43`, `widget.py:287–315`, `tk_widget.py:188–216`. During a shortcut Paste callback, move focus from B to A before synchronously replying. B retires input but retains `_reply`. Safe clipboard text skips confirmation and `_user_input` snapshots B’s **new** epoch, sending to B after ownership loss. Design §2 requires cancellation. Associate interaction-originated Paste with its originating epoch and invalidate it on retirement, preserving independent commands. Test focus transfer before reply and during clipboard retrieval on both adapters, expecting zero bytes.

### [P2-2] Architectural root — viewport publishes before completing terminal access

`viewport.py:75–78,117–142,182–189`, `input.py:38–43`. Select text, then type. A `copy_available=False` callback can detach and dispose of the caller-owned terminal per README:128. `follow_input` resumes and calls `refresh()` on that disposed terminal before `_user_input` checks ownership. Selection invalidation during `feed` has the same problem. Defer publication until the outer mutation completes or guard every continuation after callbacks. Test detach and terminal disposal from this fact during typing and overwrite, asserting no subsequent terminal access or input.

### [P2-3] Architectural root — pointer release disregards physical button identity

`input.py:105–122`, `widget.py:251–272`, `tk_widget.py:145–147`. Press left, press right, release left while holding right. The second press cancels left, then either adapter reports the left release as right, prematurely ending the right drag. On Tk X11, a wheel button release can also terminate an active drag. R3 requires correct release and motion reporting. Track physical-to-logical button ownership and ignore unrelated releases. Exercise overlapping buttons and wheel-during-drag in SGR mode.

### [P2-4] Architectural root — repeat classification depends on surviving local state

`tk_widget.py:248–269`, `widget.py:367–375`, `input.py:45–66`. A Windows Tk receiver with empty `_held` classifies an incoming held-key repeat as fresh. Qt depends exclusively on `isAutoRepeat()` for ordinary keys. The lane owner separately confirmed Windows cross-process orphan repeats on both adapters. This violates the design’s lost-release gate. Establish reliable native repeat classification and test cross-process transfer, continued hold, release and fresh press. Require zero orphan bytes/actions and exactly one fresh invocation.

## 2. Invariant analysis

Invalid maps preserve prior registrations. Reconfiguration expires queued requests. Reply consumption precedes execution. Close clears old-generation callbacks and registrations. Selection references are freed before publication. No persistent-state migration applies.

## 3. Risks and next action

Keep exit 2 open. Correct the four ownership failures and rerun native lost-release and reentrant lifecycle checks before phase 3.
