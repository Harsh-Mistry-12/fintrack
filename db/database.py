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
    """Load and cache config.ini. Safe to call multiple times."""
    global _config
    if _config is None:
        _config = configparser.ConfigParser()
        path = _config_path()
        if not os.path.exists(path):
            _config["database"] = {
                "host": "127.0.0.1",
                "port": "3306",
                "user": "root",
                "password": "",
                "database": "budget_tracker",
                "ssl_ca": "",
            }
            _config["app"] = {
                "currency_symbol": "₹",
                "carry_forward_default": "true",
                "backup_on_close": "true",
                "active_db_profile": "Default",
            }
            _config["paths"] = {
                "backup_dir": "data/backups",
            }
            _config["database_profile:Default"] = dict(_config["database"])
            save_config(_config)
        else:
            _config.read(path, encoding="utf-8")
            # Ensure profiles section exists
            profiles = get_db_profiles()
            if not profiles:
                active_name = _config.get("app", "active_db_profile", fallback="Default")
                default_dict = dict(_config["database"]) if _config.has_section("database") else {
                    "host": "127.0.0.1",
                    "port": "3306",
                    "user": "root",
                    "password": "",
                    "database": "budget_tracker",
                    "ssl_ca": "",
                }
                _config[f"database_profile:{active_name}"] = default_dict
                save_config(_config)
    return _config


def save_config(cfg: configparser.ConfigParser) -> None:
    """Save config object back to config.ini."""
    global _config
    _config = cfg
    with open(_config_path(), "w", encoding="utf-8") as f:
        cfg.write(f)


def get_db_profiles() -> dict[str, dict[str, str]]:
    """Return all database profiles stored in config.ini."""
    cfg = load_config()
    profiles = {}
    prefix = "database_profile:"
    for section in cfg.sections():
        if section.startswith(prefix):
            prof_name = section[len(prefix):]
            profiles[prof_name] = dict(cfg[section])
    return profiles


def get_active_profile_name() -> str:
    """Return name of the currently active DB profile."""
    cfg = load_config()
    return cfg.get("app", "active_db_profile", fallback="Default")


def save_db_profile(profile_name: str, config_dict: dict[str, str], set_active: bool = False) -> None:
    """Save or update a database profile in config.ini."""
    cfg = load_config()
    sec_name = f"database_profile:{profile_name}"
    if not cfg.has_section(sec_name):
        cfg.add_section(sec_name)
    
    for k, v in config_dict.items():
        cfg.set(sec_name, k, str(v))

    active_name = get_active_profile_name()
    if set_active or active_name == profile_name:
        if not cfg.has_section("app"):
            cfg.add_section("app")
        cfg.set("app", "active_db_profile", profile_name)

        if not cfg.has_section("database"):
            cfg.add_section("database")
        for k, v in config_dict.items():
            cfg.set("database", k, str(v))

    save_config(cfg)


def delete_db_profile(profile_name: str) -> bool:
    """Delete a non-active database profile."""
    cfg = load_config()
    active_name = get_active_profile_name()
    if profile_name == active_name:
        return False
    sec_name = f"database_profile:{profile_name}"
    if cfg.has_section(sec_name):
        cfg.remove_section(sec_name)
        save_config(cfg)
        return True
    return False


def set_active_db_profile(profile_name: str) -> bool:
    """Switch active profile to specified profile_name."""
    cfg = load_config()
    sec_name = f"database_profile:{profile_name}"
    if not cfg.has_section(sec_name):
        return False
    
    prof_dict = dict(cfg[sec_name])
    if not cfg.has_section("app"):
        cfg.add_section("app")
    cfg.set("app", "active_db_profile", profile_name)

    if not cfg.has_section("database"):
        cfg.add_section("database")
    for k, v in prof_dict.items():
        cfg.set("database", k, str(v))

    save_config(cfg)
    return True


def test_connection(host: str, port: str, user: str, password: str, database: str, ssl_ca: str = "") -> tuple[bool, str]:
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
        connect_args = {"connect_timeout": 3}
        if ssl_ca:
            connect_args["ssl"] = {"ca": ssl_ca}
        engine = create_engine(url, connect_args=connect_args)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, "Success"
    except Exception as exc:
        return False, str(exc)


# ─────────────────────────────────────────────────────────────────────────────
# Engine bootstrap helpers
# ─────────────────────────────────────────────────────────────────────────────

def _ensure_database_exists(
    user: str, password: str | None, host: str, port: int, database: str, ssl_ca: str = ""
) -> None:
    """
    Connect to MySQL *without* specifying a target database, then
    execute CREATE DATABASE IF NOT EXISTS so subsequent connections work.
    Skipped for non-local remote/cloud connections (e.g. TiCloud) to eliminate
    unnecessary TLS handshake latency and permission errors on cloud clusters.
    """
    if host not in ("127.0.0.1", "localhost", "::1"):
        return

    server_url = URL.create(
        drivername="mysql+pymysql",
        username=user,
        password=password or None,
        host=host,
        port=port,
        query={"charset": "utf8mb4"},
    )
    connect_args = {"connect_timeout": 5}
    if ssl_ca:
        connect_args["ssl"] = {"ca": ssl_ca}
    tmp = create_engine(server_url, pool_pre_ping=True, echo=False, connect_args=connect_args)
    try:
        with tmp.connect() as conn:
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{database}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
            conn.commit()
    except Exception as e:
        print(f"Skipping database auto-creation: {e}")
    finally:
        tmp.dispose()


