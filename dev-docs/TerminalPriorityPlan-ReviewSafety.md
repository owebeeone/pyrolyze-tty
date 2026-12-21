# TerminalPriorityPlan — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/TerminalPriorityPlan.md` at `fd81eeede656ddd3989a24fd9bd7a7e3667d8fde`, draft, 2026-12-19  
**Baseline:** Workspace `5b4b799a86362f6729281a4a490e63e3d91d2aa1`, member as above, controlling documents at `a9e76269b97b365443a31da55dc236e409b7abd2`, read using `git show`.  
**Date:** 2026-12-19  
**Axis:** Input safety, lifecycle, recovery, disclosure and scope. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: GO** — One P3 coverage finding. No blockers to design.

---

## 0. Evidence base

Read workspace `AGENTS.md` and `AGENTS_GWZ.md`, plan lines 1–129, `TerminalFollowUpRequirements.md` lines 1–226, `FrontendBoundary.md` lines 1–82 and `README.md` lines 1–194. Both `git rev-parse HEAD` checks and their workspace equivalents matched at start and end. Member `git status --short` was empty. No runtime tests.

## Problem, requirement provenance, and scope

The operator requested planning for cross-window input leakage, focus indication, Select All, pane-level GRIP integration, mappings, terminal input and independent scaling. R1–R5 describe the outcomes. The plan distinguishes proposed defaults from requirements and limits current work to member documentation and gated review. Existing host adapters, viewport tracking and transport callbacks offer localized routes. Lines 75–78 require a behavioral encoder probe and member-local fallback before concluding a mode is unsupported. No external changes or unsupported prerequisites identified. The documented WSLg instability limits desktop evidence and warrants separate investigation if reproduced.

## 1. Findings

### [P3-1] Successful shortcut dispatch lacks an explicit zero-byte exit check

Plan lines 83–88 test failed and stale actions for leakage, but count only executions for successful Copy. R3 lines 75–78 and R4 lines 115–118 require the dispatcher to consume local shortcuts exclusively. A successful shortcut can invoke Copy once and still fall through to the native key encoder. The two requested copies and zero rerender executions would pass while the foreground program receives unintended input. Add an explicit zero-byte assertion to the existing two-pane foreground capture for successful local and host-only shortcuts. Confirm a shell remap emits exactly its intended sequence once.

## 2. Invariant analysis

The two-window test checks actual recipients, dismissal, Paste multiplicity and switching away. Unmount and stale requests are explicit exit cases. Synthetic traces and the ban on real clipboard and shell logging constrain disclosure. Reflow, eviction, pending resize, per-pane scale isolation and child geometry are covered. Standalone extras remain independently testable. Reversal is confined to member changes and existing sessions are protected.

## 3. Risks and next action

Native activation and encoder mode coverage remain empirical questions. Carry P3-1 into the combined design after both plan reviews approve this revision.
