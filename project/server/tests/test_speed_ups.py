"""The faster ways give the same answers as the plain ones."""
import numpy as np
import pytest
from scipy.sparse import csr_matrix

from sct import recommend
from sct.logic import parallel


@pytest.mark.parametrize("mode", ["add", "redesign"])
def test_leaving_out_ideal_points_does_not_change_the_best_choice(monkeypatch, mode):
    rng = np.random.default_rng(1)
    for k in (1, 2, 3):
        cover = csr_matrix(rng.random((60, 200)) < rng.uniform(0.01, 0.2, (60, 1)))
        weight = rng.random(200) * 100
        few = recommend.promising(cover, weight, k)
        args = (cover, weight, k, csr_matrix((1, 200), dtype=bool) if mode == "add" else None, None, mode)
        fast = recommend.solve(*args)
        with monkeypatch.context() as m:
            m.setattr(recommend, "promising", lambda c, *_: np.arange(c.shape[0]))
            full = recommend.solve(*args)
        assert fast.covered_weight == pytest.approx(full.covered_weight, rel=1e-6)
        assert set(full.chosen) <= set(few.tolist())


def test_split_run_keeps_the_order_and_survives_a_dead_process(monkeypatch):
    import os
    me = os.getpid()

    def work(part):
        if os.getpid() != me and part[0] == 0:
            os._exit(1)
        return part * 2

    monkeypatch.setattr(parallel, "WORTH_IT", 0)
    monkeypatch.setattr(parallel, "PROCESSES", 3)
    assert np.concatenate(list(parallel.split_run(work, np.arange(10), 1))).tolist() == list(range(0, 20, 2))
