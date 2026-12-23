"""One-shot setup, safe to run on every start: create the schema, seed the curriculum, embed what's missing.

python -m scripts.init_app

Add study material afterwards: upload books on the Library page or run scripts.ingest_book.
"""

import argparse
import sys

from app.config.settings import get_settings
from app.core.database import Database, create_schema
from app.model_factory.embeddings.base import EmbeddingError
from app.model_factory.embeddings.factory import build_embedding_model
from app.services.content_service import ContentService
from app.services.seed_service import seed_curriculum
from app.utils.logger import configure_logging, get_logger

logger = get_logger("init_app")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    settings = get_settings()
    configure_logging(settings.log_level)

    database = Database(settings.database_url)
    create_schema(database)
    logger.info("Seed: %s", seed_curriculum(database))

    embedding_model = build_embedding_model(settings)
    content = ContentService(database, embedding_model)
    try:
        logger.info("Passages embedded with %s: %d", embedding_model.model_id, content.embed_pending())
    except EmbeddingError as error:
        logger.error("Embedding failed: %s", error)
        return 1
    database.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
