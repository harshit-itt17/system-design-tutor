"""Work that must not hold up a request: processing an uploaded book, generating questions.

The queue runs jobs one at a time on a worker thread inside the API process. It is deliberately not a source of
truth: whatever a job needs to survive a restart (a book's status) is stored in Postgres, and the owner re-submits
unfinished jobs at start-up.
"""

import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Protocol

from app.utils.logger import get_logger

logger = get_logger(__name__)


class TaskQueue(Protocol):
    def submit(self, key: str, job: Callable[[], object]) -> bool:
        """Run `job` later. Returns False (and does nothing) if a job with the same key is already waiting."""
        ...

    def shutdown(self) -> None: ...


class BackgroundQueue:
    def __init__(self, name: str) -> None:
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix=name)
        self._waiting: set[str] = set()
        self._lock = threading.Lock()

    def submit(self, key: str, job: Callable[[], object]) -> bool:
        with self._lock:
            if key in self._waiting:
                return False
            self._waiting.add(key)
        self._executor.submit(self._run, key, job)
        return True

    def _run(self, key: str, job: Callable[[], object]) -> None:
        try:
            job()
        except Exception:  # noqa: BLE001 - one failed job must not stop the worker
            logger.exception("Background job %s failed", key)
        finally:
            # Released only when the job ends: a resubmit while it runs is ignored, not queued to run again.
            with self._lock:
                self._waiting.discard(key)

    def shutdown(self) -> None:
        """Finish the running job, drop the waiting ones (they are re-submitted from the database at start-up)."""
        self._executor.shutdown(wait=True, cancel_futures=True)


class InlineQueue:
    """Runs each job at once, in the caller's thread: for scripts and tests that want the result immediately."""

    def submit(self, key: str, job: Callable[[], object]) -> bool:
        job()
        return True

    def shutdown(self) -> None:
        """Nothing runs in the background."""
