from collections import defaultdict, deque
import math
import time


class SlidingWindowRateLimiter:
    """In-memory per-user sliding window rate limiter (requests per 60s)."""

    def __init__(self, max_requests: int = 10, window_seconds: int = 60) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._events: dict[int, deque[float]] = defaultdict(deque)

    def check(self, employee_id: int, now: float | None = None) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        current = now if now is not None else time.monotonic()
        cutoff = current - self._window_seconds
        timestamps = self._events[employee_id]

        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()

        if len(timestamps) >= self._max_requests:
            retry_after = max(1, math.ceil(timestamps[0] + self._window_seconds - current))
            return False, retry_after

        timestamps.append(current)
        return True, 0

    def reset(self) -> None:
        """Clear all tracked rate-limit timestamps."""
        self._events.clear()
