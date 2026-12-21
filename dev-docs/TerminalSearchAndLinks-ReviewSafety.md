# TerminalSearchAndLinks — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/TerminalSearchAndLinks.md`, review draft, 2026-12-21<br>
**Baseline:** `pyrolyze-tty` at `50b0375c5e72124f387ef76182ba668fd1e01b5e`, read via `git show HEAD:`<br>
**Date:** 2026-12-21<br>
**Axis:** Safety. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — One P2 blocks. I pre-commit to GO on a revision that resolves P2-1 as specified.

---

## 0. Evidence base

HEAD matched and `git status --short` was empty before and after. Read design 1–243, `TerminalFollowUpRequirements.md` 85–118 and 139–219, `controller.py` 131–154 and 253–281, `input.py` 53–140, `viewport.py` 107–146 and `gryth_plugin.py` 21–108. No runtime tests.

## Problem, requirement provenance, and scope

The user requested a design and implementation plan for concurrent terminal searches, GRIP navigation and host-controlled links. R6–R8 and Q3 require responsive search and bounded regex work. The native probe and local fallback support keeping changes within TTY. Only documents and review records are authorized now. Dependencies remain reference-only.

## 1. Findings

### [P2-1] Regex limits omit capture expansion

Lines 173–184 and 102. The TTY worker must bound results delivered to the UI. A host pattern containing 100 repeated `(?=(.*))` groups followed by `.` fits 4 KiB. On a 60 KiB ASCII line, 256 hits can materialize roughly 1.46 GiB of captured text. Worker timeout cannot bound subsequent UI deserialization. Return bounded capture offsets against one immutable snapshot, materialize only the activated hit under a byte budget, and diagnose overflow before transport. Test that pattern and assert bounded message size, responsive input and recoverable rejection.

## 2. Invariant analysis

Explicit OSC precedence prevents guessed-link fallback on blocked targets. Revalidation and single consumption prevent stale menu replay. Session identity and nonrecycled revisions prevent pane-label reuse from redirecting hits.

## 3. Risks and next action

Detached writes bypass the grid in `Shell.poll`. Exercise session invalidation during detach in implementation. Revise capture bounds before approval.
