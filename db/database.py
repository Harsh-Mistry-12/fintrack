"""
Database engine initialisation and session management.

Reads connection settings from config.ini, auto-creates the MySQL
database if it does not already exist, then exposes a `db_session`
context manager for all service-layer code.
"""

from __future__ import annotations

import os
import configparser
from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, text, URL
from sqlalchemy.orm import sessionmaker, Session, DeclarativeBase


# ─────────────────────────────────────────────────────────────────────────────
# Declarative Base  (imported by models.py to register tables)
# ─────────────────────────────────────────────────────────────────────────────

class Base(DeclarativeBase):
    pass


# ─────────────────────────────────────────────────────────────────────────────
# Internal singletons
# ─────────────────────────────────────────────────────────────────────────────

_engine = None
_SessionLocal = None
_config: configparser.ConfigParser | None = None


# ─────────────────────────────────────────────────────────────────────────────
# Config helper
# ─────────────────────────────────────────────────────────────────────────────

def _config_path() -> str:
    """Return the absolute path to config.ini in the project root."""
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "config.ini",
    )


def load_config() -> configparser.ConfigParser:
    """Load and cache config.ini.  Safe to call multiple times."""
    global _config
    if _config is None:
        _config = configparser.ConfigParser()
        _config.read(_config_path(), encoding="utf-8")
    return _config


def save_config(cfg: configparser.ConfigParser) -> None:
    """Save config object back to config.ini."""
    global _config
    _config = cfg
    with open(_config_path(), "w", encoding="utf-8") as f:
        cfg.write(f)


def test_connection(host: str, port: str, user: str, password: str, database: str) -> tuple[bool, str]:
    """Test MySQL connection with given parameters."""
    try:
        url = URL.create(
            drivername="mysql+pymysql",
            username=user,
            password=password or None,
            host=host,
            port=int(port),
            database=database,
        )
        engine = create_engine(url, connect_args={"connect_timeout": 3})
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "Success"
    except Exception as exc:
        return False, str(exc)


# ─────────────────────────────────────────────────────────────────────────────
# Engine bootstrap helpers
# ─────────────────────────────────────────────────────────────────────────────

def _ensure_database_exists(
    user: str, password: str | None, host: str, port: int, database: str
) -> None:
    """
    Connect to MySQL *without* specifying a target database, then
    execute CREATE DATABASE IF NOT EXISTS so subsequent connections work.
    """
    server_url = URL.create(
        drivername="mysql+pymysql",
        username=user,
        password=password or None,
        host=host,
        port=port,
        query={"charset": "utf8mb4"},
    )
    tmp = create_engine(server_url, pool_pre_ping=True, echo=False)
    try:
        with tmp.connect() as conn:
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{database}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
            conn.commit()
    finally:
        tmp.dispose()


# ─────────────────────────────────────────────────────────────────────────────
# Public engine initialisation
# ─────────────────────────────────────────────────────────────────────────────

def init_engine():
    """
    Initialise the global SQLAlchemy engine and session factory.

    Steps
    -----
    1. Read credentials from config.ini.
    2. Auto-create the MySQL database if it doesn't exist.
    3. Build a pool-backed engine targeting that database.

    Raises ``sqlalchemy.exc.OperationalError`` (or similar) if the
    MySQL server is unreachable — the caller should catch this and
    show a friendly error dialog instead of crashing.
    """
    global _engine, _SessionLocal

    cfg      = load_config()["database"]
    host     = cfg.get("host",     "127.0.0.1")
    port     = int(cfg.get("port", 3306))
    user     = cfg.get("user",     "root")
    password = cfg.get("password", "")
    database = cfg.get("database", "budget_tracker")

    # Step 1 – make sure the schema exists
    _ensure_database_exists(user, password, host, port, database)

    # Step 2 – connect with the target database
    db_url = URL.create(
        drivername="mysql+pymysql",
        username=user,
        password=password or None,
        host=host,
        port=port,
        database=database,
        query={"charset": "utf8mb4"},
    )
    _engine = create_engine(db_url, pool_pre_ping=True, echo=False)
    _SessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=_engine,
        expire_on_commit=False,  # keep ORM attrs accessible after commit/close
    )
    return _engine


def get_engine():
    """Return the initialised engine (raises if init_engine() not yet called)."""
    if _engine is None:
        raise RuntimeError("Engine not initialised — call init_engine() first.")
    return _engine


# ─────────────────────────────────────────────────────────────────────────────
# Session context manager
# ─────────────────────────────────────────────────────────────────────────────

@contextmanager
def db_session() -> Generator[Session, None, None]:
    """
    Yield a SQLAlchemy Session.
    - Commits on clean exit.
    - Rolls back on any exception.
    - Always closes the session.

    Usage::

        with db_session() as s:
            s.add(some_model_instance)
    """
    if _SessionLocal is None:
        raise RuntimeError("Session factory not initialised — call init_engine() first.")
    session: Session = _SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


# ─────────────────────────────────────────────────────────────────────────────
# Schema creation
# ─────────────────────────────────────────────────────────────────────────────

def init_db() -> None:
    """Create all ORM-defined tables that don't yet exist in the database and auto-migrate new columns."""
    import db.models  # noqa: F401 — registers all models with Base
    engine = init_engine()
    Base.metadata.create_all(bind=engine)

    # Auto-migration for schema additions
    with engine.connect() as conn:
        try:
            conn.execute(text("ALTER TABLE transactions ADD COLUMN bank_name VARCHAR(100) NULL"))
            conn.commit()
        except Exception:
            pass

        try:
            conn.execute(text("ALTER TABLE recurring_templates ADD COLUMN bank_name VARCHAR(100) NULL"))
            conn.commit()
        except Exception:
            pass
