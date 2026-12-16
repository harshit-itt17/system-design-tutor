"""How many output tokens each kind of LLM call may use.

Reasoning models (e.g. gpt-oss on Groq) spend part of the budget thinking before they write, so budgets that
are too tight cut answers off mid-sentence.
"""

DEFAULT_MAX_TOKENS = 1500
LESSON_MAX_TOKENS = 900
SESSION_CHAT_MAX_TOKENS = 600
STRUCTURED_OUTPUT_ATTEMPTS = 2
"""Asks again once when a structured reply does not validate against its schema."""
QUERY_REWRITE_MAX_TOKENS = 300
"""Rewriting a chat follow-up into a standalone search query: one short line (reasoning models think first)."""
