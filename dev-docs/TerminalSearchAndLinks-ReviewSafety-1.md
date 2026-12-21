# TerminalSearchAndLinks — SAFETY-AXIS REVIEW

**Review object:** `dev-docs/TerminalSearchAndLinks.md`, review draft, 2026-12-21

**Baseline:** `pyrolyze-tty` at `2abea7e717d18d82c70694137de0f506ef2f7c1d`, parent `50b0375c5e72124f387ef76182ba668fd1e01b5e`

**Date:** 2026-12-21

**Axis:** Safety. Independent, adversarial, read-only replacement review. No reliance on the parallel axis. Filed verbatim by the lane owner.

**Verdict: GO** — One prior P2 closed. No new findings or architectural root causes.

## 0. Evidence base

`git rev-parse HEAD` and `git status --short` confirmed the tuple and three authorized untracked records at both boundaries. Inspected `git diff HEAD^ HEAD`, prior Safety report, merged remediation plan and `git show HEAD:` for design 1–280, requirements 85–219, controller 131–154 and 253–281, input 53–140, viewport 107–146 and Gryth plugin 21–108. Design traces only.

## Problem, requirement provenance, and scope

The user requested a plan for concurrent scrollback searches, GRIP navigation and host-controlled links. R4, R6–8 and Q1–3 govern invalidation, interaction and bounds. Native probes and a local snapshot fallback support TTY-only delivery. Only documents and review records are authorized. Dependencies remain reference-only.

## 1. Prior-finding closure

| ID | Replacement reviewer retrace |
|---|---|
| P2-1 | Closed. Lines 193–203 and 253–258. The 100-lookahead case produces 206,848 offset bytes for 256 hits. Framing stops at 256 KiB before decoding. The first hit’s 6,144,000 capture bytes exceed 64 KiB before allocation. Tests require diagnostics, responsive input and subsequent safe activation. |

## 2. Invariant analysis

Changed lines 104–114 and 240–252 separate deferred choices from synchronous replies. Consumption precedes action. Rebinding, dismissal and replay invalidate choices. Lines 156–163 cover detached writes. Blocked OSC targets suppress guessed URLs. Session identity prevents pane reuse from redirecting results.

## 3. Risks and next action

Accept the design. Runtime latency and recovery remain implementation tests.
