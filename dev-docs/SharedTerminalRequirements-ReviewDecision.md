# Shared terminals review decision

Status: **accepted at pyrolyze-tty `5e700e8f54d5733b3f0bd56af395b855ff733aa0` after [Consistency 1](SharedTerminalRequirements-ReviewConsistency-1.md) and [Safety 1](SharedTerminalRequirements-ReviewSafety-1.md) reported GO. This accepts the [requirements discussion draft](SharedTerminalRequirements.md) only**.

The [brief](SharedTerminalRequirements-Draft.md) limits the work to requirements. The reviewers independently evaluated the same revisions in an isolated local clone based on `f3270b6459c96a41a62db2cf87e9bc9ca2e2de41`. Revision IDs below belong to that clone. SHA-256 values identify the documents independently of Git history.

| Stage | Evidence | Result |
|---|---|---|
| Initial review at `9451eb442318831069b73fc3170f82b9a26de25c` | [Consistency](SharedTerminalRequirements-ReviewConsistency.md) and [Safety](SharedTerminalRequirements-ReviewSafety.md) | Both NO-GO. Three P2 defects and two P3 coverage gaps. No P0 or P1. |
| One [combined revision](SharedTerminalRequirements-RemPlan-1.md) and independent recheck | Both original reviewers verified closure at the accepted revision | Five closed. Zero new findings. No known escapes at handoff. |

Both reviewers found that a valid action could reach an unintended target or run after permissions changed. The revised draft binds pending input to the original attachment, reconciles uncertain shell creation and rejects delayed actions under withdrawn grants. Separate parser tests and an MCP stream recovery scenario close the coverage gaps.

| Document | SHA-256 |
|---|---|
| Initial requirements | `a87ae0ab782e049dc4beb185e916717fedb651669fe6e317880fa3a91abc1799` |
| Accepted requirements | `6ab6a1111d9e7a6521fec4fb6a7695727dd2c591e22817879498be9411c4d047` |
| Controlling brief | `2b0adc4652acff91e7e266678e709d75c4f09b449fd001faaf0166f03944e5e0` |

The review used source comparisons and scenario walkthroughs. No live proxy was tested. Section 9 retains five product decisions. Before selecting a design, verify independent delivery through Glade and accurate terminal restoration across a snapshot boundary. Neither is a confirmed dependency defect or a blocker to this document.
