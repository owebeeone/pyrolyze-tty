# TerminalSearchAndLinks — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/TerminalSearchAndLinks.md`, review draft, 2026-12-19<br>
**Baseline:** `pyrolyze-tty` at `50b0375c5e72124f387ef76182ba668fd1e01b5e`, read via `git show HEAD:`<br>
**Date:** 2026-12-19<br>
**Axis:** Contract and integration consistency. Independent, adversarial, read-only. The other axis runs in parallel. Filed verbatim by the lane owner.

**Verdict: NO-GO** — One P2 blocks. I pre-commit to GO on a revision resolving P2-1 as specified.

---

## 0. Evidence base

Read design lines 1–243, `TerminalFollowUpRequirements.md` 85–118 and 139–211, `controller.py` 101–170, 197–225 and 253–290, `input.py` 53–95 and 115–131, `gryth_plugin.py` 18–90, viewport tracking and pane example call sites. HEAD matched and status was clean at both checks.

## Problem, requirement provenance, and scope

The user requested a focused plan for concurrent search, GRIP activation, declarative UI and host link menus. R4 and R8 require one-shot actions after user choice. Existing synchronous replies cannot span deferred menu interaction. A TTY-local contract suffices. Only TTY documents and review records are authorized. Dependencies remain reference-only. The native probe and local fallback support that boundary.

## 1. Findings

### [P2-1] Deferred choices lack a valid controller request lifetime

Design 100–110 and 217–220 prescribe existing request dispatch and consuming the request on selection. `Handle._drain` clears `_reply` when the callback returns. `execute` rejects a later reply or a different command (controller 205–214, 265–271). Open a declarative menu, return from the callback, then choose Open. Reusing the request yields STALE. Specify a separate single-use menu token and fresh choice command, retaining synchronous reply semantics. Test delayed selection, duplicate submission, dismissal and rebinding. Only the first valid choice executes.

## 2. Invariant analysis

Shift routing, duplicate chord rejection, remount ownership, independent term revisions and ordinal renumbering agree with the baseline.

## 3. Risks and next action

Native range feasibility remains explicitly deferred. Clarify menu lifetime before implementation.
