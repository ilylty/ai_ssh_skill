import base64
import hashlib
import json
import os
import time
from dataclasses import dataclass
from typing import Any, Dict, Optional


_JOB_REF_INDEX_PATH = os.path.join(os.path.dirname(__file__), "job_refs.json")


@dataclass
class JobSpec:
    pid: int
    log: str
    exit_file: str
    started_ts_ms: int
    cmd: str
    cwd: Optional[str] = None


def encode_job_id(spec: JobSpec) -> str:
    payload = {
        "pid": spec.pid,
        "log": spec.log,
        "exit_file": spec.exit_file,
        "started_ts_ms": spec.started_ts_ms,
        "cmd": spec.cmd,
        "cwd": spec.cwd,
    }
    raw = json.dumps(payload, ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def job_ref_for(spec: JobSpec) -> str:
    payload = f"{spec.pid}|{spec.started_ts_ms}|{spec.log}|{spec.exit_file}|{spec.cwd or ''}".encode(
        "utf-8"
    )
    digest = hashlib.sha256(payload).hexdigest()[:12]
    return f"job-{digest}"


def decode_job_id(job_id: str) -> Dict[str, Any]:
    pad = "=" * (-len(job_id) % 4)
    raw = base64.urlsafe_b64decode((job_id + pad).encode("ascii"))
    return json.loads(raw.decode("utf-8"))


def _load_job_ref_index() -> Dict[str, str]:
    try:
        with open(_JOB_REF_INDEX_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items()}
    except Exception:
        pass
    return {}


def record_job_ref(job_ref: str, job_id: str) -> None:
    try:
        index = _load_job_ref_index()
        index[job_ref] = job_id
        with open(_JOB_REF_INDEX_PATH, "w", encoding="utf-8") as f:
            json.dump(index, f, ensure_ascii=True, indent=2, sort_keys=True)
    except Exception:
        pass


def resolve_job_handle(handle: str) -> str:
    if not handle.startswith("job-"):
        return handle
    index = _load_job_ref_index()
    return index.get(handle, handle)


def now_ms() -> int:
    return int(time.time() * 1000)
