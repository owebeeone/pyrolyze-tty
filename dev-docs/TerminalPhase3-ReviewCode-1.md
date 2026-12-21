# TerminalPhase3 — CODE-AXIS REVIEW

**Review object:** Phase 3 correction `2e86776a84d989c07dc5445d3fbd7a738fe0cad2`, under review.  
**Baseline:** Member `342ec5a5fc8634801086e6a1253e7fd6cc66b000`, workspace `7917fc45e3e224275927d75eb116a7d4f8fec46a`. Both HEADs verified unchanged.  
**Date:** 2026-12-19  
**Axis:** Interfaces, ownership and compatibility. Independent, adversarial, read-only. Filed verbatim by the lane owner.

**Verdict: GO** — zero open findings.

## 0. Evidence base

Inspected README 134–173, correction plan, prior code review, `git diff`, controller 218–385, viewport 148–191, widget 353–358 and changed controller, shell and Tk tests. Checked requirements and frontend baseline at `a9e76269`, design §3, implementation plan 3A–3C and decision at `ddcff75a` via `git show`. No tests run.

## Problem, requirement provenance, and scope

Operator-authorized R5 requires independent scaling and synchronized geometry. Local controller and viewport corrections preserve transport contracts. Dependencies remain reference-only. No new prerequisites.

## 2. Invariant analysis

| Prior finding | Closure |
|---|---|
| P2-1 | Closed. Combined theme and font changes, identical retries and family commands report failed geometry. Both adapters test suspension and recovery. |
| P3-1 | Closed. Explicit F8 wins. Removing it restores the default accelerator. |

Serialized notifications reconcile early writes, late writes and obsolete failures against current Ghostty counts. Qt suppresses superseded notifications. No new architectural defect identified.

## 3. Risks and next action

Nonsettling feedback stops after 16 attempts. Retain the documented Windows reset workaround. Accept the correction.
