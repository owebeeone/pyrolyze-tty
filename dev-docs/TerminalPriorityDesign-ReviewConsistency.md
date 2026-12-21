# TerminalPriorityDesign — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/TerminalPriorityDesign.md`, draft at `2e058498c3f45a05e3985dd6487947f6c35ac84e`  
**Baseline:** Workspace `5b4b799a86362f6729281a4a490e63e3d91d2aa1`, requirements `a9e76269b97b365443a31da55dc236e409b7abd2`, plan `fd81eeede656ddd3989a24fd9bd7a7e3667d8fde`, read with `git show`.  
**Date:** 2026-12-19  
**Axis:** Consistency with controlling documents, lifecycle and acceptance checks. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — One P2 blocks. I pre-commit to GO on a revision that resolves P2-1 as specified.

---

## 0. Evidence base

Verified both HEADs before and after inspection. Member status was clean. Read workspace rules, README 1–194 cold, design walkthrough 11–31 then complete design 1–271, requirements 1–137 and 202–219, FrontendBoundary 1–82, plan 1–129 and plan decision 1–22. No runtime tests.

## Problem, requirement provenance, and scope

The operator requested reliable cross-window input, per-pane control and terminal mappings, and independent scaling. Plan 35–37, 62–64 and 92–94 identify existing gaps. Only member design documentation is authorized. GRIP, Gryth, PyRolyze, Ghostty, transports and GWZ remain references. The existing callback and immutable configuration route can address the finding locally. No external prerequisite is established.

## 1. Findings

### [P2-1] Host action validation has no source of registered IDs

Design 109–128 and 172–179 require the pane controller to reject unknown actions and permit registered host IDs. Neither the binding contract nor the enumerated configuration fields provide the controller with the host’s valid IDs. R3 lines 75–78 requires host-action mappings.

Bind B with a callback handling `build` and configure a shortcut targeting `build`. Compare with the same callback and a typo `biuld`. The validator cannot distinguish these cases from the specified inputs. Rejecting both loses the requested feature. Accepting both loses atomic rejection and can replace a working map.

Define how the host supplies valid IDs, their default, scope and lifetime. An immutable set in the same configuration snapshot would suffice. Test initial registration, a typo retaining the previous mapping, atomic removal with its binding, isolation from A, and successful dispatch once with no shell bytes.

## 2. Invariant analysis

The walkthrough preserves existing launch choices and Ctrl-A. Menu and shortcut Select All share active-screen history semantics. Shift restores local mouse interaction. Font shortcuts and menu-only layout defaults are distinguishable. Reset tracks current base values. Close restores standalone routing, while detach disables routing. The plan decision’s three clarifications appear at design 71–77, 257–259 and 206–209. The phase gates preserve mapped desktop checks and separate toolkit verification.

## 3. Risks and next action

Native first-click delivery and encoder behavior remain empirical implementation risks. Revise the host action contract and its dispatch gate before accepting the design.
