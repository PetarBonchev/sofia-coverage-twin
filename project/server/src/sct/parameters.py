"""Every parameter named in the specs, with its default and source spec.

A parameter is a named value with a default that a scenario may override
(scenarios/data, `parameters` field). Values marked as research come from
project/research/parameters.md and are starting points for calibration.
`None` means the spec leaves the value open.
"""
from __future__ import annotations

import copy
from contextvars import ContextVar

BASE = ContextVar("base", default={})
from dataclasses import dataclass
from typing import Any

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
ROAD_TYPES = ("motorway", "trunk", "primary", "secondary", "tertiary", "residential", "service", "other")


@dataclass(frozen=True)
class Parameter:
    name: str
    default: Any
    unit: str
    spec: str


# TomTom Traffic Index, Sofia `metro` area, 2025: extra travel time over free flow,
# by day of week (rows) and hour 0..23 (core/logic/travel-time/time-of-day).
_CITY_CONGESTION = {
    "mon": [0.09, 0.08, 0.09, 0.09, 0.08, 0.09, 0.14, 0.49, 0.73, 0.53, 0.40, 0.41, 0.45, 0.45, 0.44, 0.42, 0.51, 0.77, 0.63, 0.33, 0.21, 0.17, 0.14, 0.12],
    "tue": [0.09, 0.09, 0.10, 0.11, 0.10, 0.09, 0.15, 0.50, 0.75, 0.57, 0.44, 0.44, 0.48, 0.49, 0.48, 0.46, 0.57, 0.85, 0.70, 0.38, 0.23, 0.18, 0.15, 0.12],
    "wed": [0.09, 0.09, 0.10, 0.11, 0.09, 0.09, 0.14, 0.50, 0.73, 0.55, 0.44, 0.43, 0.47, 0.49, 0.47, 0.46, 0.57, 0.86, 0.71, 0.40, 0.24, 0.18, 0.16, 0.12],
    "thu": [0.09, 0.09, 0.10, 0.11, 0.09, 0.09, 0.14, 0.48, 0.70, 0.52, 0.43, 0.44, 0.48, 0.50, 0.49, 0.47, 0.59, 0.87, 0.72, 0.41, 0.24, 0.18, 0.16, 0.13],
    "fri": [0.10, 0.09, 0.09, 0.09, 0.08, 0.08, 0.14, 0.44, 0.59, 0.45, 0.43, 0.47, 0.53, 0.57, 0.56, 0.54, 0.62, 0.79, 0.60, 0.36, 0.24, 0.19, 0.17, 0.15],
    "sat": [0.12, 0.10, 0.10, 0.09, 0.08, 0.08, 0.09, 0.12, 0.15, 0.22, 0.30, 0.35, 0.39, 0.40, 0.35, 0.29, 0.28, 0.28, 0.27, 0.24, 0.20, 0.17, 0.16, 0.14],
    "sun": [0.11, 0.10, 0.09, 0.08, 0.07, 0.07, 0.08, 0.09, 0.11, 0.14, 0.18, 0.22, 0.26, 0.28, 0.26, 0.25, 0.27, 0.28, 0.27, 0.22, 0.18, 0.16, 0.14, 0.11],
}

# Floor-area criteria for choosing each preset's real area (future-district/data rule 3).
_PRESET_CRITERIA = {
    "block_district": {"size_m": 1000, "residents_per_km2": [10000, None], "residential_share_min": 0.70, "median_levels": [8, None], "apartment_buildings_min": 30},
    "block_quarter": {"size_m": 500, "residents_per_km2": [12000, None], "residential_share_min": 0.75, "median_levels": [8, None]},
    "new_complex": {"size_m": 500, "residents_per_km2": [4000, 12000], "residential_share_min": 0.75, "median_levels": [4, 8], "gates_max": 2, "built_after_year": 2000},
    "house_district": {"size_m": 1000, "residents_per_km2": [1000, 4000], "residential_share_min": 0.80, "median_levels": [None, 3], "house_share_min": 0.50},
    "house_street": {"size_m": 200, "residents_per_km2": [1000, 5000], "house_share_min": 0.80, "median_levels": [None, 3], "buildings": [5, 30]},
    "village_core": {"size_m": 500, "residents_per_km2": [300, 2000], "residential_share_min": 0.70, "median_levels": [None, 3], "outside_urban_centre": True},
    "business_park": {"size_m": 1000, "residents_per_km2": [None, 1000], "office_share_min": 0.60, "median_levels": [4, None], "day_ratio_min": 3},
    "industrial_zone": {"size_m": 500, "residents_per_km2": [None, 300], "industrial_share_min": 0.60, "median_levels": [None, 3]},
    "mixed_centre": {"size_m": 500, "residents_per_km2": [8000, None], "residential_share": [0.40, 0.80], "retail_office_share_min": 0.20, "median_levels": [4, None], "inside_urban_centre": True},
    "single_block": {"size_m": 200, "apartment_buildings": [1, 2], "median_levels": [8, None], "access_streets_min": 1},
    "road_grid": {"size_m": 1000, "like": "block_district", "drop_buildings": True, "road_density_km_per_km2_min": 15},
    "park": {"size_m": 500, "residents_per_km2": [None, 100], "footprint_share_max": 0.05, "green_share_min": 0.70, "roads_only_on_edges": True},
}

