"""How passages are retrieved for lessons and chat.

query -> vector search + keyword search -> reciprocal rank fusion -> top k
"""

DEFAULT_PASSAGES = 4
CANDIDATES_PER_RETRIEVER = 12
"""Hits taken from each of vector and keyword search before fusion."""
RRF_K = 60
"""Reciprocal rank fusion constant: a hit at rank r scores 1 / (RRF_K + r)."""
EMBED_BATCH = 64
"""Passages embedded per database round trip when filling in missing vectors."""
CONTEXTUAL_VECTOR_SPACE_SUFFIX = "+ctx2"
"""Stored beside passage vectors: they embed "Book title · Section" + text. Bump it when that input changes, and
every passage is re-embedded on the next init_app / reindex."""
