"""DATABASE — persistenza per utente di temi, profili di orbi, archivi e preferenze.

Due motori con la stessa interfaccia:
  · SQLite  (default, sviluppo locale)      → variabile ASTRO_DB
  · PostgreSQL (produzione, es. Supabase)   → variabile DATABASE_URL

OGNI funzione opera sull'utente corrente (`astrocore.userctx.current_user()`): le query
filtrano SEMPRE per `user_id`, quindi un utente non può leggere né modificare i dati di un altro.
Si salvano solo i DATI DI INGRESSO (data, ora, luogo, opzioni): le posizioni vengono
sempre ricalcolate dal motore astronomico.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
from datetime import datetime, timezone

from .userctx import current_user

DB_PATH = os.environ.get("ASTRO_DB", os.path.join(os.path.dirname(os.path.dirname(__file__)),
                                                  "data", "astro.sqlite3"))
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
_lock = threading.Lock()

MAX_CHARTS = int(os.environ.get("ASTRO_MAX_CHARTS", "500"))
MAX_ITEMS = int(os.environ.get("ASTRO_MAX_ITEMS", "2000"))
MAX_JSON_BYTES = 64 * 1024
ITEM_KINDS = ("progression", "composite", "synastry", "search", "return", "other")

SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS charts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL DEFAULT 'local',
    name TEXT NOT NULL,
    input_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS return_archive (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL DEFAULT 'local',
    chart_id INTEGER NOT NULL,
    body TEXT NOT NULL,
    year INTEGER NOT NULL,
    idx INTEGER NOT NULL DEFAULT 0,
    place_json TEXT NOT NULL,
    jd REAL NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orb_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL DEFAULT 'local',
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('natal','transit')),
    config_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS saved_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL DEFAULT 'local',
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    data_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS preferences (
    user_id TEXT PRIMARY KEY,
    data_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

SCHEMA_PG = """
CREATE TABLE IF NOT EXISTS charts (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id TEXT NOT NULL,
    name TEXT NOT NULL,
    input_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS return_archive (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id TEXT NOT NULL,
    chart_id BIGINT NOT NULL,
    body TEXT NOT NULL,
    year INTEGER NOT NULL,
    idx INTEGER NOT NULL DEFAULT 0,
    place_json TEXT NOT NULL,
    jd DOUBLE PRECISION NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS orb_profiles (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id TEXT NOT NULL,
    name TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('natal','transit')),
    config_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS saved_items (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    name TEXT NOT NULL,
    data_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS preferences (
    user_id TEXT PRIMARY KEY,
    data_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

# indici (idempotenti): usati da entrambi i motori
INDEXES = """
CREATE INDEX IF NOT EXISTS ix_charts_user ON charts(user_id);
CREATE INDEX IF NOT EXISTS ix_ret_user ON return_archive(user_id, chart_id);
CREATE UNIQUE INDEX IF NOT EXISTS ux_ret ON return_archive(user_id, chart_id, body, year, idx, place_json);
CREATE UNIQUE INDEX IF NOT EXISTS ux_orb ON orb_profiles(user_id, name);
CREATE INDEX IF NOT EXISTS ix_items_user ON saved_items(user_id, kind);
"""

_pool = None
_ready = False


def using_postgres() -> bool:
    return bool(DATABASE_URL)


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _uid() -> str:
    return current_user()


# ------------------------------------------------------------------ connessione
class _Db:
    """Piccola facciata: execute(sql, params) → lista di dict; sql con segnaposto '?'."""

    def __init__(self, conn, pg):
        self.conn, self.pg = conn, pg

    def run(self, sql: str, params=()):
        if self.pg:
            sql = sql.replace("?", "%s")
            cur = self.conn.execute(sql, params)
            return [dict(r) for r in cur.fetchall()] if cur.description else []
        cur = self.conn.execute(sql, params)
        return [dict(r) for r in cur.fetchall()] if cur.description else []


class DatabaseUnavailable(RuntimeError):
    """Il database non risponde (indirizzo/credenziali errati o servizio spento)."""


class _Ctx:
    def __enter__(self):
        try:
            return self._enter()
        except DatabaseUnavailable:
            raise
        except Exception as e:
            if using_postgres() and type(e).__module__.split(".")[0] in ("psycopg", "psycopg_pool"):
                import logging
                logging.getLogger("astro.db").error("Database non raggiungibile: %s", e)
                raise DatabaseUnavailable("Il database non è raggiungibile in questo momento. Riprova tra poco.") from e
            raise

    def _enter(self):
        global _pool
        if using_postgres():
            from psycopg.rows import dict_row
            from psycopg_pool import ConnectionPool
            if _pool is None:
                _pool = ConnectionPool(DATABASE_URL, min_size=0, max_size=int(os.environ.get("ASTRO_PG_POOL", "5")), timeout=float(os.environ.get("ASTRO_PG_TIMEOUT", "10")),
                                       kwargs={"row_factory": dict_row, "prepare_threshold": None}, open=True)
            self._cm = _pool.connection()
            conn = self._cm.__enter__()
            self._lock = None
            _ensure_schema(_Db(conn, True))
            return _Db(conn, True)
        _lock.acquire()
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        self._conn = conn
        try:
            _ensure_schema(_Db(conn, False), conn)
        except BaseException:
            conn.close()
            _lock.release()
            raise
        return _Db(conn, False)

    def __exit__(self, et, ev, tb):
        if using_postgres():
            return self._cm.__exit__(et, ev, tb)
        try:
            if et is None:
                self._conn.commit()
            else:
                self._conn.rollback()
        finally:
            self._conn.close()
            _lock.release()
        return False


def _ensure_schema(db: _Db, sqlite_conn=None):
    """Crea le tabelle mancanti. NON cancella né riscrive dati esistenti.
    Un vecchio SQLite senza `user_id` riceve la colonna (valore 'local')."""
    global _ready
    if db.pg:
        if _ready:
            return
        for stmt in (SCHEMA_PG + INDEXES).split(";"):
            if stmt.strip():
                db.conn.execute(stmt)
        _ready = True
        return
    sqlite_conn.executescript(SCHEMA_SQLITE)
    for t in ("charts", "return_archive", "orb_profiles", "saved_items"):
        cols = [r[1] for r in sqlite_conn.execute(f"PRAGMA table_info({t})")]
        if "user_id" not in cols:
            sqlite_conn.execute(f"ALTER TABLE {t} ADD COLUMN user_id TEXT NOT NULL DEFAULT 'local'")
    # un vecchio database aveva UNIQUE(name) / UNIQUE(chart_id,...): non si modifica, vale per un solo utente
    sqlite_conn.executescript(INDEXES)


def _count(db: _Db, table: str, uid: str) -> int:
    return db.run(f"SELECT COUNT(*) AS n FROM {table} WHERE user_id=?", (uid,))[0]["n"]


def _check_json(obj) -> str:
    s = json.dumps(obj)
    if len(s.encode()) > MAX_JSON_BYTES:
        raise ValueError("Dati troppo grandi (massimo 64 KB)")
    return s


def _clean_name(name: str, what: str = "Nome") -> str:
    name = re.sub(r"\s+", " ", (name or "")).strip()
    if not name:
        name = "Senza nome"
    if len(name) > 120:
        raise ValueError(f"{what} troppo lungo (massimo 120 caratteri)")
    return name


# ------------------------------------------------------------------ temi
def list_charts():
    with _Ctx() as d:
        rows = d.run("SELECT * FROM charts WHERE user_id=? ORDER BY LOWER(name)", (_uid(),))
    return [{"id": r["id"], "name": r["name"], "input": json.loads(r["input_json"]),
             "updated_at": r["updated_at"]} for r in rows]


def get_chart(cid: int):
    with _Ctx() as d:
        rows = d.run("SELECT * FROM charts WHERE id=? AND user_id=?", (cid, _uid()))
    if not rows:
        return None
    r = rows[0]
    return {"id": r["id"], "name": r["name"], "input": json.loads(r["input_json"])}


def save_chart(name: str, data: dict, cid: int | None = None) -> int:
    name, js, uid = _clean_name(name), _check_json(data), _uid()
    with _Ctx() as d:
        if cid:
            rows = d.run("UPDATE charts SET name=?, input_json=?, updated_at=? WHERE id=? AND user_id=? RETURNING id",
                         (name, js, _now(), cid, uid))
            if not rows:
                raise LookupError("Tema non trovato")
            return rows[0]["id"]
        if _count(d, "charts", uid) >= MAX_CHARTS:
            raise ValueError(f"Limite di {MAX_CHARTS} temi raggiunto")
        return d.run("INSERT INTO charts(user_id,name,input_json,created_at,updated_at) VALUES (?,?,?,?,?) RETURNING id",
                     (uid, name, js, _now(), _now()))[0]["id"]


def delete_chart(cid: int):
    uid = _uid()
    with _Ctx() as d:
        d.run("DELETE FROM return_archive WHERE chart_id=? AND user_id=?", (cid, uid))
        d.run("DELETE FROM charts WHERE id=? AND user_id=?", (cid, uid))


# ------------------------------------------------------------------ profili di orbi
def save_orb_profile(name: str, kind: str, cfg: dict):
    name = _clean_name(name)
    with _Ctx() as d:
        d.run("INSERT INTO orb_profiles(user_id,name,kind,config_json,updated_at) VALUES (?,?,?,?,?) "
              "ON CONFLICT(user_id,name) DO UPDATE SET kind=excluded.kind, config_json=excluded.config_json, "
              "updated_at=excluded.updated_at", (_uid(), name, kind, _check_json(cfg), _now()))


def get_orb_profile(name: str):
    with _Ctx() as d:
        rows = d.run("SELECT * FROM orb_profiles WHERE name=? AND user_id=?", (name, _uid()))
    return None if not rows else {"name": rows[0]["name"], "kind": rows[0]["kind"],
                                  "config": json.loads(rows[0]["config_json"])}


def list_orb_profiles():
    with _Ctx() as d:
        rows = d.run("SELECT * FROM orb_profiles WHERE user_id=? ORDER BY name", (_uid(),))
    return [{"name": r["name"], "kind": r["kind"], "config": json.loads(r["config_json"])} for r in rows]


# ------------------------------------------------------------------ archivio delle rivoluzioni
def save_return(chart_id: int, body: str, year: int, idx: int, place: dict, jd: float) -> int:
    pj, uid = json.dumps(place, sort_keys=True), _uid()
    with _Ctx() as d:
        if not d.run("SELECT 1 AS x FROM charts WHERE id=? AND user_id=?", (chart_id, uid)):
            raise LookupError("Tema non trovato")
        return d.run("INSERT INTO return_archive(user_id,chart_id,body,year,idx,place_json,jd,created_at) "
                     "VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(user_id,chart_id,body,year,idx,place_json) "
                     "DO UPDATE SET jd=excluded.jd RETURNING id",
                     (uid, chart_id, body, year, idx, pj, jd, _now()))[0]["id"]


def list_returns(chart_id: int | None = None):
    q, a = "SELECT * FROM return_archive WHERE user_id=?", [_uid()]
    if chart_id:
        q, a = q + " AND chart_id=?", a + [chart_id]
    with _Ctx() as d:
        rows = d.run(q + " ORDER BY chart_id, body, year, idx", tuple(a))
    return [{"id": r["id"], "chart_id": r["chart_id"], "body": r["body"], "year": r["year"], "index": r["idx"],
             "place": json.loads(r["place_json"]), "jd": r["jd"], "created_at": r["created_at"]} for r in rows]


def delete_return(rid: int):
    with _Ctx() as d:
        d.run("DELETE FROM return_archive WHERE id=? AND user_id=?", (rid, _uid()))


# ------------------------------------------------------------------ archivio generico (progressioni, compositi, sinastrie, ricerche)
def save_item(kind: str, name: str, data: dict) -> int:
    if kind not in ITEM_KINDS:
        raise ValueError("Tipo di elemento non valido")
    name, js, uid = _clean_name(name), _check_json(data), _uid()
    with _Ctx() as d:
        if _count(d, "saved_items", uid) >= MAX_ITEMS:
            raise ValueError(f"Limite di {MAX_ITEMS} elementi raggiunto")
        return d.run("INSERT INTO saved_items(user_id,kind,name,data_json,created_at) VALUES (?,?,?,?,?) RETURNING id",
                     (uid, kind, name, js, _now()))[0]["id"]


def list_items(kind: str | None = None):
    q, a = "SELECT * FROM saved_items WHERE user_id=?", [_uid()]
    if kind:
        q, a = q + " AND kind=?", a + [kind]
    with _Ctx() as d:
        rows = d.run(q + " ORDER BY id DESC", tuple(a))
    return [{"id": r["id"], "kind": r["kind"], "name": r["name"], "data": json.loads(r["data_json"]),
             "created_at": r["created_at"]} for r in rows]


def delete_item(iid: int):
    with _Ctx() as d:
        d.run("DELETE FROM saved_items WHERE id=? AND user_id=?", (iid, _uid()))


# ------------------------------------------------------------------ preferenze
def get_preferences() -> dict:
    with _Ctx() as d:
        rows = d.run("SELECT data_json FROM preferences WHERE user_id=?", (_uid(),))
    return json.loads(rows[0]["data_json"]) if rows else {}


def save_preferences(data: dict):
    with _Ctx() as d:
        d.run("INSERT INTO preferences(user_id,data_json,updated_at) VALUES (?,?,?) "
              "ON CONFLICT(user_id) DO UPDATE SET data_json=excluded.data_json, updated_at=excluded.updated_at",
              (_uid(), _check_json(data), _now()))


# ------------------------------------------------------------------ account (privacy)
def export_user_data() -> dict:
    return {"charts": list_charts(), "orb_profiles": list_orb_profiles(), "returns": list_returns(),
            "items": list_items(), "preferences": get_preferences()}


def delete_user_data():
    uid = _uid()
    with _Ctx() as d:
        for t in ("return_archive", "saved_items", "orb_profiles", "charts", "preferences"):
            d.run(f"DELETE FROM {t} WHERE user_id=?", (uid,))
