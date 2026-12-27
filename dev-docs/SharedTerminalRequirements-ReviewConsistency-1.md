# SharedTerminalRequirements — CONSISTENCY-AXIS REVIEW, ROUND 1

**Review object:** `dev-docs/SharedTerminalRequirements.md`, discussion draft, 2026-12-21  
**Baseline:** `pyrolyze-tty` at `5e700e8f54d5733b3f0bd56af395b855ff733aa0`  
**Axis:** Independent, read-only Consistency and Surface review.

**Verdict: GO** — all three prior findings closed.

| ID | Claimed disposition | Verified on corrected tree | Status |
|---|---|---|---|
| P2-1 | Bind pending input at initiation | D2 and A10 prevent delayed paste reaching the newly focused shell | Closed |
| P3-1 | Separate snapshot boundaries | A3 specifies independent CSI and UTF-8 runs | Closed |
| P3-2 | Exercise MCP replay | A13 requires both overwritten and replacement output in order | Closed |

## 0. Evidence base

Read the full draft, controlling brief, remediation plan and requirements diff from `9451eb442318831069b73fc3170f82b9a26de25c`. HEAD matched and status was clean before and after inspection.

## Problem, requirement provenance, and scope

The operator requires rapid switching, concurrent input and live MCP access. The corrections address those outcomes within documentation scope. Dependencies remain reference-only. No implementation prerequisite was added.

## 1. Findings

None open. No new root cause identified.

## 2. Invariant analysis

D1 and A11 prevent duplicate creation after lost replies. D4 and A12 reject delayed input under withdrawn authority while preserving viewing. These complement D2’s client-side target binding without changing the proposed user journey.

## 3. Risks and next action

Retention and access defaults remain open product decisions. Accept this revision for discussion only.
