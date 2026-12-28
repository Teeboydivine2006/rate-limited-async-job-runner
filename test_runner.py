import asyncio

from rate_limited_async_job_runner.config import RunnerConfig
from rate_limited_async_job_runner.models import Job, PermanentJobError
from rate_limited_async_job_runner.runner import JobRunner

attempt_counters: dict[str, int] = {}


async def always_succeeds(job_id: str) -> str:
    return f"{job_id} done immediately"


async def fails_twice_then_succeeds(job_id: str) -> str:
    attempt_counters[job_id] = attempt_counters.get(job_id, 0) + 1
    if attempt_counters[job_id] < 3:
        raise ConnectionError(f"{job_id} simulated transient failure (attempt {attempt_counters[job_id]})")
    return f"{job_id} succeeded on attempt {attempt_counters[job_id]}"


async def always_fails(job_id: str) -> str:
    attempt_counters[job_id] = attempt_counters.get(job_id, 0) + 1
    raise ValueError(f"{job_id} simulated permanent-ish failure (attempt {attempt_counters[job_id]})")


async def always_times_out(job_id: str) -> str:
    await asyncio.sleep(5)  # longer than the per-job timeout we'll set below
    return f"{job_id} should never get here"


async def raises_permanent_error(job_id: str) -> str:
    attempt_counters[job_id] = attempt_counters.get(job_id, 0) + 1
    raise PermanentJobError(f"{job_id} is not retryable (attempt {attempt_counters[job_id]})")


async def main() -> None:
    config = RunnerConfig(
        max_concurrency=3,
        requests_per_second=5.0,
        base_backoff_seconds=0.2,   # short, so the test runs fast
        max_backoff_seconds=1.0,
        max_retries=3,
        timeout_seconds=10.0,
    )

    jobs = [
        Job(job_id="job-success", func=always_succeeds, args=("job-success",)),
        Job(job_id="job-recovers", func=fails_twice_then_succeeds, args=("job-recovers",)),
        Job(job_id="job-exhausts-retries", func=always_fails, args=("job-exhausts-retries",), max_retries=2),
        Job(job_id="job-times-out", func=always_times_out, args=("job-times-out",), timeout_seconds=0.5, max_retries=1),
        Job(job_id="job-permanent", func=raises_permanent_error, args=("job-permanent",)),
    ]

    runner = JobRunner(config)
    results = await runner.run(jobs)

    print("\n--- FINAL RESULTS ---")
    for r in results:
        print(f"{r.job_id:22s} status={r.status.value:10s} attempts={r.attempts} "
              f"output={r.output!r} error={r.error_message!r} elapsed={r.elapsed_time}")


if __name__ == "__main__":
    asyncio.run(main())
