"""pygeoapi process plugins: metadata only, so pygeoapi can list processes.

Execution never runs inside pygeoapi; sct.api.app queues a job and the
worker runs the process from sct.processes.
"""
from pygeoapi.process.base import BaseProcessor

from sct.processes import REGISTRY


def _metadata(process_id: str) -> dict:
    p = REGISTRY[process_id]
    return {
        "version": "1",
        "id": process_id,
        "title": process_id,
        "description": p.description,
        "jobControlOptions": ["async-execute"],
        "keywords": [],
        "inputs": p.inputs,
        "outputs": p.outputs,
    }


class SleepProcessor(BaseProcessor):
    def __init__(self, processor_def):
        super().__init__(processor_def, _metadata("sleep"))

    def execute(self, data, outputs=None):  # pragma: no cover - the worker runs it
        raise NotImplementedError("queued by sct.api.app")


class CoverageProcessor(SleepProcessor):
    def __init__(self, processor_def):
        BaseProcessor.__init__(self, processor_def, _metadata("coverage"))


def _processor(process_id: str):
    class P(SleepProcessor):
        def __init__(self, processor_def):
            BaseProcessor.__init__(self, processor_def, _metadata(process_id))
    P.__name__ = P.__qualname__ = f"{process_id.capitalize()}Processor"
    return P


DispatchProcessor = _processor("dispatch")
KpisProcessor = _processor("kpis")
CompareProcessor = _processor("compare")
RecommendProcessor = _processor("recommend")
ExportProcessor = _processor("export")
AreasProcessor = _processor("areas")
AdditionsProcessor = _processor("additions")
