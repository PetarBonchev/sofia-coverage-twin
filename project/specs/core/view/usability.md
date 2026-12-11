# core/view/usability — States, formats and interaction

## Dependencies
- core/view/style
- core/view/layout

## Input
- None. These rules hold on every screen.

## Output
- How every screen behaves while loading, empty, failed or out of date; how numbers and dates look; how controls answer.

## Rules
1. **No help text on the page**: no onboarding, no captions, no explaining sentences in empty states. Anything not obvious sits behind an `i` that opens a short explanation.
2. **Computing**: the old result stays on the map, faded to grey; a thin line grows along the bottom edge of the top strip; KPI numbers stay muted until the new ones arrive.
3. **Empty**: the ring motif and the one action that fills the screen.
4. **Error**: one sentence where it happened, saying what went wrong and what to do, in the error colour. No pop-up windows.
5. **Out-of-date data**: shown as text in the Data section of the left panel (core/view/layout). No badges.
6. **Status** is said in words, with a glyph only when needed (✓ !), never a coloured shape.
7. **Not ready**: a control that cannot be used yet is shown greyed and takes no click, never hidden.
8. **A click answers at once**: a toggle or choice shows its new state immediately; if saving it fails, it goes back and an error sentence says what did not stick. Long work shows as queued at once, with its progress where it runs.
9. **Typed text is kept** when the user leaves a screen or closes a panel, until it is saved or the app is closed.
10. **Undo and redo** for every scenario edit.
11. **Confirmation** only for deleting, and it names exactly what is deleted.
12. **Keys**: `F` full-screen map, `Esc` cancels placing, `Ctrl+Z` undo, `Ctrl+Y` redo.
13. **Focus**: a visible outline in the accent colour on the focused control.
14. **Every colour on the map has a legend with numbers.**
15. **Formats**

    | | English | Bulgarian |
    |---|---|---|
    | Percent | `71.4%` | `71,4 %` |
    | Large number | `12,500` | `12 500` |
    | Difference in percent | `+2.1 pp` | `+2,1 п.п.` |
    | Time in tables | `7:40 min` | `7:40 мин` |
    | Time on the map | `7 min` | `7 мин` |
    | Date | `Tue 15 Dec 2026` | `вт, 15.12.2026` |

    - 24-hour clock in both languages. Metric units only.

## Examples
- No saved scenarios: the Scenarios screen shows the ring motif and a "New scenario" button.
- Delete: "Delete scenario 'Morning, snow' and its 6 changes?"
- Switching the service while the server is slow: the dropdown shows "Fire" at once; if the switch fails, it goes back to "Ambulance" and a sentence says why.

## Out of scope
- Bulgarian wording of the texts (the translation pass).

## Open questions
- 
