# TerminalPriorityDesign — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/TerminalPriorityDesign.md`, draft at `d69fe66b784af0a3f33ce1c39b6b8393ed692ac1`.
**Baseline:** Workspace `5b4b799a86362f6729281a4a490e63e3d91d2aa1`, requirements `a9e76269b97b365443a31da55dc236e409b7abd2`, plan `fd81eeede656ddd3989a24fd9bd7a7e3667d8fde` via `git show`.
**Date:** 2026-12-19
**Axis:** Contract consistency and satisfiable gates. Fresh replacement reviewer. Independent, adversarial, read-only. Parallel review had no bearing here. Filed verbatim by the lane owner.

**Verdict: GO** — No open findings.

---

## Prior-finding closure

| Finding | Independent retrace | Result |
|---|---|---|
| P2-1 | Lines 111–124, 183–190, 242–245. Register `build` only on B. Reject `biuld`, retain one working invocation without bytes, reject dangling removal, remove both atomically. A and rebound B inherit nothing. | Closed |

## Changed-range analysis

Diff from `2e058498c3f45a05e3985dd6487947f6c35ac84e` introduces three local architectural roots. Configuration owns registration, input epochs retire held keys before focus transfer, and the surface retains pending geometry across controller replacement. Each has a regression trace. No external ownership changes.

## 0. Evidence base

Both HEADs matched before and after. Member clean. Read workspace rules, README cold, design 1–327, requirements, FrontendBoundary, plan, decision, remediation and prior Consistency report. No runtime tests.

## Problem, requirement provenance, and scope

Operator-reported focus leakage and missing selection, mappings, pane actions and scaling justify R1–R5. Member documentation only. Existing adapters and callbacks support localized proposals. GRIP, Gryth, PyRolyze, Ghostty, transports and GWZ remain references. No new prerequisite.

## 2. Invariant analysis

Existing launch choices remain. Right-click focuses B, Shift overrides reporting, Select All preserves Ctrl-A. Font shortcuts and layout menus support independent reset. Close restores standalone routing, detach ends it. Decision clarifications hold at 71–77, 234–240 and 306–308. Phase gates retain toolkit isolation and mapped checks.

## 3. Risks and next action

Native first-click, repeat detection and encoder parity await implementation evidence. Record the combined design decision after independent review.
