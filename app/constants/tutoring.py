"""Tutoring policy and the vocabulary of a session."""

from enum import StrEnum

MASTERY_THRESHOLD = 0.8
"""Mastery probability at which a concept counts as learned."""
SESSION_TURN_BUDGET = 30
"""Default number of turns (lessons + questions) in a session."""
MIN_TURN_BUDGET = 4
MAX_TURN_BUDGET = 200
"""Limits on the turn budget a learner may choose when starting a session."""
MAX_QUESTIONS_PER_CONCEPT = 6
"""Questions on one topic per session before the Planner moves on (and comes back next session)."""
MAX_LESSONS_PER_CONCEPT = 3
RETEACH_AFTER_WRONG = 2
"""Wrong answers in a row on a topic, after a lesson, before it is taught again."""
PROBE_SKIP_CONFIDENCE = 0.95
"""A wrong answer is also evidence against the topic's prerequisites, so one is probed unless its mastery is at least
this: more than merely mastered (two lucky answers get past MASTERY_THRESHOLD)."""
OPTIONS_PER_QUESTION = 4


class TeachingStyle(StrEnum):
    EXAMPLE_FIRST = "example_first"
    THEORY_FIRST = "theory_first"


class PlannerAction(StrEnum):
    TEACH = "teach"
    PRACTISE = "practise"
    FINISH = "finish"


class MessageKind(StrEnum):
    """What a transcript entry is, so the UI can render each one differently."""

    LESSON = "lesson"
    QUESTION = "question"
    FEEDBACK = "feedback"
    DIAGNOSIS = "diagnosis"
    PLAN = "plan"
    CHAT = "chat"


RECENT_TRANSCRIPT_ENTRIES = 8
"""Latest transcript entries the Content agent sees when answering a chat message mid-session."""
TRANSCRIPT_ENTRY_PROMPT_CHARS = 400
OFFLINE_EXCERPT_MAX_CHARS = 600
"""Length of the source excerpt used as a lesson or reply when the LLM is unavailable."""
OFFLINE_LESSON_EXCERPTS = 3
"""Passages quoted in a lesson built without the LLM."""
SESSIONS_LIST_LIMIT = 50
GROUNDED_PARAGRAPH_MIN_CHARS = 80
"""Paragraphs at least this long must cite a provided passage for a lesson to count as grounded."""
SELF_CHECK_LABEL = "Check yourself:"
"""Starts the question that closes every lesson; it tests the learner, so it needs no citation."""
SESSION_CHAT_PASSAGES = 3
"""Passages retrieved to answer a learner's chat message during a session."""
GRAPH_RECURSION_LIMIT = 100
"""Most graph steps one learner action may take before LangGraph stops it (guards against routing loops)."""
GRAPH_STEP_TIMEOUT_SECONDS = 300.0
"""Longest one graph step may run (a step can make a few LLM calls, each with its own timeout and retries)."""
GRAPH_DB_RETRY_ATTEMPTS = 3
"""A graph step that hits a transient database error (a dropped connection) is retried this many times."""
PATH_ENTRY_MAX_CHARS = 200
"""Length of each Planner/Diagnoser decision kept in a session's path for review."""
