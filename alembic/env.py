"""Alembic migration çalışma ortamı.

- Bağlantı adresi öncelikle config.attributes['connection'] / sqlalchemy.url
  (test enjeksiyonu) veya DATABASE_URL ortam değişkeninden okunur.
- SQLAlchemy ORM metadata (app.db.Base.metadata) otomatik bağlıdır.
- Parolalar loglara yazılmaz.
"""
from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool

from app import models  # noqa: F401  (tüm tabloları Base.metadata içine yükle)
from app.config import resolve_database_url
from app.db import Base, create_db_engine, is_sqlite_url

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _get_target_url() -> str:
    """Test veya CLI'dan verilen URL'yi ya da ortam değişkenini güvenli biçimde çözümler."""
    explicit_url = (config.get_main_option("sqlalchemy.url") or "").strip()
    app_env = os.getenv("APP_ENV", "development")
    if explicit_url:
        return resolve_database_url(explicit_url, app_env=app_env)
    return resolve_database_url(os.getenv("DATABASE_URL"), app_env=app_env)


def run_migrations_offline() -> None:
    """Çevrimdışı (SQL üretimi) modunda migrasyon çalıştır."""
    url = _get_target_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
        render_as_batch=is_sqlite_url(url),
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Çevrimiçi (canlı veritabanı bağlantısı) modunda migrasyon çalıştır."""
    external_connection = config.attributes.get("connection")
    if external_connection is not None:
        url = str(external_connection.engine.url)
        context.configure(
            connection=external_connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
            render_as_batch=is_sqlite_url(url),
        )
        with context.begin_transaction():
            context.run_migrations()
        return

    url = _get_target_url()
    # Migrasyon işlemi kısa ömürlü olduğundan NullPool kullanmak güvenlidir
    connectable = create_db_engine(url)
    try:
        with connectable.connect() as connection:
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
                compare_server_default=True,
                render_as_batch=is_sqlite_url(url),
                poolclass=pool.NullPool,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
