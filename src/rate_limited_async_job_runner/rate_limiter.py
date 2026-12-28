import time
import asyncio

class RateLimiter:
    """A simple rate limiter that allows a certain number of operations per second."""

    def __init__(self, rate_limit_per_second: float, burst: float | None = None):

        if rate_limit_per_second <= 0:
            raise ValueError(f"rate_limit_per_second must be positive, you gave me a {rate_limit_per_second}")


        if burst is not None :
            if burst < 1:
                raise ValueError(f"burst must be at least 1, you gave me a {burst}")
            max_capacity = burst
        else:
            max_capacity = max(1, rate_limit_per_second) 


        self._rate = float(rate_limit_per_second)
        self._capacity = float(max_capacity)

        self._tokens = self._capacity
        self._last_check = time.monotonic()
        self._lock = asyncio.Lock()

    def _refill_tokens(self) -> None:

        now = time.monotonic()

        time_elapsed = now - self._last_check
        if time_elapsed > 0:
            refill_amount = time_elapsed * self._rate
            self._tokens = min(self._capacity, self._tokens + refill_amount)
            self._last_check = now

    async def acquire(self) -> None:
        while True:
            async with self._lock:
                self._refill_tokens()

                if self._tokens >= 1:
                    self._tokens -= 1
                    return

                #calculate the time to wait until the next token is available
                deficit = 1.0 - self._tokens
                wait_time = deficit / self._rate

            #sleep outside the lock to allow other coroutines to run
            await asyncio.sleep(wait_time)
