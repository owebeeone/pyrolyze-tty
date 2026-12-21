# Phase 3 correction plan

Accept the findings from [Code](TerminalPhase3-ReviewCode.md) and
[State](TerminalPhase3-ReviewState.md) at 342ec5a. R5 work remains in the
member. Keep the host API and existing PTY protocols.

- Code P2-1. Check ownership and failure after applying theme, family and
  scale. Exercise combined updates, retries, input suspension and recovery
  in both native adapters.
- State P2-1. Serialize host resize calls. Recheck the terminal grid after
  a callback returns. Report failure if repeated feedback prevents settling.
  Simulate both write orders and a late obsolete error. Verify actual child
  size and final Qt notification.
- Code P3-1. Show explicit bindings before defaults. Test the documented
  Ctrl+Shift+F8 reset and restoration after removing that mapping.

Repeat the matrix and request fresh independent reviews of the changed
callback ordering.
