import os
import re
import sys
import sqlite3
from contextlib import contextmanager
from dotenv import load_dotenv

load_dotenv()

import utils_gcp

DATABASE_URL = utils_gcp.get_secret("DATABASE_URL")
USE_POSTGRES = bool(DATABASE_URL and (DATABASE_URL.startswith("postgresql://") or DATABASE_URL.startswith("postgres://")))

# Postgres Pool & Adapters Initialization (fork-safe for Gunicorn preload_app)
pg_pool = None
_pg_pool_pid = None

def _ensure_pg_pool():
    global pg_pool, _pg_pool_pid, USE_POSTGRES
    if not USE_POSTGRES:
        return None
    pid = os.getpid()
    if pg_pool is not None and _pg_pool_pid == pid:
        return pg_pool
    try:
        import psycopg2
        from psycopg2 import pool
        # Right-sized for e2-micro (1 Gunicorn worker x 6 threads)
        pg_pool = psycopg2.pool.ThreadedConnectionPool(
            minconn=1,
            maxconn=6,
            dsn=DATABASE_URL,
            keepalives=1,
            keepalives_idle=30,
            keepalives_interval=10,
            keepalives_count=5
        )
        _pg_pool_pid = pid
        _CONN_LAST_USED.clear()
        if "numpy" in sys.modules:
            try:
                from psycopg2.extensions import register_adapter, AsIs
                import numpy as np
                register_adapter(np.float64, lambda val: AsIs(val))
                register_adapter(np.float32, lambda val: AsIs(val))
                register_adapter(np.int64, lambda val: AsIs(val))
                register_adapter(np.int32, lambda val: AsIs(val))
            except Exception:
                pass
        return pg_pool
    except ImportError:
        print("Database Adapter Error: psycopg2 is not installed. Please install psycopg2-binary.")
        USE_POSTGRES = False
        return None
    except Exception as e:
        print(f"Database Adapter Error: Failed to initialize PostgreSQL pool: {e}")
        USE_POSTGRES = False
        return None


def translate_query(sql):
    if not sql or not isinstance(sql, str):
        return sql

    # 1. Translate table list query
    if "sqlite_master" in sql:
        sql = sql.replace(
            "SELECT name FROM sqlite_master WHERE type='table'",
            "SELECT table_name AS name FROM information_schema.tables WHERE table_schema='public'"
        )

    # 2. Translate SQLite PRAGMA table_info to Postgres information_schema query
    pragma_match = re.search(r"PRAGMA table_info\((\w+)\)", sql, re.IGNORECASE)
    if pragma_match:
        table_name = pragma_match.group(1)
        # Returns column name as 'name' to match sqlite3 table_info structure
        return f"""
            SELECT column_name AS name, data_type AS type 
            FROM information_schema.columns 
            WHERE table_name = '{table_name.lower()}'
        """

    # 3. Translate placeholders: ? -> %s
    # Note: Escape single % as %% (excluding existing %s placeholders and %% escapes) so psycopg2 handles literal % properly
    sql = re.sub(r'%(?![s%])', '%%', sql)
    sql = sql.replace('?', '%s')



    # 4. Translate SQLite INSERT OR IGNORE -> Postgres ON CONFLICT DO NOTHING
    if "INSERT OR IGNORE" in sql:
        match = re.search(r"INSERT OR IGNORE INTO (\w+)\s*\((.*?)\)\s*VALUES\s*\((.*?)\)", sql, re.IGNORECASE)
        if match:
            table = match.group(1)
            cols = match.group(2)
            vals = match.group(3)
            if table.lower() == "config":
                pkey = "key"
            elif table.lower() == "processedpayments":
                pkey = "tx_hash"
            else:
                pkey = "code"
            sql = f"INSERT INTO {table} ({cols}) VALUES ({vals}) ON CONFLICT ({pkey}) DO NOTHING"

    # 5. Translate SQLite INSERT OR REPLACE -> Postgres ON CONFLICT DO UPDATE
    if "INSERT OR REPLACE" in sql:
        match = re.search(r"INSERT OR REPLACE INTO (\w+)\s*\((.*?)\)\s*VALUES\s*\((.*?)\)", sql, re.IGNORECASE)
        if match:
            table = match.group(1)
            cols = match.group(2)
            vals = match.group(3)
            if table.lower() == "sharedresponsecache":
                sql = f"INSERT INTO {table} ({cols}) VALUES ({vals}) ON CONFLICT (cache_key) DO UPDATE SET expiry = EXCLUDED.expiry, data = EXCLUDED.data"
            elif table.lower() == "config":
                sql = f"INSERT INTO {table} ({cols}) VALUES ({vals}) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value"
            elif table.lower() == "stockdailydata":
                sql = f"INSERT INTO {table} ({cols}) VALUES ({vals}) ON CONFLICT (symbol, date) DO UPDATE SET open = EXCLUDED.open, high = EXCLUDED.high, low = EXCLUDED.low, close = EXCLUDED.close, volume = EXCLUDED.volume"

    # 6. Translate SQLite string functions/types if necessary
    # Convert AUTOINCREMENT -> SERIAL in table creations (if run)
    sql = re.sub(r"\bAUTOINCREMENT\b", "", sql, flags=re.IGNORECASE)
    sql = re.sub(r"\bINTEGER PRIMARY KEY\s+AUTOINCREMENT\b", "SERIAL PRIMARY KEY", sql, flags=re.IGNORECASE)
    sql = re.sub(r"\bINTEGER PRIMARY KEY\b", "SERIAL PRIMARY KEY" if "id" in sql.lower() else "INTEGER PRIMARY KEY", sql, flags=re.IGNORECASE)

    # Convert BOOLEAN DEFAULT 0/1 to FALSE/TRUE for Postgres
    sql = re.sub(r"\bBOOLEAN\s+DEFAULT\s+0\b", "BOOLEAN DEFAULT FALSE", sql, flags=re.IGNORECASE)
    sql = re.sub(r"\bBOOLEAN\s+DEFAULT\s+1\b", "BOOLEAN DEFAULT TRUE", sql, flags=re.IGNORECASE)

    return sql


