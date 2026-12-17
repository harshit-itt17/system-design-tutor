"""Slows down password guessing: too many failures for one username locks it briefly."""

import threading
import time
from collections import defaultdict, deque

from app.constants.auth import LOGIN_FAILURE_WINDOW_SECONDS, LOGIN_MAX_FAILURES


class LoginThrottle:
    def __init__(
        self, max_failures: int = LOGIN_MAX_FAILURES, window_seconds: float = LOGIN_FAILURE_WINDOW_SECONDS
    ) -> None:
        self._max_failures = max_failures
        self._window_seconds = window_seconds
        self._failures: defaultdict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def is_locked(self, username: str) -> bool:
        with self._lock:
            return len(self._recent(username)) >= self._max_failures

    def record_failure(self, username: str) -> None:
        with self._lock:
            self._failures[username.lower()].append(time.monotonic())

    def reset(self, username: str) -> None:
        with self._lock:
            self._failures.pop(username.lower(), None)

    def _recent(self, username: str) -> deque[float]:
        failures = self._failures[username.lower()]
        cutoff = time.monotonic() - self._window_seconds
        while failures and failures[0] < cutoff:
            failures.popleft()
        return failures
