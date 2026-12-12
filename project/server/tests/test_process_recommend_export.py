"""P4-04: recommend and export jobs end to end through the worker (core/api/conventions)."""
import base64
import io
import json

import pytest
from starlette.testclient import TestClient

from sct import export as X, processes
from sct.api.app import app
from sct.worker import state as W
from test_export import SC, read_csv, tiny_png, town as export_town  # noqa: F401  (fixture)
from test_kpis import fixture_kpi_base
from test_process_jobs import run


@pytest.fixture
def town(db_url, export_town):
    db, state = export_town

    def loader(conn, v):
        s = W.load_state(conn, v)
        s.kpi = fixture_kpi_base()
        return s
    processes.STATE = W.StateCache(loader)
    yield TestClient(app), db, state.data_version
    processes.STATE = None


REC = {"scenario": SC, "service": "ambulance", "mode": "add", "k": 1}


def test_rule1_recommend_and_export_are_listed(town):
    client, *_ = town
    ids = {p["id"] for p in client.get("/api/v1/processes", params={"f": "json"}).json()["processes"]}
    assert {"recommend", "export"} <= ids


def test_recommend_job_end_to_end(town):
    client, db, v = town
    st, r = run(client, db, "recommend", REC)
    assert st["status"] == "done" and st["progress"] == 1, st
    body = r.json()
    assert body["data_version"] == v and body["cached"] is False
    assert len(body["stations"]) == 1 and body["optimal"] is True
    assert {"gain_order", "runner_ups", "kpis", "text", "after_spots"} <= set(body)
    assert body["stations"][0]["spots"][0]["id"] == "p1"
    assert body["text"]["stations"][0]["message_key"].startswith("recommend.text.")
    _, again = run(client, db, "recommend", REC)
    assert again.json()["cached"] is True
    _, other = run(client, db, "recommend", {**REC, "k": 2})
    assert other.json()["cached"] is False and len(other.json()["stations"]) == 2


def test_recommend_job_errors(town):
    client, db, _ = town
    st, r = run(client, db, "recommend", {**REC, "service": "police"})
    assert st["status"] == "failed" and st["error"]["code"] == "invalid_service"
    assert r.status_code == 422 and set(r.json()) == {"code", "message_key", "params"}


def file_of(client, result):
    r = client.get(result["file"])
    assert r.status_code == 200
    assert r.headers["content-disposition"] == f'attachment; filename="{result["filename"]}"'
    return r


def test_export_link(town):
    client, db, v = town
    view = {"center": [23.32, 42.64], "zoom": 15}
    st, r = run(client, db, "export", {"format": "link", "scenario": SC, "view": view, "app_url": "http://x/"})
    url = r.json()["url"]
    back = X.read_link(url)
    assert url.startswith("http://x/?link=") and back["data_version"] == v and back["view"] == view


def test_export_csv_and_pdf_of_a_scenario(town):
    client, db, v = town
    _, r = run(client, db, "export", {"format": "csv", "scenario": SC, "lang": "en"})
    assert [x[0] for x in read_csv(file_of(client, r.json()).content)[1:]] == ["city", "West", "East"]
    _, r = run(client, db, "export", {"format": "csv", "scenario": SC, "lang": "bg"})
    res = r.json()
    assert res["content_type"].startswith("text/csv") and res["filename"] == f"sct-scenario-{v}.csv"
    rows = read_csv(file_of(client, res).content)
    assert [x[0] for x in rows[1:]] == ["град", "Люлин", "Младост"]
    png = base64.b64encode(tiny_png()).decode()
    _, r = run(client, db, "export", {"format": "pdf", "scenario": SC, "map_png": png, "lang": "bg"})
    f = file_of(client, r.json())
    assert f.headers["content-type"] == "application/pdf" and f.content.startswith(b"%PDF")
    from pypdf import PdfReader
    text = "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(f.content)).pages)
    assert "Люлин" in text and "No map image was sent." not in text


def test_export_of_a_comparison_from_its_job(town):
    client, db, _ = town
    a = {**SC, "works": [{"segment": 1, "state": "full"}]}
    _, c = run(client, db, "compare", {"a": {"scenario": a}, "b": "twin"})
    cmp_job = c.json()
    jid = db.execute("SELECT id FROM job WHERE process = 'compare' ORDER BY created_at DESC LIMIT 1").fetchone()[0]
    _, r = run(client, db, "export", {"format": "csv", "content": "compare", "from_job": jid})
    rows = read_csv(file_of(client, r.json()).content)
    # SC's 2.5 min limit makes the headline reached_2.5 (kpis/logic); the example's reached_8 has the default limit
    assert rows[0][:4] == ["district", "reached_2.5_A", "reached_2.5_B", "reached_2.5_diff"]
    assert rows[1][1] == str(cmp_job["kpis"]["city"]["ambulance"]["reached_2.5"]["a"])
    _, r = run(client, db, "export", {"format": "pdf", "content": "compare", "from_job": jid})
    assert file_of(client, r.json()).content.startswith(b"%PDF")


def test_export_geopackage_of_a_recommendation(town, tmp_path):
    import pyogrio
    client, db, _ = town
    run(client, db, "recommend", REC)
    jid = db.execute("SELECT id FROM job WHERE process = 'recommend' ORDER BY created_at DESC LIMIT 1").fetchone()[0]
    _, r = run(client, db, "export", {"format": "gpkg", "content": "recommend", "from_job": jid})
    p = tmp_path / "rec.gpkg"
    p.write_bytes(file_of(client, r.json()).content)
    assert {n for n, _ in pyogrio.list_layers(p)} == {"streets", "buildings", "districts", "stations", "ideal_points",
                                                     "real_spots"}
    _, r = run(client, db, "export", {"format": "pdf", "content": "recommend", "from_job": jid})
    assert file_of(client, r.json()).content.startswith(b"%PDF")


def test_export_errors(town):
    client, db, _ = town
    st, _ = run(client, db, "export", {"format": "docx", "scenario": SC})
    assert st["status"] == "failed" and st["error"]["code"] == "invalid_export_format"
    st, _ = run(client, db, "export", {"format": "pdf", "content": "recommend"})
    assert st["status"] == "failed" and st["error"]["code"] == "invalid_from_job"
    r = client.post("/api/v1/processes/sleep/execution", json={"inputs": {"steps": 1, "delay_s": 0}})
    jid = r.json()["job_id"]
    assert client.get(f"/api/v1/jobs/{jid}/file").json()["code"] == "job_not_done"
    from sct import jobs
    jobs.run_next(db)
    assert client.get(f"/api/v1/jobs/{jid}/file").json()["code"] == "file_not_found"
    json.dumps(st)
