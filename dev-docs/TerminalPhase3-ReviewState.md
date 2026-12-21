# TerminalPhase3 — STATE-AXIS REVIEW

**Review object:** `pyrolyze-tty` phase 3, `342ec5a5fc8634801086e6a1253e7fd6cc66b000`, committed changes  
**Baseline:** `8fdd6ecc00980de00825973c83ab4e68c1054278`, workspace `ba9f8e22632b3904abf0a35823b56823b7953430`  
**Date:** 2026-12-19  
**Axis:** State transitions and recovery. Independent, adversarial, read-only. The parallel review contributed no evidence. Filed verbatim by the lane owner.

**Verdict: NO-GO** — One P2 blocks. I pre-commit to GO on a revision that resolves P2-1 as specified.

---

## 0. Evidence base

Both HEADs matched before and after inspection. Read `git diff`, requirements R1–R5 and frontend guidance at `a9e7626`, design §3, plan 3A–3C and decision at `ddcff75`, `controller.py` 218–425, `geometry.py` 1–150, both adapters and failure tests. No tests run.

## Problem, requirement provenance, and scope

The operator authorized independent Gryth-compatible scaling within this member. R5 requires matching child and Ghostty geometry. Existing synchronous callbacks suffice. Dependencies and helper protocols remain reference-only.

## 1. Findings

### [P2-1] Reentrant child writes can finish in reverse order

**Architectural root** — `pyrolyze_tty/viewport.py` 160–181 orders bookkeeping by invocation while permitting nested transport writes. Adapt `test_shell.py` 36–65 so the first callback restores the original scale, then writes its own requested size to a simulated child and succeeds. The nested callback first writes the original grid. The outer callback then overwrites it with the enlarged-font grid. The serial check discards the outer result, leaving `_child_size` equal to Ghostty, `resize_error` clear and input enabled. Even `apply_size()` skips repair. This violates R5. Serialize child callbacks and reconcile the newest target after the active callback returns. Retain obsolete-failure coverage and assert actual simulated child dimensions after both write orders.

## 2. Invariant analysis

Stale timer revisions and detach guards reject delayed work. Both adapters suppress output during recorded resize failures. Selection tracking frees native references in `finally`.

## 3. Risks and next action

ConPTY’s documented asynchronous acknowledgement limitation remains separate. Correct the shared notification ordering and rerun the reentrant tests.
