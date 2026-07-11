"""Alembic environment — targets the app's SQLAlchemy metadata and DB URL.

The default embedded run uses Base.metadata.create_all at startup (see main.py), so
migrations are optional for local use. This env makes `alembic revision --autogenerate`
and `alembic upgrade head` work when running against Postgres in production.
"""
from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from backend.app.config import get_settings
from backend.app.db.session import Base
from backend.app.domain import models  # noqa: F401  (register tables on metadata)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Override the URL with the app's configured database.
config.set_main_option("sqlalchemy.url", get_settings().database_url)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
