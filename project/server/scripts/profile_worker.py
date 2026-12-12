"""Run instead of the normal worker on an isolated benchmark stack."""
from time import perf_counter
from sct import jobs, compute, areas, processes
from sct.logic import additions, routing, snapping
from sct.worker import state, __main__


def measure(obj, name):
    original = getattr(obj, name)

    def wrap(*args, **kwargs):
        start = perf_counter()
        out = original(*args, **kwargs)
        print(name, round(perf_counter() - start, 3), flush=True)
        return out
    setattr(obj, name, wrap)


for obj, name in [(state.StateCache, "get"), (additions, "apply"), (routing, "route"),
                  (snapping.Snapper, "snap_many"), (compute, "points"), (areas, "grid"),
                  (state, "cached"), (jobs, "run")]:
    measure(obj, name)

original_claim = jobs.claim


def claim(conn):
    row = original_claim(conn)
    if row:
        wait, = conn.execute("SELECT extract(epoch from updated_at-created_at) FROM job WHERE id=%s",
                             (row["id"],)).fetchone()
        print(row["process"], row["id"], "queue", wait)
    return row


jobs.claim = claim
for process in processes.REGISTRY.values():
    measure(process, "run")
__main__.main()
