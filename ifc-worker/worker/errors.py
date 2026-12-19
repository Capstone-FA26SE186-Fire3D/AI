"""Public worker failures contain stable diagnostics, never raw tool exception text."""
from __future__ import annotations

import json
import re


class WorkerStepError(Exception):
    def __init__(self, code: str, step: str, ifc_global_ids=(), *, message="IFC worker step failed."):
        self.issue = {"code": code, "step": step, "message": message}
        ids = [g for g in ifc_global_ids if isinstance(g, str) and re.fullmatch(r"[0-9A-Za-z_$]{22}", g)][:20]
        if ids:
            self.issue["ifcGlobalIds"] = ids
        super().__init__(json.dumps(self.issue, separators=(",", ":")))


def call_step(step, code, action, *args, **kwargs):
    try:
        return action(*args, **kwargs)
    except WorkerStepError:
        raise
    except Exception as exc:
        raise WorkerStepError(code, step) from exc


def failure_reason(exc: Exception) -> str:
    if isinstance(exc, WorkerStepError):
        return str(exc)
    # Codes in BE responses are useful for tracing; raw detail/title/URLs are never returned.
    code = getattr(exc, "code", None)
    if code in {"OUTPUT_CONFLICT", "GateUnreachable", "OUTPUT_INVALID", "INPUT_CONFLICT"}:
        return str(WorkerStepError(code, "register"))
    return str(WorkerStepError("IFC_WORKER_FAILED", "process"))
