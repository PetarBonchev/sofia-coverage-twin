"""Shared model settings. Freeze one revision for the duration of a worker job."""

from contextlib import contextmanager
from psycopg.types.json import Jsonb
from sct.errors import ApiError
from sct.parameters import BASE, PARAMETERS

GROUPS = {
    "ambulance": "ambulance_crews_on_duty ambulance_calls_per_year ambulance_call_hour_curve hospital_share scene_time_s handover_s ambulance_snapshots",
    "limits": "limit_s cutoff",
    "travel": "base_speed_kmh node_delay_s overspeed emergency_bonus contraflow_factor city_congestion season_factor season_dates road_weight partial_works_factor",
    "routing": "max_walk area_cell_m walk_speed turnout_s crews_total_default match_radius",
    "weather": "weather_factor weather_refresh weather_forecast_days weather_elevation snow_depth_min ice_temp_max ice_lookback ice_precip_min heavy_rain_min rain_min fog_weather_codes",
    "population": "population_smooth_cells population_min hour_curve",
    "recommend": "k new_crews spot_count spot_radius runner_up_count ideal_spacing ideal_road_types min_area_ambulance min_area_fire",
    "districts": "gate_radius default_levels tagged_floor_area_min preset_criteria degurba apartment_footprint_min levels_tagged_min park_edge_band",
    "live": "live_history_days alert_drop_pp",
}
GROUP = {k: g for g, names in GROUPS.items() for k in names.split()}
READ_ONLY = set(
    "city_congestion hour_curve preset_criteria degurba fog_weather_codes season_dates ideal_road_types validation_departures".split()
)
INTEGER = set(
    "ambulance_crews_on_duty ambulance_snapshots ambulance_calls_per_year k new_crews spot_count runner_up_count crews_total_default quality_district_count quality_forecast_hours keep_weeks weather_refresh weather_forecast_days ice_lookback live_history_days validation_pairs levels_tagged_min default_levels".split()
)
RANGES = dict(
    walk_speed=(1, 10),
    scene_time_s=(0, 14400),
    handover_s=(0, 14400),
    turnout_s=(0, 3600),
    node_delay_s=(0, 3600),
    limit_s=(30, 10740),
    cutoff=(60, 10800),
    base_speed_kmh=(1, 200),
    ambulance_calls_per_year=(0, 1000000),
    ambulance_crews_on_duty=(1, 100),
    ambulance_snapshots=(1, 1000),
    area_cell_m=(50, 1000),
    population_smooth_cells=(0, 10),
    weather_forecast_days=(1, 16),
    weather_elevation=(-500, 9000),
    ice_temp_max=(-50, 50),
    ice_lookback=(1, 168),
    validation_pairs=(2, 100),
    ideal_spacing=(100, 5000),
    spot_count=(1, 20),
    runner_up_count=(1, 20),
    keep_weeks=(1, 104),
    k=(1, 10),
    new_crews=(1, 50),
    crews_total_default=(1, 50),
    default_levels=(1, 100),
    alert_drop_pp=(0, 100),
    weather_refresh=(1, 168),
    gate_radius=(1, 3000),
    max_walk=(1, 5000),
)
for name in "hospital_share ambulance_call_hour_curve quality_outside_share quality_largest_component_share quality_road_length_change quality_building_count_change tagged_floor_area_min".split():
    RANGES[name] = (0, 1)
for name in "overspeed emergency_bonus weather_factor season_factor contraflow_factor partial_works_factor road_weight".split():
    RANGES[name] = (0.01, 5)


@contextmanager
def scope(conn):
    token = BASE.set(conn.execute("SELECT overrides FROM model_settings").fetchone()[0])
    try:
        yield
    finally:
        BASE.reset(token)


def bounds(k):
    return RANGES.get(k, (1 if k in INTEGER else 0, 100000))


def valid(k, value, default):
    if isinstance(default, dict):
        return (
            isinstance(value, dict)
            and value.keys() == default.keys()
            and all(valid(k, value[i], d) for i, d in default.items())
        )
    if isinstance(default, list):
        return (
            isinstance(value, list)
            and len(value) == len(default)
            and all(valid(k, x, d) for x, d in zip(value, default))
        )
    lo, hi = bounds(k)
    return type(value) in (float, int) and lo <= value <= hi and (k not in INTEGER or value == int(value))


def update(conn, patch=None):
    saved, revision = conn.execute(
        "SELECT overrides,revision FROM model_settings" + (" FOR UPDATE" if patch is not None else "")
    ).fetchone()

    def reject(k):
        raise ApiError(400, "invalid_number", {"field": k})

    if patch is not None:
        for k, x in patch.items():
            if k not in PARAMETERS or k in READ_ONLY:
                reject(k)
            default = PARAMETERS[k].default
            if x is None:
                saved.pop(k, None)
                continue
            if isinstance(x, dict) and isinstance(default, dict):
                x = {**saved.get(k, default), **x}
            if not valid(k, x, default):
                reject(k)
            if k == "ambulance_call_hour_curve":
                if sum(x) <= 0:
                    reject(k)
                total = sum(x)
                x = [a / total for a in x]
            if k == "validation_pair_distance_m" and x[0] >= x[1]:
                reject(k)
            if k == "quality_largest_component_share" and x["fail"] > x["warning"]:
                reject(k)
            if k == "quality_forecast_hours" and x["fail"] > x["warning"]:
                reject(k)
            if (
                k in ("quality_road_length_change", "quality_building_count_change")
                and x["fail"] < x["warning"]
            ):
                reject(k)
            if k == "default_levels" and x["other"][0] > x["other"][1]:
                reject(k)
            if k in INTEGER and isinstance(x, (int, float)):
                x = int(x)
            if x == default:
                saved.pop(k, None)
            else:
                saved[k] = x
        limits = saved.get("limit_s", PARAMETERS["limit_s"].default)
        if (
            max(limits.values()) >= saved.get("cutoff", 2400)
            or limits["ambulance"] >= limits["ambulance_long"]
        ):
            reject("limit_s")
        revision += 1
        conn.execute("UPDATE model_settings SET overrides=%s, revision=%s", (Jsonb(saved), revision))
        conn.commit()
    return dict(
        revision=revision,
        values={k: saved.get(k, p.default) for k, p in PARAMETERS.items()},
        schema={
            k: dict(
                group=GROUP.get(k, "data"),
                unit=p.unit.split(" ")[0],
                spec=p.spec,
                default=p.default,
                bounds=bounds(k),
                integer=k in INTEGER,
                readonly=k in READ_ONLY,
            )
            for k, p in PARAMETERS.items()
        },
    )