# ─────────────────────────────────────────────────────────────────────────────
# Public engine initialisation
# ─────────────────────────────────────────────────────────────────────────────

def init_engine(reconnect: bool = False):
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
    global _engine, _SessionLocal, _config

    if _engine is not None and not reconnect:
        return _engine

    if reconnect:
        _config = None  # force reloading config file
        if _engine is not None:
            try:
                _engine.dispose()
            except Exception:
                pass
            _engine = None
        _SessionLocal = None

    cfg      = load_config()["database"]
    host     = cfg.get("host",     "127.0.0.1")
    port     = int(cfg.get("port", 3306))
    user     = cfg.get("user",     "root")
    password = cfg.get("password", "")
    database = cfg.get("database", "budget_tracker")
    ssl_ca   = cfg.get("ssl_ca",   "")

    # Make sure target database exists (runs on engine bootstrap / reconnect)
    _ensure_database_exists(user, password, host, port, database, ssl_ca=ssl_ca)

    # Build optimized connection-pooled engine
    db_url = URL.create(
        drivername="mysql+pymysql",
        username=user,
        password=password or None,
        host=host,
        port=port,
        database=database,
        query={"charset": "utf8mb4"},
    )
    connect_args = {"connect_timeout": 5}
    if ssl_ca:
        connect_args["ssl"] = {"ca": ssl_ca}
    _engine = create_engine(
        db_url,
        pool_size=10,
        max_overflow=20,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_timeout=10,
        echo=False,
        connect_args=connect_args
    )
    _SessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=_engine,
        expire_on_commit=False,  # keep ORM attrs accessible after commit/close
    )

    # Automatically ensure all ORM tables and migrations exist for this engine
    try:
        init_db(engine=_engine)
    except Exception as e:
        print(f"Warning during auto schema init: {e}")

    return _engine


def get_engine():
    """Return the initialised engine (auto-initialises if init_engine() not yet called)."""
    global _engine
    if _engine is None:
        init_engine()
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
    global _SessionLocal
    if _SessionLocal is None:
        init_engine()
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

def init_db(engine=None) -> None:
    """Create all ORM-defined tables that don't yet exist in the database and auto-migrate new columns."""
    from sqlalchemy import inspect
    import db.models  # noqa: F401 — registers all models with Base
    if engine is None:
        engine = init_engine()
    Base.metadata.create_all(bind=engine)

    try:
        insp = inspect(engine)
        table_names = set(insp.get_table_names())

        with engine.connect() as conn:
            # 1. Transactions columns
            if "transactions" in table_names:
                txn_cols = {c["name"] for c in insp.get_columns("transactions")}
                if "bank_name" not in txn_cols:
                    conn.execute(text("ALTER TABLE transactions ADD COLUMN bank_name VARCHAR(100) NULL"))
                if "expected_amount" not in txn_cols:
                    conn.execute(text("ALTER TABLE transactions ADD COLUMN expected_amount DECIMAL(12, 2) NULL DEFAULT 0"))

            # 2. Recurring templates columns
            if "recurring_templates" in table_names:
                rec_cols = {c["name"] for c in insp.get_columns("recurring_templates")}
                if "bank_name" not in rec_cols:
                    conn.execute(text("ALTER TABLE recurring_templates ADD COLUMN bank_name VARCHAR(100) NULL"))

            # 3. Budgets columns
            if "budgets" in table_names:
                bgt_cols = {c["name"] for c in insp.get_columns("budgets")}
                if "start_cash" not in bgt_cols:
                    conn.execute(text("ALTER TABLE budgets ADD COLUMN start_cash DECIMAL(12, 2) NULL DEFAULT 0"))
                if "start_bank" not in bgt_cols:
                    conn.execute(text("ALTER TABLE budgets ADD COLUMN start_bank DECIMAL(12, 2) NULL DEFAULT 0"))
                if "start_card" not in bgt_cols:
                    conn.execute(text("ALTER TABLE budgets ADD COLUMN start_card DECIMAL(12, 2) NULL DEFAULT 0"))

            # 4. Auto-ensure performance indexes on high-frequency columns
            indexes_to_create = [
                ("idx_txn_budget_id", "transactions", "budget_id"),
                ("idx_txn_type", "transactions", "type"),
                ("idx_txn_date", "transactions", "date"),
                ("idx_txn_category_id", "transactions", "category_id"),
                ("idx_txn_source_id", "transactions", "source_id"),
                ("idx_bills_budget_id", "bills", "budget_id"),
                ("idx_bab_budget_id", "bank_account_balances", "budget_id"),
            ]

            for idx_name, tbl, col in indexes_to_create:
                if tbl in table_names:
                    try:
                        conn.execute(text(f"CREATE INDEX {idx_name} ON `{tbl}` (`{col}`)"))
                    except Exception:
                        pass  # Index already exists or DB doesn't support IF NOT EXISTS syntax

            conn.commit()
    except Exception as e:
        print(f"Notice: schema check skipped: {e}")
