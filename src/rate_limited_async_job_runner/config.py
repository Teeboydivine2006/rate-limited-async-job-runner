from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class RunnerConfig:

    max_concurrency: int = 5
    requests_per_second: float = 5.0
    max_retries: int = 3
    timeout_seconds: float = 10.0

    base_backoff_seconds: float = 1.0
    max_backoff_seconds: float = 30.0

    def __post_init__(self) -> None:

        if self.max_concurrency < 0:
            raise ValueError("max_concurrency must be non-negative")

        if self.requests_per_second < 0:
            raise ValueError("requests_per_second must be non-negative")

        if self.max_retries < 0:
            raise ValueError("max_retries must be non-negative")

        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")

        if self.base_backoff_seconds < 0:
            raise ValueError("base_backoff_seconds must be positive")

        if self.max_backoff_seconds < self.base_backoff_seconds:
            raise ValueError("max_backoff_seconds must be greater than or equal to base_backoff_seconds")