from collections.abc import Callable
from threading import RLock
import time


class AttemptLimiter:
    def __init__(
        self,
        *,
        max_failures: int = 5,
        window_seconds: int = 900,
        clock: Callable[[], float] = time.time,
    ):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.clock = clock
        self._failures: dict[str, list[float]] = {}
        self._locked_until: dict[str, float] = {}
        self._lock = RLock()

    def _prune(self, key: str, now: float) -> None:
        cutoff = now - self.window_seconds
        failures = self._failures.get(key)
        if failures is not None:
            remaining = [stamp for stamp in failures if stamp >= cutoff]
            if remaining:
                self._failures[key] = remaining
            else:
                self._failures.pop(key, None)
        locked_until = self._locked_until.get(key)
        if locked_until is not None and locked_until <= now:
            self._locked_until.pop(key, None)

    def allow(self, key: str) -> bool:
        with self._lock:
            now = self.clock()
            self._prune(key, now)
            return key not in self._locked_until

    def record_failure(self, key: str) -> None:
        with self._lock:
            now = self.clock()
            self._prune(key, now)
            failures = self._failures.setdefault(key, [])
            failures.append(now)
            if len(failures) >= self.max_failures:
                self._locked_until[key] = now + self.window_seconds
                failures.clear()

    def clear(self, key: str) -> None:
        with self._lock:
            self._failures.pop(key, None)
            self._locked_until.pop(key, None)

    def reset(self) -> None:
        with self._lock:
            self._failures.clear()
            self._locked_until.clear()


_attempt_limiter = AttemptLimiter()
_registration_limiter = AttemptLimiter(max_failures=20, window_seconds=900)


def get_attempt_limiter() -> AttemptLimiter:
    return _attempt_limiter


def get_registration_limiter() -> AttemptLimiter:
    return _registration_limiter
