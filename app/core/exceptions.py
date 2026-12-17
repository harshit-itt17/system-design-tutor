"""Domain errors. Routes map these to HTTP status codes; nothing else leaks to clients."""


class TutorError(Exception):
    """Base class for expected, user-facing failures."""


class NotFoundError(TutorError):
    """A requested record does not exist."""


class ValidationError(TutorError):
    """A request broke a rule (cycle, duplicate, bad input...)."""


class ConfigurationError(TutorError):
    """Settings are missing or inconsistent (e.g. no API key for the chosen provider)."""


class StepTimeoutError(TutorError):
    """A step of the tutoring graph ran past its time limit; the session is unchanged and can be retried."""


class ConflictError(TutorError):
    """The request clashes with what is stored (a duplicate book, a full library)."""
