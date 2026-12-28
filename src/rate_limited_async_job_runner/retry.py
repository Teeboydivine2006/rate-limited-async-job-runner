import asyncio
import logging
import random
from typing import Any

from .config import RunnerConfig
from .models import Job, PermanentJobError


async def retry_job(
    job: Job, config: RunnerConfig, logger: logging.Logger
) -> tuple[Any, int]:
    """Execute a job with per-attempt timeout, exponential backoff, and jitter.

    Returns:
        tuple[Any, int]: The job's output and the number of attempts made.

    Raises:
        PermanentJobError: Immediately if a non-retryable error occurs.
        Exception: Re-raises the final exception once all attempts are exhausted.
    """
    effective_max_retries = (
        job.max_retries if job.max_retries is not None else config.max_retries
    )
    effective_timeout = (
        job.timeout_seconds
        if job.timeout_seconds is not None
        else config.timeout_seconds
    )

    total_attempts = effective_max_retries + 1  # Including the initial attempt

    for attempt in range(1, total_attempts + 1):
        try:
            async with asyncio.timeout(effective_timeout):
                result = await job.func(*job.args, **job.kwargs)
                return result, attempt
        except PermanentJobError as e:
            e.attempts_made = attempt
            logger.error(
                "Job failed permanently",
                extra={
                    "event": "job_failed_permanent",
                    "job_id": job.job_id,
                    "attempt": attempt,
                    "error": f"{type(e).__name__}: {e}",
                },
            )
            raise
        except Exception as e:
            if attempt == total_attempts:
                logger.error(
                    "Job failed after exhausting retries",
                    extra={
                        "event": "job_failed",
                        "job_id": job.job_id,
                        "attempt": attempt,
                        "error": f"{type(e).__name__}: {e}",
                    },
                )
                e.attempts_made = attempt
                raise

            backoff_time = min(
                config.base_backoff_seconds * (2 ** (attempt - 1)),
                config.max_backoff_seconds,
            )
            jitter = random.uniform(0, backoff_time * 0.1)
            sleep_time = min(backoff_time + jitter, config.max_backoff_seconds)

            logger.warning(
                "Job failed; retrying after backoff",
                extra={
                    "event": "job_retrying",
                    "job_id": job.job_id,
                    "attempt": attempt,
                    "error": f"{type(e).__name__}: {e}",
                    "backoff_seconds": round(sleep_time, 4),
                },
            )
            await asyncio.sleep(sleep_time)

    raise RuntimeError(f"Job {job.job_id} exited retry loop unexpectedly")