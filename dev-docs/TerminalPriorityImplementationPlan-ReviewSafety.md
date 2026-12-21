# TerminalPriorityImplementationPlan — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/TerminalPriorityImplementationPlan.md`, proposed at `d34e9b4e1218264b767589fcd9a7a09e217a8f2d`
**Baseline:** `pyrolyze-tty` at the review revision, workspace `5b4b799a86362f6729281a4a490e63e3d91d2aa1`. Sources read with `git show`.
**Date:** 2026-12-19
**Axis:** Input ownership, disclosure, lifecycle and recovery. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: GO** — two P3 verification clarifications. No blockers.

---

## 0. Evidence base

Verified both HEADs and clean member status before and after inspection. Read workspace rules, implementation plan lines 1–194, requirements R1–R5, `FrontendBoundary.md` and README at `a9e76269`, delivery plan at `fd81eeed`, design lines 1–327 at `d69fe66b` and decision at `fa435cb4`. No runtime tests.

## Problem, requirement provenance, and scope

The operator reported cross-window key leakage and requested cursor feedback, Select All, pane-specific GRIP actions, mappings, xterm input and independent scales. The plan starts with mapped reproduction and reuses existing selection and transport routes. Encoder probes precede local fallback. No external prerequisite or unauthorized expansion identified. Only member documentation is authorized now. Dependencies and transports remain reference-only. Performance optimization stays deferred pending reproduction.

## 1. Findings

### [P3-1] Pane isolation check can reject correct focus loss

Lines 94–96 expect only B’s state to change. Moving focus from A to B requires A’s controller to publish loss of focus under design lines 134–139. A literal assertion can reward stale focus state. Start with A focused, move to B and require complementary focus facts. Verify only B’s selection, viewport and Copy operations change.

### [P3-2] Resize failure containment lacks an explicit exercise

Lines 156–167 require suspended input after resize failure but exercise successful changes and teardown. A child resize failure after Ghostty reflow could leave typing enabled while all listed geometry traces pass. Exercise a failing resize callback in a member test double. Verify the surface exposes failure, blocks shell-directed input and permits explicit close without replacing the shell, per design lines 302–304.

## 2. Invariant analysis

The incorporated design rejects stale replies and invalid registrations, retires held keys across focus changes, and prevents simultaneous popup and mouse reporting. Synthetic traces and content-free GRIP facts limit disclosure. Tracked endpoints protect reflow. Surface-owned scheduling preserves pending geometry through rebind and cancels it on detach.

## 3. Risks and next action

Native activation, orphan repeats and encoder parity remain empirical gates. Carry both clarifications into the verification checklist before authorized implementation begins with 1A.
