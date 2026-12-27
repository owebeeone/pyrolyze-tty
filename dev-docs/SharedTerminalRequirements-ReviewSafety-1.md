# SharedTerminalRequirements — SAFETY-AXIS REVIEW 1

**Review object:** `dev-docs/SharedTerminalRequirements.md`, discussion draft dated 2026-12-21  
**Baseline:** `pyrolyze-tty` at `5e700e8f54d5733b3f0bd56af395b855ff733aa0`  
**Date:** 2026-12-21  
**Axis:** Independent, adversarial, read-only safety re-review.

**Verdict: GO** — Both prior blockers closed. No new findings.

| ID | Claimed disposition | Verified on corrected tree | Status |
|---|---|---|---|
| P2-1 | Reconcile uncertain creation | D1/A11 require matching original results or explicit uncertainty despite reordered replies and identical labels. No duplicate shell. | Closed |
| P2-2 | Reject withdrawn authority | D4/A12 reject delayed first delivery after regrant while allowing fresh input and continued viewing. | Closed |

## 0. Evidence base

Verified unchanged clean HEAD before and after inspection. Read the requirements diff from `9451eb442318831069b73fc3170f82b9a26de25c`, corrected requirements lines 1–115, controlling Draft and RemPlan-1. Replayed both counterexamples against the text.

## Problem, requirement provenance, and scope

Reliable session recovery and authorized concurrent writing require these corrections. Both stay within the operator’s documentation scope. Dependencies remain reference-only. No infrastructure prerequisite was added.

## 1. Findings

None.

## 2. Invariant analysis

D2/A10 prevent focus changes redirecting delayed paste. A3 independently exercises parser boundaries. A13 preserves authorized overwritten output within retention. No changed scenario weakens revocation or privacy.

## 3. Risks and next action

Transport and snapshot feasibility remain unverified. Accept the discussion draft from the safety axis only.
