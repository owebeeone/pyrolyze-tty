# Terminal priorities · design decision and review record

Status: **accepted at d69fe66b784af0a3f33ce1c39b6b8393ed692ac1 after
[Consistency](TerminalPriorityDesign-ReviewConsistency-1.md) and
[Safety](TerminalPriorityDesign-ReviewSafety-1.md) reported GO. This
accepts the [design](TerminalPriorityDesign.md) for R1–R5 only.**

## Review history

The [plan](TerminalPriorityPlan.md) passed [both reviews](TerminalPriorityPlan-ReviewDecision.md)
before design started. The review workspace HEAD was
5b4b799a86362f6729281a4a490e63e3d91d2aa1. Only member documents were in
scope. Reports preserve dates supplied by each reviewer. Use revision IDs
and the sequence below for ordering.

| Object | Member revision | Result |
|---|---|---|
| Requirements | a9e76269b97b365443a31da55dc236e409b7abd2 | R1–R5 baseline |
| Plan | fd81eeede656ddd3989a24fd9bd7a7e3667d8fde | Both GO, three P3 test clarifications carried into design |
| First design | 2e058498c3f45a05e3985dd6487947f6c35ac84e | [Consistency](TerminalPriorityDesign-ReviewConsistency.md) and [Safety](TerminalPriorityDesign-ReviewSafety.md) both NO-GO |
| Revised design | d69fe66b784af0a3f33ce1c39b6b8393ed692ac1 | Both GO after [one combined revision](TerminalPriorityDesign-RemPlan-1.md) |

The original design findings were independent. Consistency identified the
missing source of host action IDs. Safety identified a lost key release and
a dropped pending resize. A fresh pair replaced the original reviewers after
the configuration contract changed. Both retraced their inherited examples.
Both confirmed all three plan clarifications. No additional defect emerged
in the changed range, as confirmed in the [clarification](TerminalPriorityDesign-ReviewConsistency-1-Addendum.md).
No open blockers or known escaped defects.

## Limits and handoff

These were documentation reviews. The checks were contract walkthroughs,
revision comparisons, link checks and file verification. No implementation
or desktop behavior was tested at this gate. Native activation, orphaned
key repeats, encoder parity and large selection performance remain empirical
questions. Use the plan's desktop and packaging matrix when implementation
is authorized. Begin with the phase 1 two-window reproduction.
