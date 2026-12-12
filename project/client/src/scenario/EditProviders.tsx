// Everything that edits the scenario on the map: stations, works, incidents and future districts,
// with "show it on the map". One place, so the app and the tests use the same stack.
import type { ReactNode } from "react";
import { FocusProvider } from "../map/FocusContext";
import { DistrictProvider } from "./DistrictContext";
import { IncidentsProvider } from "./IncidentsContext";
import { StationsProvider } from "./StationsContext";
import { WorksProvider } from "./WorksContext";

type Loads = { loadStations?: Parameters<typeof StationsProvider>[0]["load"]; loadPresets?: Parameters<typeof DistrictProvider>[0]["load"];
  jobs?: Parameters<typeof DistrictProvider>[0]["jobs"] };

export function EditProviders({ children, loadStations, loadPresets, jobs }: { children: ReactNode } & Loads) {
  return (
    <FocusProvider>
      <StationsProvider load={loadStations}>
        <WorksProvider>
          <IncidentsProvider>
            <DistrictProvider load={loadPresets} jobs={jobs}>{children}</DistrictProvider>
          </IncidentsProvider>
        </WorksProvider>
      </StationsProvider>
    </FocusProvider>
  );
}
