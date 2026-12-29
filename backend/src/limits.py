"""Keeps the public live run affordable: a cap on runs at once, and on runs per visitor."""
import time
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager

RUNS_AT_ONCE = 20
RUNS_PER_VISITOR = 10
WINDOW_SECONDS = 10 * 60

_active = 0
_starts: dict[str, deque[float]] = {}


def _over_limit(visitor: str) -> bool:
    now = time.monotonic()
    for name in [n for n, times in _starts.items() if times[-1] <= now - WINDOW_SECONDS]:
        del _starts[name]
    times = _starts.setdefault(visitor, deque(maxlen=RUNS_PER_VISITOR))
    if len(times) == RUNS_PER_VISITOR and times[0] > now - WINDOW_SECONDS:
        return True
    times.append(now)
    return False


@contextmanager
def run_slot(visitor: str) -> Iterator[bool]:
    """Yields False when this run must be refused."""
    global _active
    if _active >= RUNS_AT_ONCE or _over_limit(visitor):
        yield False
        return
    _active += 1
    try:
        yield True
    finally:
        _active -= 1
