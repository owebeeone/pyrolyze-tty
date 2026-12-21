# Implementation plan review decision

Status: **accepted at d34e9b4e1218264b767589fcd9a7a09e217a8f2d after
[Consistency](TerminalPriorityImplementationPlan-ReviewConsistency.md) and
[Safety](TerminalPriorityImplementationPlan-ReviewSafety.md) reported GO.
This accepts the [implementation plan](TerminalPriorityImplementationPlan.md)
only.**

One independent dual review round against [the design](TerminalPriorityDesign.md)
at d69fe66b784af0a3f33ce1c39b6b8393ed692ac1 in review workspace
5b4b799a86362f6729281a4a490e63e3d91d2aa1. Both reviewers found the staged
work consistent with R1–R5. Both identified native activation, repeat
detection and encoder parity as matters for runtime verification. No
overlapping defect, no P0–P2 findings, no remediation round and no known
escaped defects. All three P3 findings concern test instructions. Apply
the clarifications below alongside the unchanged reviewed revision.

## Verification checklist for implementers

- **2B · Safety P3-1.** Start with A focused. On moving to B, expect A to
  report focus loss and B to report focus gain. Only B's selection, Copy
  availability, viewport and Copy operations should respond to actions in B.
  Check both models so stale focus in A fails the test.
- **3C · Safety P3-2.** In a member test double, fail the child resize after
  Ghostty reflow. Confirm visible failure, zero shell-directed input while
  unsynchronized, and safe explicit close without automatic shell replacement.
  Keep the real transport unchanged.
- **Every exit · Consistency P3-1.** The plan's offscreen Qt invocation is
  for POSIX shells. On Windows use the native Qt platform plugin, an
  activated Windows virtual environment and native Windows Vim ahead of
  MSYS Vim. Run these commands separately on the mapped desktop, with
  no offscreen override, as specified in the [README](../README.md).

```powershell
python -m unittest -v test_tk
python -m unittest -v test_probe test_shell test_viewport
```

Confirm that the Vim redraw check executes and checks painted rows.
Record any skips separately. No runtime checks were run for this document
review. The next implementation step, when authorized, is 1A. Performance
work remains deferred until an actual workflow demonstrates a problem.
