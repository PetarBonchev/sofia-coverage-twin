from sct import heartbeat


def test_missing_beat_fails(tmp_path, monkeypatch):
    monkeypatch.setenv("HEARTBEAT_DIR", str(tmp_path))
    assert heartbeat.age_s("x") is None
    assert heartbeat.main(["", "x"]) == 1


def test_fresh_beat_is_young(tmp_path, monkeypatch):
    monkeypatch.setenv("HEARTBEAT_DIR", str(tmp_path))
    heartbeat.beat("x")
    assert heartbeat.age_s("x") < 5
