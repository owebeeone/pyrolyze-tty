# TerminalPriorityDesign — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/TerminalPriorityDesign.md`, revised draft at `d69fe66b784af0a3f33ce1c39b6b8393ed692ac1`

**Baseline:** Workspace `5b4b799a86362f6729281a4a490e63e3d91d2aa1`, member as above. Read with `git show`.

**Date:** 2026-12-21

**Axis:** Input ownership, lifecycle, failure recovery, disclosure and reflow. Fresh replacement reviewer. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: GO** — both prior blockers closed. No new findings.

## Prior-finding closure

| Finding | Independent retrace |
|---|---|
| P2-1 closed | B’s shortcut transfers focus. Epoch retirement consumes orphan repeats and release in A. Returning to B starts a fresh invocation. Lines 197–213, 247–251 require zero leakage. |
| P2-2 closed | Close before pause expiry leaves dirty bounds with the surface. Immediate rebind supersedes the timer and reconciles once without further window events. Detach cancels. Lines 285–304, 313–318. |

## Changed-range analysis

Diff from `2e058498c3f45a05e3985dd6487947f6c35ac84e` adds one architectural root, binding-scoped host registration. Atomic replacement and revision checks reject misspellings and stale delivery (112–124, 242–245). Epoch retirement and surface scheduling repair existing ownership boundaries.

## 0. Evidence base

Both HEADs matched before and after. Member status clean. Read workspace rules, design 1–327, prior Safety report, remediation plan, plan decision, plan at `fd81eeede656ddd3989a24fd9bd7a7e3667d8fde`, R1–R5, frontend boundary and README at `a9e76269b97b365443a31da55dc236e409b7abd2`. No runtime tests.

## Problem, requirement provenance, and scope

The operator reported cross-window leakage and requested cursor feedback, full selection, pane actions, mappings and independent scales. Existing adapters and shared viewport support local remedies. Only member documentation is authorized. Dependencies and GWZ remain reference-only. No unsupported prerequisites.

## 2. Invariant analysis

All plan clarifications appear at 71–77, 234–240 and 306–311. Interaction checks prevent stale paste. Copy requires explicit action. Failed child resize suspends input. Synthetic traces limit disclosure.

## 3. Risks and next action

Record design approval. Native activation, repeat discrimination, encoder behavior and selection costs remain implementation checks pending separate authorization.
