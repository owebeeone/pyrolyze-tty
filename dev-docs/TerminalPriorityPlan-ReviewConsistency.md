# TerminalPriorityPlan — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/TerminalPriorityPlan.md`, draft at `fd81eeede656ddd3989a24fd9bd7a7e3667d8fde`  
**Baseline:** Member references at `a9e76269b97b365443a31da55dc236e409b7abd2`, workspace `5b4b799a86362f6729281a4a490e63e3d91d2aa1`  
**Date:** 2026-12-19  
**Axis:** Consistency with controlling requirements, frontend contracts and verification. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: GO** — Two P3 coverage findings. No blockers.

---

## 0. Evidence base

Verified both HEADs before and after inspection. Read workspace instructions, then `README.md` lines 1–194 cold, plan lines 1–129, `TerminalFollowUpRequirements.md` lines 1–226 and `FrontendBoundary.md` lines 1–82 via `git show` with numbered lines. No tests or mutations.

## Problem, requirement provenance, and scope

The operator reported cross-window input leakage and requested focus indication, Select All, pane-specific actions and input mappings, and independent scales. R1–R5 record these outcomes. Local adapter fixes, shared selection, a pane dispatcher and encoder feasibility probes fit the member boundary. No dependency change or additional infrastructure prerequisite is demonstrated or necessary for planning. GRIP, Gryth, PyRolyze, Ghostty, transports and GWZ remain references. Only member documentation is authorized now. Shortcuts and reset policies remain proposals.

## 1. Findings

### [P3-1] Selection-start activation lacks a cross-window exit check

Plan lines 39–58 cover popup activation. R1 lines 41–42 also require the surface to activate when selection starts. A popup-only fix could pass while dragging in inactive B leaves typing in A. Add a mapped two-window drag in each frontend, then type without another click and verify B alone receives input and the cursors repaint.

### [P3-2] Scale hit-test wording can require impossible pointer stability

Plan lines 106–109 ask for “the same character under the pointer.” R5 lines 134–137 require accurate hits. Increasing font size or padding can legitimately move a character away from stationary coordinates. Specify that each frontend must hit the character painted at the tested point after layout. Verify with distinct adjacent glyphs at fractional scales, recomputing the target cell’s center after each change and checking inset boundaries.

## 2. Invariant analysis

The existing launchers and extras remain intact. Right-click, Escape and Paste precede the shared dispatcher. Select All proposes Command-A or Ctrl-Shift-A while preserving Ctrl-A. Pane facts, requests and commands have separate roles, repeated Copy survives deduplication, and unmount and stale delivery receive checks. The design should retain R4’s typed origin through focus changes. Scale defaults and steps reference the inventory. Existing detach ownership, resize choices and mapped-desktop evidence remain compatible. No new CLI or superseded contract is claimed.

## 3. Risks and next action

Encoder mode coverage and native activation remain empirical questions. Proceed to combined design after both plan approvals, carrying the two test clarifications forward.
