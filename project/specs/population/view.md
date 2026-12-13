# population/view — Population on the map

## Dependencies
- core/data/population
- core/view/style

## Input
- People present at each population point for the selected month and hour.

## Output
- A map view of where people are.

## Rules
1. The view shows people present for the scenario time.
2. The user can switch between people present and residents.
3. It is a separate map view, chosen in the view switcher (core/view/layout).
4. Drawn as a heat map: a smooth surface made from the population points, cut into 10 bands.
5. Band edges are quantiles: each band covers about the same share of the area that has people. Areas with no people are not coloured.
   - The edges are fixed for each mode (people present, residents), computed once from all hours of the year, so a colour means the same number of people at every hour and the day/night movement shows.
6. Band colours: the population scale in core/view/style, lightest for the fewest people.
7. The legend lists each band with its range in people per 100 m point.
   Readings (P6-02/P6-03): the points are summed on the 100 m map grid of coverage/view (`area_cell_m`) and smoothed with a Gaussian of `population_smooth_cells` (starting value 1 cell: enough to join the 100 m points into a surface without blurring districts together). A cell under `population_min` people (starting value 0.5: less than one person is "no people") is not coloured. "All hours of the year" weighs each hour the same: weekdays follow `hour_curve`, weekends are night all day. In this view a Show dropdown (people present, residents) takes the Service dropdown's place in the top strip, and the legend is one row of 10 swatches with their 11 edges.

8. Keep street outlines off by default and remember the choice independently of Areas. A place popup shows the underlying night and day totals in a 100 m square centred on the click. The heat map uses smoothed values, so the band can differ from these totals.

## Out of scope
- The colour values (core/view/style).

## Open questions
- How smooth the surface is (how far each point spreads).
