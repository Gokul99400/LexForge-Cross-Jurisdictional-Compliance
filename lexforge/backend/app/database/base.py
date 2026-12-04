from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import event, text


class Base(DeclarativeBase):
    """Shared SQLAlchemy declarative base for LexForge models."""
    pass


@event.listens_for(Base.metadata, "before_create")
def ensure_pgvector_extension(metadata, connection, **kwargs) -> None:
    if connection.dialect.name == "postgresql":
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
