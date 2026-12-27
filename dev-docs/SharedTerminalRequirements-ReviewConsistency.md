# SharedTerminalRequirements — CONSISTENCY-AXIS REVIEW

**Review object:** `dev-docs/SharedTerminalRequirements.md`, requirements draft dated 2026-12-21  
**Baseline:** `pyrolyze-tty` at `9451eb442318831069b73fc3170f82b9a26de25c`, read via `git show HEAD:`  
**Date:** 2026-12-21  
**Axis:** Consistency and Surface. Independent, adversarial, read-only. The other axis runs in parallel. Nothing here relies on it. Filed verbatim by the lane owner.

**Verdict: NO-GO** — one P2 blocks. Two P3 findings concern acceptance coverage. I pre-commit to GO on a revision resolving P2-1 as specified.

---

## 0. Evidence base

Read the requirements cold, lines 1–107, then `dev-docs/SharedTerminalRequirements-Draft.md`, lines 1–19. `git rev-parse HEAD` matched the baseline and `git status --short` was empty at both boundaries. Inspected the pinned upstream sources cited in §7.

## Problem, requirement provenance, and scope

The operator requires quick switching among persistent remote shells, simultaneous human and agent input, and honest attribution (brief lines 9–13). Switching can redirect pending input even when the host follows D8. A localized requirement suffices. Only development documents are authorized. Glade, Gryth, Ghostty, Chiso, tmux and MCP adapters remain reference-only. No infrastructure prerequisite or implementation change is warranted.

## 1. Findings

### [P2-1] Switching leaves pending input untargeted

R2, D2 and D8 (25–29, 55–57) protect interrupted writes and stale attachments but leave the client’s initial target selection unspecified. Start a delayed paste in shell A, switch the pane to B, then let the clipboard callback submit against the current attachment. The proxy can correctly serialize the entire paste in B. The user’s selected shell never receives it. Require the initiating client to bind pending input to the original session and attachment, or visibly cancel it when switching invalidates the action. Repeat with same-named shells on different hosts and verify B receives nothing.

### [P3-1] A3 conflates two snapshot boundaries

Line 91 asks for one boundary inside both an escape sequence and a Unicode character. Ordinary CSI and UTF-8 text occupy disjoint byte ranges. Split A3 into two runs, cutting inside CSI parameters and inside a multibyte character respectively. Compare each restoration with uninterrupted execution.

### [P3-2] MCP stream behavior escapes acceptance

D3 (35) requires stream access. A7 and A9 (95–97) can pass with direct agents alone. An MCP adapter limited to screen capture could escape detection. Exercise MCP explicitly with output overwritten before polling, then resume within retention. Require ordered recovery of both versions.

## 2. Invariant analysis

### Surface

Discovery, creation, duplicate viewing, detachment, reattachment and deliberate termination form a coherent first-day journey apart from P2-1. No CLI is frozen. D11 covers competing claims, release and disconnect. [Chiso](https://github.com/kenotron-ms/chiso/blob/115ce52139f255c152c9527abddee66c37d76f9a/internal/sessiond/server.go#L734-L760) excludes agent resizing as stated. [tmux control output](https://github.com/tmux/tmux/blob/edb37ccecb3bac00184030dbe1592f3360cbd35b/tmux.1#L9548) and [MCP capture and tracked commands](https://github.com/bnomei/tmux-mcp/tree/c4762ea36b1a288a95ba5cc125154fae65a60ad5) support the distinction in §7.

## 3. Risks and next action

Exit-history duration remains open under Q1. Revise the switching guarantee and acceptance scenarios together, then recheck the delayed paste.
