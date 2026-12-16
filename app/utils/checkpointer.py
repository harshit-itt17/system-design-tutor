"""LangGraph persistence on the app's Postgres: the checkpointer holds each live session thread."""

from dataclasses import dataclass

from langgraph.checkpoint.postgres import PostgresSaver
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool
from sqlalchemy.engine import make_url

from app.constants.app import DB_POOL_MAX_CONNECTIONS


@dataclass
class GraphPersistence:
    checkpointer: PostgresSaver
    pool: ConnectionPool

    def close(self) -> None:
        self.pool.close()


def build_graph_persistence(database_url: str, max_connections: int = DB_POOL_MAX_CONNECTIONS) -> GraphPersistence:
    pool = ConnectionPool(
        conninfo=to_libpq_url(database_url),
        max_size=max_connections,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        open=True,
    )
    checkpointer = PostgresSaver(pool)  # type: ignore[arg-type]
    checkpointer.setup()
    return GraphPersistence(checkpointer=checkpointer, pool=pool)


def to_libpq_url(database_url: str) -> str:
    """SQLAlchemy's `postgresql+psycopg://` URL as plain libpq `postgresql://`."""
    return make_url(database_url).set(drivername="postgresql").render_as_string(hide_password=False)
