"""How often, and how much at once, one caller may do something."""

import contextlib
import math
import time
from collections import deque
from collections.abc import AsyncIterator, Callable

import anyio

WINDOW_SECONDS = 60.0
_SWEEP_AT = 10_000


class RateLimiter:
    """A sliding window per caller, kept in this process only. Not thread-safe: use it from the event loop."""

    def __init__(
        self, limit: int, clock: Callable[[], float] = time.monotonic, *, window: float = WINDOW_SECONDS
    ) -> None:
        self.limit = limit
        self._window = window
        self._clock = clock
        self._calls: dict[str, deque[float]] = {}
        self._sweep_at = _SWEEP_AT

    def check(self, caller: str) -> int:
        """Count one call and return 0, or, over the limit, return the seconds to wait and count nothing."""
        now = self._clock()
        if len(self._calls) >= self._sweep_at and caller not in self._calls:
            self._calls = {c: times for c, times in self._calls.items() if now - times[-1] < self._window}
            # Not again before it has doubled, or a flood of new callers would make every call sweep.
            self._sweep_at = max(_SWEEP_AT, 2 * len(self._calls))
        times = self._calls.setdefault(caller, deque())
        while times and now - times[0] >= self._window:
            times.popleft()
        if len(times) >= self.limit:
            return max(1, math.ceil(times[0] + self._window - now))
        times.append(now)
        return 0


class TurnTaker:
    """Lets each caller do a few things at once; the rest wait their turn. Use it from the event loop."""

    def __init__(self, at_once: int) -> None:
        self._at_once = at_once
        self._callers: dict[str, tuple[anyio.Semaphore, list[None]]] = {}

    @contextlib.asynccontextmanager
    async def turn(self, caller: str) -> AsyncIterator[None]:
        semaphore, present = self._callers.setdefault(caller, (anyio.Semaphore(self._at_once), []))
        present.append(None)
        try:
            async with semaphore:
                yield
        finally:
            present.pop()
            if not present:
                del self._callers[caller]
