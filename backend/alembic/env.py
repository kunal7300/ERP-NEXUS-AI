from sqlalchemy import create_engine

from alembic import context
from app.core.config import Settings
from app.models import Base


def migrate(connection):
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


provided = context.config.attributes.get("connection")
if provided is not None:
    migrate(provided)
else:
    engine = create_engine(Settings().database_url)
    with engine.begin() as connection:
        migrate(connection)
    engine.dispose()
