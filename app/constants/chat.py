"""Open-ended chat: conversation titles, how much history each reply sees, and reply size."""

NEW_CONVERSATION_TITLE = "New chat"
TITLE_MAX_CHARS = 60
HISTORY_MESSAGES = 12
"""Messages of earlier context sent with each new message (6 exchanges)."""
PASSAGES_PER_REPLY = 4
REPLY_MAX_TOKENS = 1500
"""Generous: reasoning models spend part of the budget before they write the answer."""
CONVERSATIONS_LIST_LIMIT = 50
CHAT_USES_TOOLS = True
"""The chat agent decides when to search the books or check the learner's progress
(LangGraph tool loop). False, offline mode, or a failing tool call: always retrieve first, then answer."""
TOOL_LOOP_MAX_STEPS = 10
"""LangGraph steps one chat answer may take (each tool round is two: the model's call, then the tools)."""
SEARCH_TOOL_PASSAGES = 4
"""Passages one search_books tool call returns."""
