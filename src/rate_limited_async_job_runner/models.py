from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

class JobStatus(Enum):
    """this is the lifecycle of a job, from the perspective of the runner"""
    PENDING = "pending"
    RUNNING = "running"
    RETRYING = "retrying"
    SUCCESSFUL = "successful"
    FAILED = "failed"


class JobError(Exception):
    """Base class for job-related errors"""
    pass

class RetryableTimeoutError(JobError):
    """Indicates a timeout error that may succeed on retry"""
    pass

class PermanentJobError(JobError):
    """Indicates a permanent error that will not succeed on retry"""
    pass

#the class for the configuration of the runner, including rate limiting and retry settings
@dataclass(frozen=True, slots=True) 
class RunnerConfig:
    max_concurrency: int = 10
    rate_limit_per_second: float = 5.0
    base_backoff_seconds: float = 1.0
    max_backoff_seconds: float = 30.0
    max_retries: int = 3
    timeout_seconds: float = 10.0

    def __post_init__(self):

        if self.max_concurrency <= 0:
            raise ValueError("max_concurrency must be positive")
        if self.rate_limit_per_second <= 0:
            raise ValueError("rate_limit_per_second must be positive")
        if self.base_backoff_seconds < 0:
            raise ValueError("base_backoff_seconds must be non-negative")
        if self.max_backoff_seconds < 0:
            raise ValueError("max_backoff_seconds must be non-negative")
        if self.max_retries < 0:
            raise ValueError("max_retries must be non-negative")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")

        if self.max_backoff_seconds < self.base_backoff_seconds:
            raise ValueError("max_backoff_seconds must be greater than or equal to base_backoff_seconds")



@dataclass(frozen=True, slots=True)
class Job:
    """Represents a unit of work to be executed by the runner"""

    job_id: str
    func: Callable[..., Awaitable[Any]]
    args: tuple[Any, ...] = ()
    kwargs: dict[str, Any] = field(default_factory=dict)
    max_retries: int | None = None
    timeout_seconds: float | None = None

@dataclass(frozen=True, slots=True)
class JobResult:
    """Represents the result of a job execution"""
    job_id: str
    status: JobStatus
    attempts: int
    output: Any | None = None
    error_message: str | None = None
    elapsed_time: float | None = None

@dataclass(frozen=True, slots=True)
class JobExecutionContext:
    job: Job
    attempts: int = 0
    start_time: float | None = None
    end_time: float | None = None
    status: JobStatus = JobStatus.PENDING
    output: str | None = None
    error_message: str | None = None