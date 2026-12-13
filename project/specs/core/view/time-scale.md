# core/view/time-scale — Reading response times

## Dependencies
- core/logic/routing
- core/view/style

## Input
- Arrival time, service limit L and routing cutoff C, all in seconds. Defaults are 480 s for ambulance, 600 s for fire and 2400 s for the cutoff.

## Output
- One colour per street or area cell and the corresponding legend.

## Rules
1. Apply the current service's limit to the fastest eligible arrival. Changing L moves the boundary immediately, including when a user selects 15 minutes for ambulance.
2. Within the limit, use ten bands from deep blue `#126388` to pale teal `#8ADAD6`. The last band includes L.
3. Beyond the limit, use ten bands from amber `#FFCA62` to rust `#933B23`. The abrupt change from teal to amber marks the boundary.
4. Times at or beyond C, missing times and unreachable places are white. The base street colour indicates that no calculation is available yet.
5. Divide each interval into ten equal parts, open on the left and closed on the right, with zero included in the first. Mix each pair of endpoints in linear sRGB at k/9 for k from 0 to 9.
6. Label the legend Within, Near and Beyond with a divider at L, the editable limit in minutes, the cutoff and a tooltip for each band. Near describes the light colours on either side of the divider. It has no separate numerical threshold.

## Examples
At an eight-minute limit, 480 s is teal, 481 s is amber and 2400 s is white. At a fifteen-minute limit, 481 s falls inside the blue range.