_PARAMS: list[Parameter] = [
    Parameter("ambulance_crews_on_duty", 30, "crews", "core/data/stations"),
    Parameter("ambulance_calls_per_year", 136000, "calls/year", "core/logic/ambulance-availability"),
    Parameter("ambulance_call_hour_curve", [1/24]*24, "hourly share", "core/logic/ambulance-availability"),
    Parameter("hospital_share", 0.28, "share", "core/logic/ambulance-availability"),
    Parameter("scene_time_s", 1320, "s", "core/logic/ambulance-availability"),
    Parameter("handover_s", 1200, "s", "core/logic/ambulance-availability"),
    Parameter("ambulance_snapshots", 500, "snapshots", "core/logic/ambulance-availability"),
    # core/logic/travel-time/base-speed (research §1)
    Parameter("base_speed_kmh", {"motorway": 100, "trunk": 70, "primary": 50, "secondary": 45, "tertiary": 40, "residential": 30, "service": 15, "other": 25}, "km/h by road_type", "core/logic/travel-time/base-speed"),
    # core/logic/travel-time/intersections (research §2); car delays left open by the spec
    Parameter("node_delay_s", {
        "emergency": {"traffic_signals": 5, "roundabout": 6, "signal_crossing": 2, "crossing": 1, "intersection": 2,
                      "none": 0},
        "car": {"traffic_signals": 20, "roundabout": 8, "signal_crossing": 10, "crossing": 2,
                "intersection": 4, "none": 0},   # car values other than signals: starting values (Q6)
    }, "s by vehicle mode and node_type", "core/logic/travel-time/intersections"),
    # core/logic/travel-time/segment-time (research §6)
    Parameter("overspeed", 1.2, "factor", "core/logic/travel-time/segment-time"),
    Parameter("emergency_bonus", 1.7, "factor", "core/logic/travel-time/segment-time"),
    Parameter("contraflow_factor", 0.5, "factor", "core/logic/travel-time/segment-time"),
    # core/logic/travel-time/time-of-day (research §3)
    Parameter("city_congestion", _CITY_CONGESTION, "share of extra time, day x hour", "core/logic/travel-time/time-of-day"),
    Parameter("season_factor", {"normal": 1.0, "summer": 0.68, "winter_holidays": 0.75}, "factor by season", "core/logic/travel-time/time-of-day"),
    Parameter("season_dates", {"summer": ["07-01", "08-31"], "winter_holidays": ["12-24", "01-03"]}, "MM-DD inclusive; rest is normal", "core/logic/travel-time/time-of-day"),
    Parameter("road_weight", {"motorway": 0.8, "trunk": 1.2, "primary": 1.2, "secondary": 1.0, "tertiary": 0.8, "residential": 0.4, "service": 0.2, "other": 0.5}, "factor by road_type", "core/logic/travel-time/time-of-day"),
    # core/logic/travel-time/weather (research §4)
    Parameter("weather_factor", {"clear": 1.0, "rain": 0.92, "heavy_rain": 0.85, "snow": 0.75, "ice": 0.70, "fog": 0.90}, "factor by condition", "core/logic/travel-time/weather"),
    # core/logic/travel-time/works (research §5)
    Parameter("partial_works_factor", 0.6, "factor", "core/logic/travel-time/works"),
    # core/logic/travel-time/snapping (research §6)
    Parameter("max_walk", 750, "m", "core/logic/travel-time/snapping"),
    Parameter("population_smooth_cells", 1.0, "cells (starting value: Gaussian sigma of one cell smooths the 100 m points into a surface)", "population/view"),
    Parameter("population_min", 0.5, "people per cell (starting value: below this a cell counts as having no people)", "population/view"),
    Parameter("area_cell_m", 100, "m (starting value: a city block; about 0.6 MB per service for Sofia)", "coverage/view"),
    Parameter("walk_speed", 4.5, "km/h", "core/logic/travel-time/snapping"),
    # core/logic/routing
    Parameter("turnout_s", {"ambulance": 60, "fire": 80}, "s by service", "core/logic/routing"),
    Parameter("cutoff", 2400, "s (40 min)", "core/logic/routing"),
    # core/data/stations
    Parameter("crews_total_default", 2, "crews per station", "core/data/stations"),
    Parameter("match_radius", 300, "m", "core/data/stations"),
    # core/data/population (research §7)
    Parameter("hour_curve", [0, 0, 0, 0, 0, 0, 0, 0.25, 0.6, 0.9, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 0.9, 0.6, 0.3, 0.15, 0.05, 0, 0, 0], "day share 0-1 by hour", "core/data/population"),
    # core/data/quality
    Parameter("quality_area_margin", 1000, "m outside Sofia Municipality", "core/data/quality"),
    Parameter("quality_outside_share", 0.01, "share of features outside the margin, above = fail", "core/data/quality"),
    Parameter("quality_road_length_change", {"fail": 0.10, "warning": 0.02}, "share vs previous version", "core/data/quality"),
    Parameter("quality_largest_component_share", {"fail": 0.95, "warning": 0.99}, "share of nodes, below = fail/warning", "core/data/quality"),
    Parameter("quality_building_count_change", {"fail": 0.10, "warning": 0.02}, "share vs previous version", "core/data/quality"),
    Parameter("quality_population_district_diff", 1, "persons", "core/data/quality"),
    Parameter("quality_district_count", 24, "districts", "core/data/quality"),
    Parameter("quality_forecast_hours", {"fail": 24, "warning": 168}, "hours, below = fail/warning", "core/data/quality"),
    # data-sync/data
    Parameter("keep_weeks", 8, "weekly versions", "data-sync/data"),
    # weather/data (research §4)
    Parameter("weather_refresh", 6, "h", "weather/data"),
    Parameter("weather_forecast_days", 7, "days", "weather/data"),
    Parameter("weather_elevation", 550, "m", "weather/data"),
    Parameter("snow_depth_min", 0.02, "m", "weather/data"),
    Parameter("ice_temp_max", 0, "°C", "weather/data"),
    Parameter("ice_lookback", 12, "h", "weather/data"),
    Parameter("ice_precip_min", 0.5, "mm summed over lookback", "weather/data"),
    Parameter("heavy_rain_min", 7.6, "mm/h", "weather/data"),
    Parameter("rain_min", 0.5, "mm/h", "weather/data"),
    Parameter("fog_weather_codes", [45, 48], "WMO codes", "weather/data"),
    # kpis/logic
    Parameter("limit_s", {"ambulance": 480, "ambulance_long": 900, "fire": 600}, "s (8, 15, 10 min)", "kpis/logic"),
    # recommend/logic
    Parameter("k", 2, "stations", "recommend/logic"),
    Parameter("new_crews", 1, "crews per added station", "recommend/logic"),
    Parameter("spot_count", 3, "real spots per ideal point", "recommend/logic"),
    Parameter("spot_radius", 1000, "m", "recommend/logic"),
    Parameter("runner_up_count", 3, "ideal points", "recommend/logic"),
    # candidate-sites/data
    Parameter("ideal_spacing", 300, "m", "candidate-sites/data"),
    Parameter("ideal_road_types", ["trunk", "primary", "secondary", "tertiary"], "road types", "candidate-sites/data"),
    Parameter("min_area_ambulance", 1000, "m2", "candidate-sites/data"),
    Parameter("min_area_fire", 2000, "m2", "candidate-sites/data"),
    # live/logic
    Parameter("live_history_days", 7, "days", "live/logic"),
    Parameter("alert_drop_pp", 5, "percentage points", "live/logic"),
    # future-district/data (research §8)
    Parameter("gate_radius", 200, "m", "future-district/data"),
    Parameter("default_levels", {"house": 2, "apartments": 6, "other": [1, 2]}, "levels when building:levels is missing (other: range from the spec)", "future-district/data"),
    Parameter("tagged_floor_area_min", 0.5, "share of floor area with a specific building tag", "future-district/data"),
    Parameter("preset_criteria", _PRESET_CRITERIA, "per preset type", "future-district/data"),
    # DEGURBA: urban centre / cluster cells on a 1 km grid (density inh/km², total of the connected cells)
    Parameter("degurba", {"centre_density": 1500, "centre_total": 50000, "cluster_density": 300, "cluster_total": 5000}, "inh/km², inh", "future-district/data"),
    Parameter("apartment_footprint_min", 300, "m2: building=yes in residential land use from this size is an apartment building, else a house", "future-district/data"),
    Parameter("levels_tagged_min", 3, "buildings with building:levels in a square for their median to be its height", "future-district/data"),
    Parameter("park_edge_band", 50, "m inside the square's edge where a park's roads may run", "future-district/data"),
    # validation/logic
    Parameter("validation_pairs", 100, "start-end pairs", "validation/logic"),
    Parameter("validation_pair_distance_m", [2000, 15000], "m straight line", "validation/logic"),
    Parameter("validation_departures", [["workday", "08:00"], ["workday", "17:30"], ["night", "03:00"]], "day kind, hour", "validation/logic"),
]

PARAMETERS: dict[str, Parameter] = {p.name: p for p in _PARAMS}


def defaults(conn=None) -> dict[str, Any]:
    """A fresh copy of every default, safe to modify."""
    base = BASE.get() if conn is None else conn.execute("SELECT overrides FROM model_settings").fetchone()[0]
    return {name: copy.deepcopy(base.get(name, p.default)) for name, p in PARAMETERS.items()}


def resolve(overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    """Defaults with a scenario's `parameters` overrides applied.

    Dict-valued parameters are merged one level deep, so an override such as
    `{"turnout_s": {"fire": 90}}` keeps the ambulance value.
    """
    values = defaults()
    for name, value in (overrides or {}).items():
        if name not in PARAMETERS:
            raise KeyError(name)
        if isinstance(values[name], dict) and isinstance(value, dict):
            values[name].update(copy.deepcopy(value))
        else:
            values[name] = copy.deepcopy(value)
    return values
