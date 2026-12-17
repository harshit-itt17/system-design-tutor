"""Builds the production container from settings (real providers, Postgres persistence, background workers)."""

from app.config.settings import Settings
from app.core.background import BackgroundQueue
from app.core.container import Container, build_container
from app.core.database import Database
from app.model_factory.embeddings.factory import build_embedding_model
from app.model_factory.llm.factory import build_llm
from app.services.tracing import configure_tracing
from app.utils.checkpointer import GraphPersistence, build_graph_persistence


def bootstrap(settings: Settings) -> tuple[Container, GraphPersistence]:
    configure_tracing(settings)
    persistence = build_graph_persistence(settings.database_url)
    container = build_container(
        settings=settings,
        database=Database(settings.database_url),
        llm=build_llm(settings),
        embedding_model=build_embedding_model(settings),
        checkpointer=persistence.checkpointer,
        book_queue=BackgroundQueue("book-ingestion"),
        question_queue=BackgroundQueue("question-generation"),
    )
    return container, persistence
