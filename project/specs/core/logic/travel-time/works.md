# core/logic/travel-time/works — Street works

## Dependencies
- none

## Input
- Works state of a segment: `none`, `partial`, `full`.

## Output
- `works` factor between 0 and 1.0, or "closed".

## Rules
1. `none` → 1.0.
2. `partial` → `partial_works_factor` (parameter, default 0.6; project/research/parameters.md (§5), starting points for calibration (validation/logic).)
3. `full` → "closed": the segment cannot be used.
4. Works apply to both directions of the street unless the user picks one direction.

## Examples
- `full` → closed.

## Out of scope
- How the user marks works (works feature).

## Open questions
- 
