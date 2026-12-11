"""Registry of computations the worker runs (OGC API Processes)."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable

import psycopg

from sct.errors import ProcessError


@dataclass
class Context:
    conn: psycopg.Connection
    data_version: str | None
    report: Callable[[float], None]   # progress 0..1


@dataclass
class Process:
    run: Callable[[dict, Context], dict]
    description: str
    inputs: dict = field(default_factory=dict)
    outputs: dict = field(default_factory=dict)
    needs_data: bool = True           # takes a data_version (conventions rule 4)


def _sleep(inputs: dict, ctx: Context) -> dict:
    steps = int(inputs.get("steps", 3))
    delay_s = float(inputs.get("delay_s", 0.05))
    for i in range(steps):
        if inputs.get("fail_at") == i:
            raise ProcessError("sleep_failed", {"step": i})
        time.sleep(delay_s)
        ctx.report((i + 1) / steps)
    return {"steps": steps}


REGISTRY: dict[str, Process] = {
    "sleep": Process(
        run=_sleep,
        description="Test process: waits in steps and reports progress",
        inputs={
            "steps": {"title": "steps", "schema": {"type": "integer"}, "minOccurs": 0, "maxOccurs": 1},
            "delay_s": {"title": "delay_s", "schema": {"type": "number"}, "minOccurs": 0, "maxOccurs": 1},
            "fail_at": {"title": "fail_at", "schema": {"type": "integer"}, "minOccurs": 0, "maxOccurs": 1},
        },
        outputs={"steps": {"title": "steps", "schema": {"type": "integer"}}},
        needs_data=False,
    ),
}
