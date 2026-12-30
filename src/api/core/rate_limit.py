"""Slows password guessing. In memory and per process, which matches the single-process deployment."""

import threading
import time


class FailedLoginLimiter:
    def __init__(self, max_failures=5, window_seconds=60, clock=time.monotonic):
        self.max_failures, self.window, self.clock = max_failures, window_seconds, clock
        self._failures = {}
        self._lock = threading.Lock()

    def _recent(self, key, now):
        recent = [t for t in self._failures.get(key, []) if now - t < self.window]
        if recent:
            self._failures[key] = recent
        else:
            self._failures.pop(key, None)
        return recent

    def retry_after(self, key):
        """Seconds to wait, or 0 if another attempt is allowed."""
        with self._lock:
            now = self.clock()
            recent = self._recent(key, now)
            return int(self.window - (now - recent[0])) + 1 if len(recent) >= self.max_failures else 0

    def record_failure(self, key):
        with self._lock:
            now = self.clock()
            if len(self._failures) > 10_000:        # bound memory if many addresses or emails are tried
                for old in list(self._failures):
                    self._recent(old, now)
            self._failures[key] = [*self._recent(key, now), now][-self.max_failures:]
