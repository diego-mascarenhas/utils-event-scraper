# -*- coding: utf-8 -*-
import hashlib
import re
import sqlite3
import unicodedata
from datetime import date
from pathlib import Path
from typing import Optional, Any

import config

# MySQL solo si no usamos SQLite
if not config.USE_SQLITE:
    import mysql.connector
    from mysql.connector import Error


def _remove_accents(text: str) -> str:
    """Quita tildes y otros diacríticos (á→a, é→e, ñ se mantiene como n)."""
    nfd = unicodedata.normalize("NFD", text)
    return "".join(c for c in nfd if unicodedata.category(c) != "Mn")


# Patrones para quitar fechas del nombre del evento (la fecha ya se guarda en fecha_evento)
_STRIP_DEL_AL = re.compile(
    r"^\s*del\s+\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}\s+al\s+\d{1,2}[/\-\.]\d{1,2}[/\-\.]\d{2,4}\s*[-–:]?\s*",
    re.I,
)
_STRIP_DIA_MES = re.compile(
    r"^\s*\d{1,2}\s+(?:de\s+)?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)(?:\s+de\s+\d{2,4})?\s*[-–:]?\s*",
    re.I,
)
_STRIP_SOLO_FECHA = re.compile(
    r"^\s*\d{1,2}[/\-\.]\d{1,2}([/\-\.]\d{2,4})?\s*[-–]?\s*",
)
_STRIP_DIA_GUION = re.compile(r"^\s*\d{1,2}\s*[-–]\s*", re.I)


def _strip_dates_from_title(titulo: str) -> str:
    """Quita del titulo prefijos que son solo fechas (evita duplicar la fecha en el nombre)."""
    if not titulo or not titulo.strip():
        return titulo
    s = titulo.strip()
    for pattern in (_STRIP_DEL_AL, _STRIP_DIA_MES, _STRIP_SOLO_FECHA, _STRIP_DIA_GUION):
        s = pattern.sub("", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _clean_text(val: Optional[str], max_len: int = 0) -> str:
    """Normaliza texto para guardar: strip, sin tildes, NFC, espacios colapsados."""
    if val is None:
        return ""
    s = str(val).strip()
    s = _remove_accents(s)
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"\s+", " ", s)
    if max_len and len(s) > max_len:
        s = s[:max_len]
    return s


def _date_to_str(d: Optional[date]) -> Optional[str]:
    """Fecha a string YYYY-MM-DD para guardar bien en BD."""
    if d is None:
        return None
    if isinstance(d, date):
        return d.strftime("%Y-%m-%d")
    return None


def _ensure_sqlite_db():
    Path(config.SQLITE_PATH).parent.mkdir(parents=True, exist_ok=True)
    schema_path = Path(__file__).resolve().parent.parent / "db" / "schema_sqlite.sql"
    conn = sqlite3.connect(config.SQLITE_PATH)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(schema_path.read_text(encoding="utf-8"))
        conn.commit()
    finally:
        conn.close()


def _migrate_hora_evento_sqlite(conn: sqlite3.Connection):
    """Añade columna hora_evento si no existe (BD ya creadas)."""
    try:
        info = conn.execute("PRAGMA table_info(eventos)").fetchall()
        # info: (cid, name, type, notnull, default_value, pk)
        if any(row[1] == "hora_evento" for row in info):
            return
        conn.execute("ALTER TABLE eventos ADD COLUMN hora_evento VARCHAR(50)")
        conn.commit()
    except Exception:
        pass


def _migrate_hashes_sqlite(conn: sqlite3.Connection):
    """Una sola vez: hash por titulo+url; por cada (titulo,url) queda una fila (preferir con fecha)."""
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS _schema_version (v INTEGER DEFAULT 0)")
        conn.execute("INSERT OR IGNORE INTO _schema_version (v) VALUES (0)")
        if conn.execute("SELECT v FROM _schema_version LIMIT 1").fetchone()[0] >= 2:
            return
        rows = conn.execute(
            "SELECT id, titulo, url_evento, fecha_evento FROM eventos ORDER BY fecha_evento IS NULL, id"
        ).fetchall()
        by_key = {}
        for id_, titulo, url_evento, fecha in rows:
            key = (titulo or "", url_evento or "")
            if key not in by_key:
                by_key[key] = (id_, fecha)
            else:
                prev_id, prev_fecha = by_key[key]
                if fecha and not prev_fecha:
                    conn.execute("DELETE FROM eventos WHERE id = ?", (prev_id,))
                    by_key[key] = (id_, fecha)
                else:
                    conn.execute("DELETE FROM eventos WHERE id = ?", (id_,))
        for (titulo, url_evento), (id_, _) in by_key.items():
            conn.execute("UPDATE eventos SET hash_identificador = ? WHERE id = ?", (make_hash(titulo, url_evento), id_))
        conn.execute("UPDATE _schema_version SET v = 2")
        conn.commit()
    except Exception:
        pass


