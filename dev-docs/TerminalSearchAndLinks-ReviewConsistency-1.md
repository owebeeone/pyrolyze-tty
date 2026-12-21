# TerminalSearchAndLinks — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/TerminalSearchAndLinks.md`, review draft, remediation 1
**Baseline:** `pyrolyze-tty` at `2abea7e717d18d82c70694137de0f506ef2f7c1d`, read via `git show HEAD:`
**Date:** 2026-12-19
**Axis:** Contract and integration consistency. Independent, adversarial, read-only. The other axis runs in parallel. Filed verbatim by the lane owner.

**Verdict: GO** — Prior P2 closed. No new findings or architectural causes.

## 0. Evidence base

Read First use cold, then design 1–280, `TerminalFollowUpRequirements.md` 1–226, prior consistency review and merged remediation plan. Compared `git diff HEAD^ HEAD` against `50b0375c5e72124f387ef76182ba668fd1e01b5e`. Inspected controller 95–290, input 53–131, Gryth plugin 18–100, viewport tracking and pane taps. HEAD and the three authorized untracked records remained unchanged.

## Problem, requirement provenance, and scope

The user requested a plan for concurrent search, GRIP activation, declarative UI and host link menus. R4 and R8 require one-shot choices despite synchronous reply expiry. A TTY-local token suffices. Native probes and fallback support keeping dependencies reference-only. Only TTY documents and review records are authorized.

## 1. Prior finding closure

| Finding | Replayed counterexample and disposition |
|---|---|
| P2-1 | Closed. After `_drain` clears `_reply`, Open uses a fresh command without `request`. Consumption precedes execution. Replay, dismissal and rebind prevent further opens. Synchronous replies retain identity checks. See 104–117, 240–252. |

## 2. Invariant analysis

Changed lines 156–163 cover detached `Shell.poll` writes. Lines 193–207 and 253–258 bound worker replies and capture expansion separately. Find dismissal, clearing, independent revisions, Shift routing and ordinal updates remain consistent.

## 3. Risks and next action

Native range feasibility remains unverified. Advance the design to verdict merge.
