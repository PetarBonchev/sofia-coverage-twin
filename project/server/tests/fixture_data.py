"""Load the test fixtures (quality/fixtures). Tests never call the internet."""
import json
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_city() -> dict:
    return _json(FIXTURES / "test_city" / "city.json")


def test_city_expected() -> dict:
    return _json(FIXTURES / "test_city" / "expected.json")


def real_sample_pbf() -> Path:
    return FIXTURES / "real_sample" / "oborishte.osm.pbf"


def real_sample_boundary() -> Path:
    return FIXTURES / "real_sample" / "oborishte_boundary.osm"


def recorded(name: str) -> dict:
    """A recorded API answer, e.g. recorded('open_meteo_forecast')."""
    return _json(FIXTURES / "recorded" / f"{name}.json")
