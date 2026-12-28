import asyncio
from rate_limited_async_job_runner.config import RunnerConfig
from rate_limited_async_job_runner.models import Job, PermanentJobError
from rate_limited_async_job_runner.runner import JobRunner


async def healthy_job(job_id: str) -> str:
    await asyncio.sleep(0.1)
    return f"{job_id} ok"


async def flaky_job(attempts_map: dict[str, int], job_id: str, fail_times: int) -> str:
    attempts_map[job_id] = attempts_map.get(job_id, 0) + 1
    if attempts_map[job_id] <= fail_times:
        raise ConnectionError(f"Transient failure #{attempts_map[job_id]}")
    return f"{job_id} recovered on attempt {attempts_map[job_id]}"


async def slow_job() -> str:
    await asyncio.sleep(5.0)  # will trigger timeout
    return "should never reach here"


async def bad_job() -> str:
    raise PermanentJobError("Invalid payload (400)")


async def main() -> None:
    config = RunnerConfig(
        max_concurrency=3,
        requests_per_second=4.0,
        max_retries=2,
        base_backoff_seconds=0.2,
        max_backoff_seconds=1.0,
        timeout_seconds=0.5,
    )
    runner = JobRunner(config)
    seen: dict[str, int] = {}

    jobs = [
        Job(job_id="ok-1", func=healthy_job, args=("ok-1",)),
        Job(job_id="flaky-1", func=flaky_job, args=(seen, "flaky-1", 2)),   # succeeds on try 3
        Job(job_id="bad-1", func=bad_job),                                  # fails fast (1 attempt)
        Job(job_id="slow-1", func=slow_job),                                # times out & exhausts retries
        Job(job_id="ok-2", func=healthy_job, args=("ok-2",)),
        Job(job_id="custom-timeout", func=slow_job, timeout_seconds=0.2, max_retries=0),
    ]

    results = await runner.run(jobs)
    print("\n--- RESULTS ---")
    for r in results:
        print(r)


if __name__ == "__main__":
    asyncio.run(main())