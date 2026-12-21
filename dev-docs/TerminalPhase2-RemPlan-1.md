# Phase 2 correction plan

Scope stays within R3 and R4 of this member. [Code](TerminalPhase2-ReviewCode.md)
and [State](TerminalPhase2-ReviewState.md) reviewed f521306. Accept all seven
findings, with one overlap. Recheck both toolkits before starting Phase 3.

| Finding | Correction and test |
| --- | --- |
| Code P2-1 | Stop retirement if its epoch or encoders change. Detach from the first protocol release and reject use of closed encoders. |
| Code P2-2 and State P2-2 | Finish selection mutation before publication or check ownership before continuing. Detach and dispose while typing and overwriting selected text. |
| Code P2-3 | Normalize shifted punctuation. Exercise mapped and unmapped exclamation and question marks through both adapters. |
| State P2-1 | Capture the Paste origin, revalidate after host and clipboard calls and test focus changes before the reply and during retrieval. |
| State P2-3 | Latch the physical button. Release a different button or scroll while dragging and verify the SGR stream. |
| State P2-4 | Read native repeat metadata on the focused Windows window. Collapse X11 pairs by timestamp. Transfer a held mapping between processes and verify that only fresh presses act. Include Num Lock in Windows testing after the focus probe showed Tk treating it as Alt. |

No change to dependencies, transports or external applications. Request fresh
reviews because the fixes affect callback lifetime and native input ownership.
