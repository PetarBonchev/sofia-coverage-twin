"""Splitting a long routing job over processes: SciPy's Dijkstra holds the GIL, so threads do not help."""
from __future__ import annotations

import multiprocessing
import os
from typing import Callable, Iterator

import numpy as np

PROCESSES = 8            # starting value: past 8 the copying eats the gain
WORTH_IT = 3_000_000     # sources × nodes; below this one process is faster than starting more


def split_run(work: Callable[[np.ndarray], object], sources: np.ndarray, n_nodes: int) -> Iterator[object]:
    """`work(part)` for consecutive parts of `sources`, results in order. Each part runs in a fork, which sees the
    parent's arrays without copying them; a part whose process fails is done here."""
    n = min(PROCESSES, len(os.sched_getaffinity(0)), len(sources))
    if n < 2 or len(sources) * n_nodes < WORTH_IT:
        yield work(sources)
        return
    ctx = multiprocessing.get_context("fork")

    def child(part, pipe):
        pipe.send(work(part))
        pipe.close()

    running = []
    try:
        for part in np.array_split(sources, n):
            here, there = ctx.Pipe(duplex=False)
            p = ctx.Process(target=child, args=(part, there), daemon=True)
            p.start()
            there.close()
            running.append((part, here, p))
        for part, here, p in running:
            try:
                out = here.recv()
            except EOFError:
                out = work(part)
            yield out
            p.join()
    finally:
        for _, here, p in running:
            here.close()
            if p.is_alive():
                p.terminate()
            p.join()
