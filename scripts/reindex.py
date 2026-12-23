"""Re-embed passages after changing EMBEDDING_PROVIDER / EMBEDDING_MODEL.

    python -m scripts.reindex

Vectors are stored with the id of the model that made them, and search only compares vectors from
the current model, so the app keeps working (with fewer results) until this finishes.
"""

import sys

from app.config.settings import get_settings
from app.core.database import Database
from app.model_factory.embeddings.factory import build_embedding_model
from app.services.content_service import ContentService
from app.utils.logger import configure_logging, get_logger

logger = get_logger("reindex")


def main() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    database = Database(settings.database_url)
    embedding_model = build_embedding_model(settings)
    content = ContentService(database, embedding_model)
    logger.info("Re-embedding with %s", embedding_model.model_id)
    logger.info("Passages: %d", content.embed_pending())
    return 0


if __name__ == "__main__":
    sys.exit(main())
