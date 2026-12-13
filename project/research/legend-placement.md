# Where to put the editable legend

Keep it at the **upper right**, across from View. This puts the two controls that change the meaning of the colours on one line. The editor can open below the scale and the scenario picker can keep its space at the bottom.

## Other maps

- The [Mapbox GL JS choropleth example](https://docs.mapbox.com/mapbox-gl-js/example/updating-choropleth/) anchors the key near the bottom right and changes it at the scale boundary. The corner works well for a small readout. A clickable key needs room to open too.
- [ArcGIS Web Editor](https://doc.arcgis.com/en/web-editor/12.2/create-and-edit/open-save-map.htm) opens the legend from the contents toolbar. A panel allows lengthy layer descriptions. Opening it for a single threshold adds a step to every comparison.
- [kepler.gl map settings](https://docs.kepler.gl/docs/user-guides/m-map-settings) let the viewer toggle the legend. This frees the canvas for inspection. Sofia already has a hide-controls action and both side panels can collapse.

## Sofia prototypes

Both captures use the same service, camera, coverage result and 1280 × 800 viewport. The lower position is a temporary CSS placement for comparison. The app uses the upper one.

| [Upper right](../board/shots/P10-02/top.png) | [Lower right](../board/shots/P10-02/lower.png) |
| --- | --- |
| ![Upper legend](../board/shots/P10-02/top.png) | ![Lower legend](../board/shots/P10-02/lower.png) |
| Aligned with View. Leaves the loading notes below View readable. | Frees the upper edge. Competes with editing tools at the bottom and would need to open upwards. |

See [Q12](../board/questions/Q12-legend-position.md) for the recorded preference decision.
