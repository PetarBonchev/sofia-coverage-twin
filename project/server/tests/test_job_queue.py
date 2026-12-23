"""core/stack, Interactive queue: jobs outlive their worker, live runs give way, old results go."""
import psycopg
import pytest

from sct import heartbeat, jobs, processes
from sct.errors import ApiError
from sct.processes import Process


def add(db, process="sleep", inputs=None):
    return jobs.submit(db, process, inputs or {"steps": 1, "delay_s": 0})["job_id"]


def test_a_job_whose_worker_stopped_is_queued_again_once_then_fails(db_url, db):
    a = add(db)
    for want in ("queued", "failed"):
        with psycopg.connect(db_url) as worker:
            assert jobs.claim(worker)["id"] == a
            assert jobs.recover(db) == []                      # its worker is alive
            assert jobs.status(db, a)["status"] == "running"
        assert jobs.recover(db) == [a]
        assert jobs.status(db, a)["status"] == want
        db.commit()
    assert jobs.status(db, a)["error"]["code"] == "internal_error"


def test_a_finished_job_lets_its_lock_go(db_url, db):
    add(db)
    assert jobs.run_next(db)
    assert db.execute("SELECT count(*) FROM pg_locks l JOIN pg_database d ON d.oid = l.database AND d.datname = current_database() "
                      "WHERE locktype = 'advisory' AND classid = %s", (jobs.LOCK,)).fetchone() == (0,)


def test_waiting_jobs_run_between_the_hours_of_a_live_run(db, monkeypatch):
    order = []

    def live(inputs, ctx):
        waiting.append(add(db))
        ctx.pause()
        order.append(jobs.status(db, waiting[0])["status"])
        ctx.pause()                                            # nothing waits: goes on
        return {}

    waiting = []
    monkeypatch.setitem(processes.REGISTRY, "live", Process(live, "live", {}, {}, needs_data=False))
    a, b = add(db, "live"), add(db, "live")
    assert jobs.run_next(db)
    assert order == ["done"] and jobs.status(db, a)["status"] == "done"
    assert jobs.status(db, b)["status"] == "queued"            # nobody waits for another live run


def test_old_finished_jobs_and_results_are_deleted(db):
    old, new, queued = add(db), add(db), add(db)
    assert jobs.run_next(db) and jobs.run_next(db)
    db.execute("INSERT INTO data_version (id) VALUES ('v')")
    db.execute("INSERT INTO result_cache (key, process, data_version, result) VALUES ('old', 'x', 'v', '{}'), ('new', 'x', 'v', '{}')")
    db.execute("UPDATE result_cache SET created_at = now() - interval '8 days' WHERE key = 'old'")
    db.execute("UPDATE job SET updated_at = now() - interval '8 days' WHERE id IN (%s, %s)", (old, queued))
    assert jobs.prune(db) == 2
    assert {r[0] for r in db.execute("SELECT id FROM job")} == {new, queued}
    assert db.execute("SELECT key FROM result_cache").fetchall() == [("new",)]


def test_a_working_job_keeps_the_heart_beating(db, monkeypatch, tmp_path):
    monkeypatch.setenv("HEARTBEAT_DIR", str(tmp_path))
    beats = []
    monkeypatch.setattr(jobs, "beat", beats.append)
    add(db)
    jobs.run_next(db)
    assert "worker" in beats


def test_inputs_that_are_not_an_object_are_refused(db):
    with pytest.raises(ApiError) as e:
        jobs.submit(db, "coverage", ["x"])
    assert e.value.code == "invalid_input"


def test_result_as_text_equals_the_result(db):
    import json
    a = add(db)
    jobs.run_next(db)
    assert json.loads(jobs.result_json(db, a)) == json.loads(json.dumps(jobs.result(db, a)))
