# TerminalPhase3 — CODE-AXIS REVIEW

**Review object:** Phase 3 implementation at `342ec5a5fc8634801086e6a1253e7fd6cc66b000`, under review.
**Baseline:** Member `8fdd6ecc00980de00825973c83ab4e68c1054278`, workspace `ba9f8e22632b3904abf0a35823b56823b7953430`. Both HEADs verified unchanged.
**Date:** 2026-12-19
**Axis:** Architecture, interfaces and compatibility. Independent, adversarial, read-only. The other axis runs in parallel. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 and one P3. I pre-commit to GO on a revision resolving P2-1 as specified.

---

## 0. Evidence base

Inspected `git diff`, README lines 134–173, controller lines 218–421, geometry, viewport, Qt/Tk adapters and failure tests. Read R1–R5 at `a9e76269`, design §3, implementation plan 3A–3C and review decision at `ddcff75a`. No tests run.

## Problem, requirement provenance, and scope

The operator authorized independent Gryth-compatible scale controls. R5 requires synchronized geometry and a surviving shell. Both findings admit member-local fixes. External transports and infrastructure remain reference-only. No broader prerequisites.

## 1. Findings

### [P2-1] Controller masks failed geometry when applying a theme

Architectural root in `pyrolyze_tty/controller.py:245–247,300–309`. Set `on_resize` to raise, then configure a hosted pane with `Config(font_scale=15, theme="light")` at default geometry. Ghostty changes dimensions, the child fails and input stops. The successful theme command returns `APPLIED` before the geometry failure check. A family command causing remeasurement likewise reports success. The host receives contradictory completion status for an unsynchronized pane. Preserve stale and theme errors, then return `UNAVAILABLE` for failed geometry in both paths. Extend existing failure tests to assert both results, visible suspension and successful recovery.

### [P3-1] Default accelerator hides configured Windows workaround

`controller.py:238,353–361` searches defaults first. README’s F8 reset mapping therefore still displays the undelivered Ctrl+Shift+0 in both menus. Prefer explicit active mappings or show both. Test the documented example and restoration after removing F8.

## 2. Invariant analysis

Independent tick overrides, stale timer rejection and same-count pixel updates survived inspection.

## 3. Risks and next action

Correct controller completion reporting and rerun both toolkit failure traces.
