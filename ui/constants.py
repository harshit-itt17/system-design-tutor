"""Numbers the UI needs before it asks the API. The UI talks to the backend only over HTTP, so these mirror the
backend's named settings (named in each comment) and must be changed together with them."""

MASTERY_THRESHOLD = 0.8
"""app/constants/tutoring.py MASTERY_THRESHOLD: where the Progress chart draws the "mastered" line."""

DEFAULT_TURN_BUDGET = 30
"""app/constants/tutoring.py SESSION_TURN_BUDGET."""
MIN_TURN_BUDGET_CHOICE = 6
MAX_TURN_BUDGET_CHOICE = 60
"""The session-length slider's range; it must stay within MIN_TURN_BUDGET and MAX_TURN_BUDGET (4 to 200)."""

DISPLAY_NAME_MAX_CHARS = 80
USERNAME_MAX_CHARS = 64
PASSWORD_MIN_CHARS = 8
"""app/constants/auth.py: the same limits the API validates at registration."""

CHAT_PANEL_HEIGHT_PX = 480
"""Fallback height of the Chat page's scrolling panels; the theme stretches them to the window height."""

DEFAULT_QUESTIONS_PER_REQUEST = 3
MAX_QUESTIONS_PER_REQUEST = 5
"""app/constants/curriculum.py QUESTIONS_PER_GENERATION and MAX_QUESTIONS_PER_ADMIN_REQUEST."""
