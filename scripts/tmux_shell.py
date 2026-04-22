import re
import shlex
from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass(frozen=True)
class TmuxResult:
    output: str
    exit_code: Optional[int]


_EXIT_RE = re.compile(r"__AI_EXIT__:(\d+)")


def has_marker(output: str, marker: str) -> bool:
    return marker in (output or "")


def clean_captured_output(output: str, command: str, marker: str) -> str:
    text = (output or "").replace("\r", "")
    lines = text.splitlines()

    cleaned: list[str] = []
    marker_seen = False
    exit_pending = False

    for line in lines:
        if "__AI_DONE__" in line:
            marker_seen = True
            break
        if marker in line:
            marker_seen = True
            break
        if "__AI_EXIT__" in line and marker in line:
            marker_seen = True
            break
        if "printf '\\n__AI_EXIT__:%s\\n' $?; printf '\\n" in line:
            continue
        if line.startswith("__AI_EXIT__:"):
            exit_pending = True
            continue
        if exit_pending and not line.strip():
            continue
        if exit_pending:
            exit_pending = False

        cleaned.append(line)

    while cleaned and not cleaned[0].strip():
        cleaned.pop(0)
    while cleaned and not cleaned[-1].strip():
        cleaned.pop()

    if cleaned and cleaned[0].strip() == command.strip():
        cleaned.pop(0)

    while cleaned and cleaned[0].strip().endswith(command.strip()) and cleaned[0].strip() != command.strip():
        break

    prompt_re = re.compile(r"^[^\n]*[#$] ?$")
    while cleaned and prompt_re.match(cleaned[-1].rstrip()):
        cleaned.pop()

    result = "\n".join(cleaned)
    if result and marker_seen:
        result += "\n"
    return result


def tmux_has(tmux_check_stdout: str) -> bool:
    return (tmux_check_stdout or "").strip() == "0"


def build_open_cmd(session: str, *, cwd: Optional[str] = None) -> str:
    sess = shlex.quote(session)
    if cwd:
        return f"tmux new-session -d -s {sess} -c {shlex.quote(cwd)}"
    return f"tmux new-session -d -s {sess}"


def build_send_cmd(session: str, cmd: str, marker: str) -> str:
    sess = shlex.quote(session)
    exit_line = f"printf '\\n__AI_EXIT__:%s\\n' $?; printf '\\n{marker}\\n'"
    return (
        f"tmux send-keys -t {sess} -- {shlex.quote(cmd)} Enter ; "
        f"tmux send-keys -t {sess} -- {shlex.quote(exit_line)} Enter"
    )


def build_capture_cmd(session: str, *, lines: int = 200) -> str:
    sess = shlex.quote(session)
    return f"tmux capture-pane -p -t {sess} -S -{int(lines)}"


def parse_exit_code(output: str) -> Optional[int]:
    m = None
    for m in _EXIT_RE.finditer(output or ""):
        pass
    if not m:
        return None
    try:
        return int(m.group(1))
    except Exception:
        return None
