# Rate-Limited Async Job Runner

An `asyncio` task runner for processing a batch of jobs (e.g. batch LLM or API calls) with concurrency limits, request-rate limiting, automatic retries with exponential backoff and jitter, per-job timeouts, and structured JSON logging.

No third-party dependencies — built entirely on Python's standard library (`asyncio`, `logging`, `dataclasses`).

## Features

- **Concurrency limiting** — cap how many jobs run at the same time, via an `asyncio.Semaphore`.
- **Rate limiting** — independently cap how many jobs can *start* per second, via a token-bucket `RateLimiter`, so you don't burst past an API's rate limit even if your concurrency cap would otherwise allow it.
- **Retries with exponential backoff + jitter** — a failed job is retried with a growing delay (`base_backoff * 2^attempt`, capped at a configurable maximum), with jitter added to avoid synchronized retry storms across many jobs.
- **Per-job timeouts** — each attempt is wrapped in `asyncio.timeout()`; a job that hangs is cancelled and treated as a retryable failure.
- **Per-job overrides** — any individual `Job` can override the runner's default `max_retries` and `timeout_seconds`.
- **Permanent vs. retryable failures** — raise `PermanentJobError` from inside your job function to signal "don't retry this one," skipping the backoff loop entirely.
- **Structured JSON logging** — every lifecycle event (`job_started`, `job_retrying`, `job_completed`, `job_failed`, `job_failed_permanent`) is logged as a single JSON line, with consistent fields (`job_id`, `attempt`, `backoff_seconds`, `elapsed_time`, etc.) for easy ingestion by log tooling.
- **Fault isolation** — one job exhausting its retries and failing does **not** cancel or disrupt any other job running concurrently alongside it.

## Requirements

- Python 3.11+ (uses `asyncio.TaskGroup` and `asyncio.timeout()`, both introduced in 3.11)
- [uv](https://docs.astral.sh/uv/) for dependency management (optional — this project has no external dependencies, so plain `pip`/`venv` works too)

## Project structure

```
rate-limited-async-job-runner/
├── src/
│   └── rate_limited_async_job_runner/
│       ├── __init__.py
│       ├── config.py          # RunnerConfig: concurrency, rate limit, retry/backoff/timeout settings
│       ├── models.py          # JobStatus, Job, JobResult, JobExecutionContext, exception hierarchy
│       ├── rate_limiter.py    # Token-bucket RateLimiter
│       ├── logging_setup.py   # JSON-lines structured logging
│       ├── retry.py           # retry_job(): per-attempt timeout + exponential backoff + jitter
│       └── runner.py          # JobRunner: ties everything together via asyncio.TaskGroup
├── pyproject.toml
└── README.md
```

## Installation

```bash
git clone https://github.com/Teeboydivine2006/rate-limited-async-job-runner.git
cd rate-limited-async-job-runner
uv sync
```

## Quick start

```python
import asyncio

from rate_limited_async_job_runner.config import RunnerConfig
from rate_limited_async_job_runner.models import Job, PermanentJobError
from rate_limited_async_job_runner.runner import JobRunner


async def call_api(payload: str) -> str:
    # Replace with your actual API/LLM call.
    # Raise PermanentJobError for errors that should never be retried
    # (e.g. a 400 Bad Request). Any other exception is treated as retryable.
    return f"processed: {payload}"


async def main() -> None:
    config = RunnerConfig(
        max_concurrency=5,
        rate_limit_per_second=5.0,
        max_retries=3,
        base_backoff_seconds=1.0,
        max_backoff_seconds=30.0,
        timeout_seconds=10.0,
    )

    jobs = [
        Job(job_id=f"job-{i}", func=call_api, args=(f"payload-{i}",))
        for i in range(20)
    ]

    runner = JobRunner(config)
    results = await runner.run(jobs)

    for result in results:
        print(result.job_id, result.status.value, result.attempts, result.output or result.error_message)


if __name__ == "__main__":
    asyncio.run(main())
```

## Configuration reference (`RunnerConfig`)

| Field | Default | Meaning |
|---|---|---|
| `max_concurrency` | `10` | Maximum number of jobs running at the same time. |
| `rate_limit_per_second` | `5.0` | Maximum number of jobs *started* per second, independent of concurrency. |
| `max_retries` | `3` | Retry attempts after the first try (total attempts = `max_retries + 1`). Overridable per-job. |
| `base_backoff_seconds` | `1.0` | Initial backoff delay after the first failure. |
| `max_backoff_seconds` | `30.0` | Upper bound the exponential backoff delay is capped at. |
| `timeout_seconds` | `10.0` | Max time allowed per attempt before it's cancelled as a timeout. Overridable per-job. |

## Job lifecycle (`JobStatus`)

`PENDING` → `RUNNING` → (`RETRYING` → `RUNNING`)\* → `SUCCESSFUL` or `FAILED`

## Error handling

- Raise `PermanentJobError` (from `rate_limited_async_job_runner.models`) inside your job function for any error that will never succeed on retry (e.g. invalid input, auth failure). The runner fails that job immediately, with no retries.
- Any other exception — including a plain `TimeoutError` from an attempt that ran too long — is treated as retryable and goes through the normal backoff cycle.

## Structured logs

Every log line is a single JSON object on stdout, for example:

```json
{"timestamp": "2026-12-28T11:10:30.113541+00:00", "level": "WARNING", "logger": "job_runner", "message": "Job failed; retrying after backoff", "event": "job_retrying", "job_id": "job-recovers", "attempt": 1, "error": "ConnectionError: simulated transient failure", "backoff_seconds": 0.2156}
```

Events emitted: `job_started`, `job_retrying`, `job_completed`, `job_failed`, `job_failed_permanent`.

## Testing it yourself

A quick way to see every code path exercised at once — a job that succeeds immediately, one that fails twice then recovers, one that exhausts all its retries, one that times out, and one that raises a permanent error:

```bash
uv run python test_runner.py
```

(See `test_runner.py` for the toy job functions used to simulate each scenario.)