def sanitize_params(params):
    if params is None:
        return None
    if "numpy" in sys.modules:
        import numpy as np
        has_numpy = True
    else:
        has_numpy = False

    def convert_val(v):
        if isinstance(v, bool):
            return 1 if v else 0
        if has_numpy:
            if isinstance(v, (np.float64, np.float32)):
                return float(v)
            if isinstance(v, (np.int64, np.int32, np.int16, np.int8)):
                return int(v)
            if isinstance(v, np.bool_):
                return 1 if bool(v) else 0
        # Fallback check by type name for safety
        tname = type(v).__name__
        if 'float' in tname and tname != 'float':
            try:
                return float(v)
            except:
                pass
        if 'int' in tname and tname != 'int':
            try:
                return int(v)
            except:
                pass
        return v

    if isinstance(params, tuple):
        return tuple(convert_val(x) for x in params)
    elif isinstance(params, list):
        return [convert_val(x) for x in params]
    elif isinstance(params, dict):
        return {k: convert_val(v) for k, v in params.items()}
    return params


class PgCursorAdapter:
    def __init__(self, raw_cursor):
        self._cursor = raw_cursor

    def execute(self, sql, params=None):
        translated_sql = translate_query(sql)
        sanitized_params = sanitize_params(params)
        return self._cursor.execute(translated_sql, sanitized_params)

    def executemany(self, sql, seq_of_params):
        translated_sql = translate_query(sql)
        sanitized_seq = [sanitize_params(p) for p in seq_of_params]
        return self._cursor.executemany(translated_sql, sanitized_seq)

    def fetchone(self):
        row = self._cursor.fetchone()
        return row  # DictRow matches sqlite3.Row index and name-based access

    def fetchall(self):
        return self._cursor.fetchall()

    @property
    def lastrowid(self):
        # Emulate sqlite3 lastrowid via returning id
        try:
            self._cursor.execute("SELECT LASTVAL();")
            return self._cursor.fetchone()[0]
        except Exception:
            return None

    @property
    def rowcount(self):
        return self._cursor.rowcount

    def close(self):
        self._cursor.close()

    def __iter__(self):
        return iter(self._cursor)

    def __getattr__(self, name):
        return getattr(self._cursor, name)


