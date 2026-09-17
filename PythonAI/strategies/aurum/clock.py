import re
import time
import datetime as dt
from pathlib import Path

_MARK_RE = re.compile(r"^\s*(\d{1,2}):(\d{2})")


def load_marks(path) -> list:
    marks = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = _MARK_RE.match(line)
        if m:
            marks.add((int(m.group(1)), int(m.group(2))))
    return sorted(marks)


def default_clock_path() -> Path:
    for start in (Path.cwd(), Path(__file__).resolve().parents[3]):
        candidate = start / "CLOCK.md"
        if candidate.exists():
            return candidate
    return Path.cwd() / "CLOCK.md"


def _minute_of_day(t: dt.time) -> int:
    return t.hour * 60 + t.minute


def is_clock_beat(dt_naive, marks, tolerance_minutes: int = 0) -> bool:
    cur = _minute_of_day(dt_naive.time())
    for h, mm in marks:
        mark = h * 60 + mm
        dist = min(abs(cur - mark), 1440 - abs(cur - mark))
        if dist <= tolerance_minutes:
            return True
    return False