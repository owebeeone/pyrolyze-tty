# Plan review decision

Status: **accepted at fd81eeede656ddd3989a24fd9bd7a7e3667d8fde after
[Consistency](TerminalPriorityPlan-ReviewConsistency.md) and
[Safety](TerminalPriorityPlan-ReviewSafety.md) reported GO. This accepts
the three-phase plan for design only.**

The unchanged requirements baseline is a9e76269b97b365443a31da55dc236e409b7abd2.
Workspace HEAD for review is 5b4b799a86362f6729281a4a490e63e3d91d2aa1.
The isolated GWZ pin is outside review. One dual round, no remediation.
Both reviewers identified native activation and encoder coverage as empirical
risks. No shared blocker. Three separate P3 coverage clarifications go into
the design acceptance checks without changing the reviewed plan.

| Origin | Required clarification for test authors |
|---|---|
| Consistency P3-1 | Activate B by dragging from another window and verify real input destination and idle cursor changes. |
| Consistency P3-2 | Test the glyph at its newly painted location after scaling. Do not assume a stationary pointer keeps the same character. |
| Safety P3-1 | Capture zero shell bytes on successful local and host-only shortcuts. A remap emits only the intended sequence once. |

No implementation or runtime tests at this gate. No escaped defects known.
The next gate is independent review of the combined design.