class PgConnectionAdapter:
    def __init__(self, raw_conn):
        self._conn = raw_conn

    def cursor(self):
        # Use DictCursor to emulate sqlite3.Row dict-like behavior
        from psycopg2.extras import DictCursor
        raw_cursor = self._conn.cursor(cursor_factory=DictCursor)
        return PgCursorAdapter(raw_cursor)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        # We don't close the connection from pool, we put it back in the session finally block
        pass

    def execute(self, sql, params=None):
        cursor = self.cursor()
        cursor.execute(sql, params)
        return cursor

    def __getattr__(self, name):
        return getattr(self._conn, name)


import time as _time

_CONN_LAST_USED = {}
_CONN_IDLE_PING_SECONDS = 30.0


def get_clean_pg_conn():
    pool_inst = _ensure_pg_pool()
    if not pool_inst:
        return None
    now = _time.monotonic()
    for _ in range(3):
        conn = None
        try:
            conn = pool_inst.getconn()
            if conn and conn.closed == 0:
                last_used = _CONN_LAST_USED.get(id(conn), 0.0)
                if now - last_used > _CONN_IDLE_PING_SECONDS:
                    with conn.cursor() as cur:
                        cur.execute("SELECT 1;")
                _CONN_LAST_USED[id(conn)] = now
                return conn
            elif conn:
                _CONN_LAST_USED.pop(id(conn), None)
                try:
                    pool_inst.putconn(conn, close=True)
                except Exception:
                    pass
        except Exception:
            if conn:
                _CONN_LAST_USED.pop(id(conn), None)
                try:
                    pool_inst.putconn(conn, close=True)
                except Exception:
                    pass
    conn = pool_inst.getconn()
    if conn:
        _CONN_LAST_USED[id(conn)] = _time.monotonic()
    return conn


@contextmanager
def db_session_adapter(sqlite_db_path, sqlite_timeout=30.0, read_only=False):
    pool_inst = _ensure_pg_pool() if USE_POSTGRES else None
    if USE_POSTGRES and pool_inst:
        conn = None
        conn_is_bad = False
        try:
            conn = get_clean_pg_conn()
            if conn.autocommit != read_only:
                conn.autocommit = read_only
            adapter = PgConnectionAdapter(conn)
            yield adapter
            if not read_only:
                conn.commit()
            _CONN_LAST_USED[id(conn)] = _time.monotonic()
        except BaseException as e:
            conn_is_bad = True
            if conn:
                _CONN_LAST_USED.pop(id(conn), None)
                if not conn.autocommit:
                    try:
                        conn.rollback()
                    except BaseException:
                        pass
            raise e
        finally:
            if conn:
                if conn_is_bad:
                    _CONN_LAST_USED.pop(id(conn), None)
                try:
                    pool_inst.putconn(conn, close=conn_is_bad)
                except Exception:
                    pass
    else:
        # Fallback to standard SQLite connection
        conn = sqlite3.connect(sqlite_db_path, timeout=sqlite_timeout)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA busy_timeout=30000;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            yield conn
            if not read_only:
                conn.commit()
        except Exception as e:
            conn.rollback()
            raise e
        finally:
            conn.close()

from sqlalchemy import create_engine

sa_engine = None
_sa_engine_pid = None

def init_sa_engine(sqlite_db_path):
    global sa_engine, _sa_engine_pid
    pid = os.getpid()
    if sa_engine is not None and _sa_engine_pid == pid:
        return sa_engine
    
    if USE_POSTGRES:
        db_url = DATABASE_URL
        if db_url.startswith("postgres://"):
            db_url = db_url.replace("postgres://", "postgresql://", 1)
        
        sa_engine = create_engine(
            db_url,
            pool_size=2,
            max_overflow=2,
            pool_pre_ping=True
        )
    else:
        sa_engine = create_engine(
            f"sqlite:///{sqlite_db_path}",
            connect_args={"timeout": 30.0}
        )
    _sa_engine_pid = pid
    return sa_engine

@contextmanager
def sa_db_session(sqlite_db_path):
    engine = init_sa_engine(sqlite_db_path)
    with engine.begin() as conn:
        yield conn