def get_connection():
    if config.USE_SQLITE:
        _ensure_sqlite_db()
        conn = sqlite3.connect(config.SQLITE_PATH)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        _migrate_hora_evento_sqlite(conn)
        _migrate_hashes_sqlite(conn)
        return conn
    return mysql.connector.connect(
        host=config.MYSQL_HOST,
        port=config.MYSQL_PORT,
        database=config.MYSQL_DATABASE,
        user=config.MYSQL_USER,
        password=config.MYSQL_PASSWORD,
        charset="utf8mb4",
        collation="utf8mb4_unicode_ci",
    )


def make_hash(titulo: str, url_evento: Optional[str], _fecha_ignorada: Optional[date] = None) -> str:
    """Identificador único del evento por título + URL (así podemos actualizar la fecha después)."""
    raw = f"{titulo}|{url_evento or ''}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _param(cursor) -> str:
    return "?" if isinstance(cursor, sqlite3.Cursor) else "%s"


def get_fuente_id_by_url(cursor, url_agenda: str) -> Optional[int]:
    p = _param(cursor)
    cursor.execute(
        f"SELECT id FROM fuentes WHERE url_agenda = {p} AND activo = 1 LIMIT 1",
        (url_agenda[:500],),
    )
    row = cursor.fetchone()
    return row[0] if row else None


def insert_evento(
    cursor,
    id_fuente: int,
    titulo: str,
    descripcion: Optional[str],
    fecha_evento: Optional[date],
    fecha_fin_evento: Optional[date],
    url_evento: Optional[str],
    lugar: Optional[str],
    hora_evento: Optional[str] = None,
) -> bool:
    # Limpieza y normalización para guardar bien en BD (quitar fechas del nombre)
    titulo_clean = _clean_text(_strip_dates_from_title(titulo or ""), 500)
    if not titulo_clean:
        return False
    descripcion_clean = _clean_text(descripcion, 65535)
    url_clean = _clean_text(url_evento, 1000)
    lugar_clean = _clean_text(lugar, 255)
    hora_clean = _clean_text(hora_evento, 50) or None
    fecha_str = _date_to_str(fecha_evento)
    fecha_fin_str = _date_to_str(fecha_fin_evento) if fecha_fin_evento else None

    h = make_hash(titulo_clean, url_clean or None)
    p = _param(cursor)
    try:
        if config.USE_SQLITE:
            cursor.execute(
                f"""
                INSERT INTO eventos (id_fuente, titulo, descripcion, fecha_evento, fecha_fin_evento, url_evento, lugar, hora_evento, hash_identificador)
                VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
                ON CONFLICT(hash_identificador) DO UPDATE SET
                    fecha_evento = COALESCE(excluded.fecha_evento, fecha_evento),
                    fecha_fin_evento = COALESCE(excluded.fecha_fin_evento, fecha_fin_evento),
                    descripcion = COALESCE(excluded.descripcion, descripcion),
                    lugar = COALESCE(excluded.lugar, lugar),
                    hora_evento = COALESCE(excluded.hora_evento, hora_evento),
                    actualizado_en = CURRENT_TIMESTAMP
                """,
                (
                    id_fuente,
                    titulo_clean,
                    descripcion_clean or None,
                    fecha_str,
                    fecha_fin_str,
                    url_clean or None,
                    lugar_clean or None,
                    hora_clean,
                    h,
                ),
            )
            return True
        cursor.execute(
            f"""
            INSERT INTO eventos (id_fuente, titulo, descripcion, fecha_evento, fecha_fin_evento, url_evento, lugar, hora_evento, hash_identificador)
            VALUES ({p}, {p}, {p}, {p}, {p}, {p}, {p}, {p}, {p})
            ON DUPLICATE KEY UPDATE
                fecha_evento = COALESCE(VALUES(fecha_evento), fecha_evento),
                fecha_fin_evento = COALESCE(VALUES(fecha_fin_evento), fecha_fin_evento),
                hora_evento = COALESCE(VALUES(hora_evento), hora_evento),
                actualizado_en = CURRENT_TIMESTAMP
            """,
            (
                id_fuente,
                titulo_clean,
                descripcion_clean or None,
                fecha_str,
                fecha_fin_str,
                url_clean or None,
                lugar_clean or None,
                hora_clean,
                h,
            ),
        )
        return True
    except Exception as e:
        if config.USE_SQLITE and "UNIQUE constraint" in str(e):
            return False
        if not config.USE_SQLITE and getattr(e, "errno", None) == 1062:
            return False
        raise


def get_fuentes_activas(cursor):
    cursor.execute("SELECT id, nombre, url_agenda FROM fuentes WHERE activo = 1 ORDER BY id")
    return cursor.fetchall()


def borrar_todos_eventos(conn):
    """Borra todos los eventos de la tabla. Se llama al inicio de cada ejecución del scraper."""
    cursor = conn.cursor()
    try:
        cursor.execute("DELETE FROM eventos")
        conn.commit()
        return cursor.rowcount
    finally:
        cursor.close()
