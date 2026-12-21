# TerminalPhase3 — STATE-AXIS REVIEW

**Review object:** `pyrolyze-tty` correction `2e86776a84d989c07dc5445d3fbd7a738fe0cad2`, committed  
**Baseline:** `342ec5a5fc8634801086e6a1253e7fd6cc66b000`, workspace `7917fc45e3e224275927d75eb116a7d4f8fec46a`  
**Date:** 2026-12-19  
**Axis:** State transitions and recovery. Independent, adversarial, read-only. No parallel review evidence used. Filed verbatim by the lane owner.

**Verdict: GO** — No open findings.

---

## 0. Evidence base

Both HEADs matched before and after inspection. Reviewed `git diff`, prior State report, remediation plan, R1–R5 and frontend guidance at `a9e7626`, design §3, plan 3C and decision at `ddcff75`. Inspected `viewport.py` 148–191, `geometry.py` 93–150, `controller.py` 218–315 and changed tests. No tests run.

## Problem, requirement provenance, and scope

Operator-authorized independent scaling requires matching child and Ghostty dimensions under R5. Serializing existing member callbacks resolves reversed writes locally. Dependencies and PTY protocols remain reference-only. No new prerequisites.

## 1. Prior finding closure

| Finding | Disposition | Evidence |
|---|---|---|
| P2-1 | Closed | `test_shell.py` 37–70 checks both write orders, obsolete failure, final child dimensions and Qt notification. |

## 2. Invariant analysis

Nested resizes update Ghostty without issuing child writes. The outer callback reconciles afterward, including return to the original grid. Detach stops reconciliation. Exhausted feedback suspends input and permits retry. Both adapters cover combined configuration failure and recovery. No new architectural causes identified.

## 3. Risks and next action

Asynchronous ConPTY acknowledgement remains outside this correction. Proceed to phase acceptance.
