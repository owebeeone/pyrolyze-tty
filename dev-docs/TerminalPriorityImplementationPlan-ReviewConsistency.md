# TerminalPriorityImplementationPlan — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/TerminalPriorityImplementationPlan.md` at `d34e9b4e1218264b767589fcd9a7a09e217a8f2d`, proposed, documentation only.
**Baseline:** `pyrolyze-tty` at the review revision, workspace `5b4b799a86362f6729281a4a490e63e3d91d2aa1`. Read committed files with `git show`.
**Date:** 2026-12-19
**Axis:** Consistency with requirements, approved design, delivery gates and existing frontend contracts. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: GO** — one P3 documentation finding. No blockers.

---

## 0. Evidence base

Verified both HEADs at start and finish. Member status was clean both times. Read workspace instructions, then `README.md` cold (1–194), `FrontendBoundary.md` (1–82) and `TerminalFollowUpRequirements.md` (1–137, 215–219) at `a9e76269`. Compared implementation plan 1–194 against delivery plan `fd81eeed` 1–129, design `d69fe66b` 1–327 and decision `fa435cb4` 1–38. No builds or runtime tests.

## Problem, requirement provenance, and scope

The operator reported cross-window keyboard leakage and requested focus indication, full-history selection, pane-specific host control and input, and independent Gryth-compatible scales. The plan starts with mapped reproduction, probes installed encoders before local fallbacks and defers optimization pending observed lag. It introduces no unsupported dependency prerequisite. Only member documentation is authorized now. Future adapter, controller and geometry work stays inside the member. External packages, transports and GWZ remain references.

## 1. Findings

### [P3-1] Automated test recipe omits the native Windows Qt exception

Implementation plan 171–184 gives an unconditional POSIX offscreen Qt command. `README.md` 163–166 requires the native Windows plugin because offscreen fonts may be unusable. Following the recipe in PowerShell fails at environment assignment. Translating the assignment literally can still invalidate painting checks. The handoff instructions own this distinction. Label the command POSIX and specify the same Qt modules under native Windows Python without the offscreen override. Verify the documented Windows invocation starts the native suite and exercises painted Vim rows.

## 2. Invariant analysis

**Surface walkthrough.** Existing extras and launch choices remain. Right-click activates B and preserves selection. Escape restores eligible focus. Select All uses Command-A or Ctrl-Shift-A while preserving Ctrl-A. Shift overrides mouse reporting. Font controls use Command or Ctrl-Shift with equals, minus and zero. Layout uses menus or custom bindings. Defaults are 1.00 and 10. Reset clears one override. Close restores local routing, rebind renews identity and detach cancels pending work. No new CLI.

**Sequencing.** Phase 1 requires actual delivery and cursor pixels. Phase 2 reruns hosted isolation after key and mouse integration, including atomic registration and lost-release traces. Phase 3 preserves surface-owned scheduling across binding changes and checks fresh glyph centers, unchanged grids and stale timers. The design gates incorporated by reference preserve all three prior fixes.

## 3. Risks and next action

Native activation, repeat metadata and encoder parity remain empirical. Clarify the Windows recipe before using this checklist for authorized implementation.
