from app.core.rate_limit import AttemptLimiter


class FakeClock:
    def __init__(self):
        self.value = 1000.0

    def now(self) -> float:
        return self.value

    def advance(self, seconds: float) -> None:
        self.value += seconds


def test_limiter_locks_after_five_failures_for_fifteen_minutes():
    clock = FakeClock()
    limiter = AttemptLimiter(
        max_failures=5,
        window_seconds=900,
        clock=clock.now,
    )

    for _ in range(5):
        limiter.record_failure("w1:e1:1.2.3.4")

    assert not limiter.allow("w1:e1:1.2.3.4")
    assert limiter.allow("w1:e2:1.2.3.4")
    clock.advance(901)
    assert limiter.allow("w1:e1:1.2.3.4")


def test_success_clear_removes_accumulated_failures():
    clock = FakeClock()
    limiter = AttemptLimiter(max_failures=5, window_seconds=900, clock=clock.now)
    for _ in range(4):
        limiter.record_failure("key")
    limiter.clear("key")
    limiter.record_failure("key")
    assert limiter.allow("key")
