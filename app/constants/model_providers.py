"""LLM and embedding call behaviour, and each provider's fixed endpoint and default model.

The provider, model override and keys are per-deployment and live in .env (LLM_PROVIDER, LLM_MODEL, ...).
"""

LLM_TEMPERATURE = 0.2
LLM_TIMEOUT_SECONDS = 60.0
LLM_MAX_RETRIES = 3

GROQ_DEFAULT_MODEL = "openai/gpt-oss-120b"
GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
GEMINI_DEFAULT_MODEL = "gemini-3.8-flash"
BEDROCK_DEFAULT_MODEL = "amazon.nova-lite-v1:0"
OPENAI_COMPATIBLE_DEFAULT_MODEL = "llama3.1:8b"

FASTEMBED_DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"
GEMINI_DEFAULT_EMBEDDING_MODEL = "gemini-embedding-001"
BEDROCK_DEFAULT_EMBEDDING_MODEL = "amazon.titan-embed-text-v2:0"
OPENAI_COMPATIBLE_DEFAULT_EMBEDDING_MODEL = "nomic-embed-text"

EMBEDDING_BATCH_SIZE = 64
"""Texts sent per request to an OpenAI-compatible embeddings endpoint."""
OPENAI_COMPATIBLE_PLACEHOLDER_API_KEY = "not-needed"
"""Local servers (Ollama, vLLM) ignore the key, but the OpenAI client requires a non-empty one."""
HASHING_EMBEDDING_DIMENSIONS = 384
"""Vector size of the hashing embeddings used by tests and air-gapped demos."""
