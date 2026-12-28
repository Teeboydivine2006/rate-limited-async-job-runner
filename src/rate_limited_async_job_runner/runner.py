import asyncio
import logging
import time

from .config import RunnerConfig
from .logging_setup import setup_logging
from .models import Job, JobResult, JobStatus
from .rate_limiter import RateLimiter
from .retry import retry_job


class JobRunner:
    def __init__(self, config: RunnerConfig, logger: logging.Logger | None = None) -> None:
        self._config = config
        self._logger = logger if logger is not None else setup_logging()
        self._semaphore = asyncio.Semaphore(config.max_concurrency)
        self._rate_limiter = RateLimiter(config.requests_per_second)

    async def run(self, jobs: list[Job]) -> list[JobResult]:
        """Run a list of jobs concurrently with rate limiting and retry logic.

        Returns:
            list[JobResult]: List of JobResult instances representing the outcome of each job.
        """
        #creates an empty list to hold the asyncio tasks for each job
        tasks: list[asyncio.Task[JobResult]] = []
        #uses an asyncio TaskGroup to manage the concurrent execution of jobs
        async with asyncio.TaskGroup() as tg:
            for job in jobs:
                tasks.append(
                    tg.create_task(self._run_job(job))
                )
        #waits for all tasks to complete and collects their results into a list of JobResult instances
        return [task.result() for task in tasks]

    #this code takes care of running a single job with retry logic and rate limiting. It uses a semaphore to limit the number of concurrent jobs and a rate limiter to control the rate at which jobs are executed. It also logs the start and completion of each job, along with any errors that occur during execution.
    async def _run_job(self, job: Job) -> JobResult:
        """Run a single job with retry logic and rate limiting.

        Returns:
            JobResult: The result of the job execution.
        """
        async with self._semaphore:
            await self._rate_limiter.acquire()

            start_time = time.monotonic()
            self._logger.info(
                "Starting job execution",
                extra={
                    "event": "job_started",
                    "job_id": job.job_id,
                },
            )
            try:
                output, attempts = await retry_job(job, self._config, self._logger)
                used_time = time.monotonic() - start_time
                self._logger.info(
                    "Job completed successfully",
                    extra={
                        "event": "job_completed",
                        "job_id": job.job_id,
                        "attempts": attempts,
                        "elapsed_time": round(used_time, 4),
                    },
                )
                return JobResult(
                    job_id=job.job_id,
                    status=JobStatus.SUCCESSFUL,
                    attempts=attempts,
                    output=output,
                    elapsed_time=round(used_time, 4),
                )
            except Exception as e:
                used_time = time.monotonic() - start_time
                attempts = getattr(e, "attempts_made", 0)
                return JobResult(
                    job_id=job.job_id,
                    status=JobStatus.FAILED,
                    attempts=attempts,
                    error_message=f"{type(e).__name__}: {e}",
                    elapsed_time=round(used_time, 4),
                )