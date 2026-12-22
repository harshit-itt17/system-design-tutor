import threading

from app.core.background import BackgroundQueue, InlineQueue

_WAIT_SECONDS = 5


def test_queue_runs_in_order() -> None:
    queue = BackgroundQueue("test")
    ran: list[str] = []
    done = threading.Event()
    queue.submit("a", lambda: ran.append(threading.current_thread().name))
    queue.submit("b", lambda: (ran.append("b"), done.set()))
    assert done.wait(_WAIT_SECONDS)
    queue.shutdown()
    assert ran[0].startswith("test") and ran[1] == "b"


def test_duplicate_key_queued_once() -> None:
    queue = BackgroundQueue("test")
    release, done = threading.Event(), threading.Event()
    ran: list[str] = []
    queue.submit("blocker", release.wait)  # occupies the single worker
    assert queue.submit("topic-1", lambda: ran.append("first"))
    assert not queue.submit("topic-1", lambda: ran.append("second"))
    queue.submit("last", done.set)
    release.set()
    assert done.wait(_WAIT_SECONDS)
    queue.shutdown()
    assert ran == ["first"]


def test_running_key_ignored() -> None:
    queue = BackgroundQueue("test")
    started, release = threading.Event(), threading.Event()
    runs: list[str] = []

    def job() -> None:
        runs.append("run")
        started.set()
        release.wait(_WAIT_SECONDS)

    assert queue.submit("book-1", job)
    assert started.wait(_WAIT_SECONDS)
    assert not queue.submit("book-1", job)  # still running: not queued to run again
    release.set()
    queue.shutdown()
    assert runs == ["run"]


def test_failed_job_does_not_block() -> None:
    queue = BackgroundQueue("test")
    done = threading.Event()
    queue.submit("broken", lambda: 1 / 0)
    queue.submit("fine", done.set)
    assert done.wait(_WAIT_SECONDS)
    queue.shutdown()


def test_shutdown_drops_pending() -> None:
    """Waiting book jobs are re-queued from their database status at start-up, so dropping them is safe."""
    queue = BackgroundQueue("test")
    release = threading.Event()
    ran: list[str] = []
    queue.submit("blocker", release.wait)
    queue.submit("waiting", lambda: ran.append("waiting"))
    threading.Timer(0.2, release.set).start()
    queue.shutdown()
    assert ran == []


def test_inline_queue_runs_now() -> None:
    ran: list[str] = []
    assert InlineQueue().submit("x", lambda: ran.append("x"))
    assert ran == ["x"]
