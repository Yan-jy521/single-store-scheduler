import time


class SystemClock:
    def now(self) -> float:
        return time.time()


system_clock = SystemClock()
