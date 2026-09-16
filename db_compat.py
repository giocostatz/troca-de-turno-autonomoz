"""Small DB-API compatibility layer: keeps SQLite locally and uses PostgreSQL when DATABASE_URL is set."""
import re
import sqlite3 as _sqlite3
import os
import threading
import time
from queue import Queue, Empty
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

_SQLITE_CONNECT = _sqlite3.connect

_ID_TABLES = {
    'turnos','triagens','deslocados','os_sla','observacoes','permanencias',
    'corridas_agendadas','avisos_operacionais','ocorrencias','questionarios',
    'motoristas','rumo_draft_cities','rumo_draft_triagens','chat_messages',
    'mesa_dinamica_ciclos','mesa_dinamica_historico','mesa_dinamica_historico_itens',
    'notifications'
}

_SUPABASE_PROJECT_REF = 'qcuccvanrdxjuphdmjse'

_PRAGMA_RE = re.compile(r'^\s*PRAGMA\s+table_info\(([^)]+)\)\s*;?\s*$', re.I)
_INSERT_RE = re.compile(r'^\s*INSERT\s+(?:OR\s+IGNORE\s+)?INTO\s+(["\w]+)', re.I)

# SQLite usa GROUP_CONCAT; Postgres usa STRING_AGG. Traduz um para o outro,
# preservando DISTINCT e um separador customizado, se houver (senão usa ',').
_GROUP_CONCAT_RE = re.compile(
    r"GROUP_CONCAT\s*\(\s*(DISTINCT\s+)?([^,()]+(?:\([^()]*\))?)\s*(?:,\s*('(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"))?\s*\)",
    re.I
)


def _normalize_database_url(url):
    """Normalize the Supabase connection URL for Render's IPv4 environment.

    Supabase shared pooler (Supavisor) uses the project-qualified username
    ``postgres.<project-ref>``. Older/copied URLs may contain just ``postgres``
    while still pointing at ``*.pooler.supabase.com``. That can produce
    intermittent-looking password authentication failures even when the
    database password itself is correct.
    """
    url = (url or '').strip()
    if not url:
        return url

    try:
        parsed = urlsplit(url)
        hostname = (parsed.hostname or '').lower()
        username = parsed.username or ''

        if hostname.endswith('.pooler.supabase.com') and username == 'postgres':
            netloc = f"postgres.{_SUPABASE_PROJECT_REF}:{parsed.password or ''}@{parsed.hostname}"
            if parsed.port:
                netloc += f":{parsed.port}"
            parsed = parsed._replace(netloc=netloc)

        query = dict(parse_qsl(parsed.query, keep_blank_values=True))
        query.setdefault('sslmode', 'require')
        parsed = parsed._replace(query=urlencode(query))
        return urlunsplit(parsed)
    except Exception:
        # Preserve the original URL if it is not a standard PostgreSQL URI;
        # psycopg2 will then return the real connection error.
        return url


def _group_concat_repl(m):
    distinct = m.group(1) or ''
    expr = m.group(2).strip()
    sep = m.group(3) or "','"
    return f"STRING_AGG({distinct}{expr}, {sep})"


def _translate_sql(sql, has_params=True):
    sql = re.sub(r"datetime\(\s*'now'\s*\)", 'CURRENT_TIMESTAMP', sql, flags=re.I)
    had_ignore = bool(re.search(r'\bINSERT\s+OR\s+IGNORE\s+INTO\b', sql, flags=re.I))
    sql = re.sub(r'\bINSERT\s+OR\s+IGNORE\s+INTO\b', 'INSERT INTO', sql, flags=re.I)
    if has_params:
        # psycopg2 aplica formatação estilo %-string sempre que parâmetros são
        # passados. Isso significa que qualquer '%' literal já presente na SQL
        # (ex.: LIKE 'RUMO - %') precisa virar '%%' ANTES de traduzirmos os
        # placeholders '?' para '%s' -- senão o psycopg2 interpreta esse '%'
        # solto como mais um placeholder e quebra com "tuple index out of range".
        sql = sql.replace('%', '%%')
    sql = sql.replace('?', '%s')
    sql = re.sub(r'\bAUTOINCREMENT\b', '', sql, flags=re.I)
    sql = _GROUP_CONCAT_RE.sub(_group_concat_repl, sql)
    if had_ignore and not re.search(r'\bON\s+CONFLICT\b', sql, flags=re.I):
        sql = sql.rstrip().rstrip(';') + ' ON CONFLICT DO NOTHING'
    return sql


def _pragma_sql(table):
    table = table.strip().strip('"').strip("'")
    return """
        SELECT a.attnum - 1 AS cid,
               a.attname AS name,
               pg_catalog.format_type(a.atttypid, a.atttypmod) AS type,
               CASE WHEN a.attnotnull THEN 1 ELSE 0 END AS notnull,
               pg_catalog.pg_get_expr(d.adbin, d.adrelid) AS dflt_value,
               CASE WHEN EXISTS (
                   SELECT 1 FROM pg_index i
                   WHERE i.indrelid = a.attrelid
                     AND i.indisprimary
                     AND a.attnum = ANY(i.indkey)
               ) THEN 1 ELSE 0 END AS pk
        FROM pg_catalog.pg_attribute a
        LEFT JOIN pg_catalog.pg_attrdef d
          ON d.adrelid = a.attrelid AND d.adnum = a.attnum
        WHERE a.attrelid = %s::regclass
          AND a.attnum > 0
          AND NOT a.attisdropped
        ORDER BY a.attnum
    """, (table,)


