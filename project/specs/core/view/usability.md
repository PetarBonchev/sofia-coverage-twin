# core/view/usability — States, formats and interaction

## Dependencies
- core/view/style
- core/view/layout

## Input
- None. These rules hold on every screen.

## Output
- How every screen behaves while loading, empty, failed or out of date; how numbers and dates look; how controls answer.

## Rules
1. **First use**. Give each task a one-line next step. Label actions with verbs or familiar tool names. Map symbols have hover hints and accessible labels.
2. **Computing**. Immediately show the queued state, then the active step and progress in the loading notes at the top left of the map (once, not again in Results). Every server job shows there with its step and progress; any other request (opening or saving a scenario, stations, layouts, a street, the district room check) and the map's own tile loading show there by name once they take longer than a moment (starting value 300 ms, 400 ms for tiles), so short ones do not flicker. Mute old KPIs and fade previous street colours. Clear a superseded area grid and ignore late replies. Results belong to their scenario: New, opening a saved scenario or a link clears the previous street colours, KPIs and recommendation at once. A new scenario then starts like the app, on Run or the first edit; an opened one computes right away. A new district shows a small spinner at its centre until its geometry arrives.
3. **Empty**. Show one useful next step. In Results explain how to choose a task or run the current scenario.
4. **Error**: one sentence where it happened, saying what went wrong and what to do, in the error colour. No pop-up windows.
5. **Out-of-date data**: shown as text in the Data section of the left panel (core/view/layout). No badges.
6. **Status** is said in words, with a glyph only when needed (✓ !), never a coloured shape.
7. **Availability**. Hide tools outside the active task. Disable a visible control until its prerequisites are met.
8. **Response time**. Every action must produce visible feedback within 100 ms. Update the selection, symbol or placement immediately. Acknowledge edits in the map and panel before waiting for a network reply. Show the pending step and progress for work that continues. If saving fails, restore the previous value and explain the failure.
9. **Typed text is kept** when the user leaves a screen or closes a panel, until it is saved or the app is closed.
10. **Undo and redo** for every scenario edit.
11. **Confirmation** only for deleting, and it names exactly what is deleted.
12. **Keys**: `F` full-screen map, `Esc` or a right click on the map puts the tool down (core/view/layout), `Ctrl+Z` undo, `Ctrl+Y` redo.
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
