"""Integration fixtures: a throwaway Postgres + pgvector database, created and seeded once per run.

Point TEST_DATABASE_URL at any Postgres with the pgvector extension available, e.g. the compose `db`:
    TEST_DATABASE_URL=postgresql+psycopg://tutor:tutor@127.0.0.1:5432/tutor_test pytest -m integration

Use 127.0.0.1, not localhost: on Windows localhost tries IPv6 first, which Docker does not listen on, and every
connection then waits about 30 seconds before falling back.
"""

import io
import os
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy.engine import make_url

from app.config.settings import Settings, get_settings
from app.constants.content import BookStatus
from app.core.background import InlineQueue
from app.core.container import Container, build_container
from app.core.database import Database, create_schema
from app.model_factory.embeddings.hashing_embedding import HashingEmbedding
from app.model_factory.llm.offline_llm import OfflineLlm
from app.services.content_service import ContentService
from app.services.curriculum_service import CurriculumService
from app.services.library_service import LibraryService
from app.services.seed_service import seed_curriculum

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://tutor:tutor@127.0.0.1:5432/tutor_test")

SAMPLE_BOOK_TITLE = "Sample system design notes"
SAMPLE_BOOK = """# Sample system design notes
## Performance vs scalability
A service is scalable if it results in increased performance in a manner proportional to resources added.
## Latency vs throughput
Latency is the time to perform some action or to produce some result. Throughput is the number of such actions
or results per unit of time. Generally, you should aim for maximal throughput with acceptable latency.
## Cache
Caching improves page load times and can reduce the load on your servers and databases. Putting a cache in front
of a database can help absorb uneven loads and spikes in traffic.
### Cache-aside
The application is responsible for reading and writing from storage. The cache does not interact with storage
directly. Look for entry in cache, resulting in a cache miss, load entry from the database, add entry to cache.
## Load balancer
Load balancers distribute incoming client requests to computing resources such as application servers and
databases. In each case, the load balancer returns the response from the computing resource to the client.
## Replication
Master-slave replication: the master serves reads and writes, replicating writes to one or more slaves.
Master-master replication: both masters serve reads and writes and coordinate with each other on writes.
"""


@pytest.fixture(scope="session")
def database_url(tmp_path_factory: pytest.TempPathFactory) -> Iterator[str]:
    url = make_url(TEST_DATABASE_URL)
    admin_dsn = url.set(drivername="postgresql", database="postgres").render_as_string(hide_password=False)
    try:
        with psycopg.connect(admin_dsn, autocommit=True, connect_timeout=3) as connection:
            connection.execute(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)')
            connection.execute(f'CREATE DATABASE "{url.database}"')
    except psycopg.OperationalError as error:
        pytest.skip(f"Postgres not reachable for integration tests: {error}")

    os.environ["DATABASE_URL"] = TEST_DATABASE_URL
    get_settings.cache_clear()
    database = Database(TEST_DATABASE_URL)
    create_schema(database)
    seed_curriculum(database)
    library = library_for(database, tmp_path_factory.mktemp("books"))
    library.submit_upload("sample-book.md", io.BytesIO(SAMPLE_BOOK.encode()), SAMPLE_BOOK_TITLE, uploaded_by=None)
    assert [book.status for book in library.list_books()] == [BookStatus.READY]  # the same checks as an upload
    database.dispose()
    yield TEST_DATABASE_URL
    get_settings.cache_clear()


def library_for(database: Database, books_dir: Path) -> LibraryService:
    """A library that processes uploads at once (no background worker), with test embeddings."""
    content = ContentService(database, HashingEmbedding(384))
    return LibraryService(database, content, CurriculumService(database), books_dir, InlineQueue())


@pytest.fixture
def settings(database_url: str, tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,  # type: ignore[call-arg]
        database_url=database_url,
        llm_provider="offline",
        embedding_provider="hashing",
        data_dir=str(tmp_path),
    )


@pytest.fixture
def container(settings: Settings) -> Iterator[Container]:
    """Offline LLM, hashing embeddings, in-memory LangGraph checkpointer, background work done inline."""
    database = Database(settings.database_url)
    built = build_container(
        settings=settings,
        database=database,
        llm=OfflineLlm(),
        embedding_model=HashingEmbedding(384),
        checkpointer=InMemorySaver(),
        book_queue=InlineQueue(),
        question_queue=InlineQueue(),
    )
    yield built
    database.dispose()