class CursorCompat:
    def __init__(self, cur):
        self._cur = cur
        self._lastrowid = None

    @property
    def lastrowid(self):
        return self._lastrowid

    def execute(self, sql, params=None):
        m = _PRAGMA_RE.match(sql)
        if m:
            sql, params = _pragma_sql(m.group(1))
        else:
            original = sql
            sql = _translate_sql(sql, has_params=(params is not None))
            ins = _INSERT_RE.match(original)
            if ins and ' RETURNING ' not in sql.upper():
                table = ins.group(1).strip('"').lower()
                if table in _ID_TABLES:
                    sql = sql.rstrip().rstrip(';') + ' RETURNING id'
        try:
            self._cur.execute(sql, params)
        except Exception as exc:
            name = exc.__class__.__name__
            if name == 'UniqueViolation':
                raise _sqlite3.IntegrityError(str(exc)) from exc
            if name in {'OperationalError', 'UndefinedTable', 'UndefinedColumn', 'SyntaxError'}:
                raise _sqlite3.OperationalError(str(exc)) from exc
            raise
        if sql.upper().lstrip().startswith('INSERT') and 'RETURNING ID' in sql.upper():
            row = self._cur.fetchone()
            self._lastrowid = row[0] if row else None
        return self

    def executemany(self, sql, seq_of_params):
        self._cur.executemany(_translate_sql(sql, has_params=True), seq_of_params)
        self._lastrowid = None
        return self

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def fetchmany(self, size=None):
        return self._cur.fetchmany(size) if size is not None else self._cur.fetchmany()

    @property
    def rowcount(self):
        return self._cur.rowcount

    @property
    def description(self):
        return self._cur.description

    def close(self):
        return self._cur.close()

    def __iter__(self):
        return iter(self._cur)

    def __getattr__(self, name):
        return getattr(self._cur, name)


# ---------------------------------------------------------------------------
# Pool de conexões simples e resiliente para o Supabase/Supavisor.
# Reaproveita conexões já abertas em vez de criar uma nova a cada request,
# evitando esgotar o limite de conexões do pooler no plano Free.
# ---------------------------------------------------------------------------

_POOL_LOCK = threading.Lock()
_POOL = None
_POOL_URL = None
_POOL_MAXSIZE = int(os.environ.get('DB_POOL_MAXSIZE', '5'))


def _get_pool(url):
    global _POOL, _POOL_URL
    with _POOL_LOCK:
        if _POOL is None or _POOL_URL != url:
            _POOL = Queue(maxsize=_POOL_MAXSIZE)
            _POOL_URL = url
        return _POOL


def _new_psycopg2_conn(url):
    import psycopg2
    from psycopg2.extras import DictCursor
    last_exc = None
    for attempt in range(3):
        try:
            return psycopg2.connect(url, cursor_factory=DictCursor, connect_timeout=10)
        except Exception as exc:
            last_exc = exc
            time.sleep(0.5 * (attempt + 1))
    raise last_exc


def _checkout_conn(url):
    pool = _get_pool(url)
    while True:
        try:
            conn = pool.get_nowait()
        except Empty:
            return _new_psycopg2_conn(url)
        if getattr(conn, 'closed', 1) == 0:
            return conn
        # conexão morta (ex: servidor derrubou por inatividade) — descarta e tenta de novo
        try:
            conn.close()
        except Exception:
            pass


def _checkin_conn(url, conn):
    if getattr(conn, 'closed', 1) != 0:
        return
    pool = _get_pool(url)
    try:
        pool.put_nowait(conn)
    except Exception:
        try:
            conn.close()
        except Exception:
            pass


class ConnectionCompat:
    def __init__(self, conn, url=None):
        self._conn = conn
        self._url = url
        self.row_factory = None

    def cursor(self):
        return CursorCompat(self._conn.cursor())

    def execute(self, sql, params=None):
        cur = self.cursor()
        cur.execute(sql, params)
        return cur

    def executemany(self, sql, seq_of_params):
        cur = self.cursor()
        cur.executemany(sql, seq_of_params)
        return cur

    def commit(self):
        return self._conn.commit()

    def rollback(self):
        return self._conn.rollback()

    def close(self):
        # Se veio do pool (self._url definido), devolve a conexão em vez de
        # fechar de verdade. Se não tiver URL (ex: uso avulso), fecha normal.
        if self._url:
            try:
                _checkin_conn(self._url, self._conn)
            except Exception:
                try:
                    self._conn.close()
                except Exception:
                    pass
        else:
            return self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.commit()
        else:
            self.rollback()
        self.close()
        return False

    def __getattr__(self, name):
        return getattr(self._conn, name)


def connect(database=None, *args, **kwargs):
    url = os.environ.get('DATABASE_URL', '').strip()
    if not url:
        return _SQLITE_CONNECT(database, *args, **kwargs)

    url = _normalize_database_url(url)
    conn = _checkout_conn(url)
    return ConnectionCompat(conn, url)
