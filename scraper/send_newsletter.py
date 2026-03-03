# -*- coding: utf-8 -*-
"""
Envía por correo los eventos de los próximos 15 días.
Pensado para ejecutarse cada semana tras el scraper (p. ej. jueves 17:00).
Configura SMTP en .env (Gmail: usa contraseña de aplicación).
"""
import os
import re
import smtplib
import sqlite3
import sys
from datetime import datetime, timedelta
from typing import Optional
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

import config

DB_PATH = config.SQLITE_PATH if config.USE_SQLITE else None
if not DB_PATH or not config.USE_SQLITE:
    print("Este script solo funciona con SQLite (USE_SQLITE=1 en .env).", file=sys.stderr)
    sys.exit(1)

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
FROM_EMAIL = (os.getenv("EMAIL_FROM", "").strip() or SMTP_USER)
FROM_NAME = os.getenv("EMAIL_FROM_NAME", "Eventos Asturias")
# Asunto por defecto: se puede sobreescribir con EMAIL_SUBJECT en .env
_DEFAULT_SUBJECT = "Eventos de negocio y emprendimiento en Asturias - Próximos 15 días"


def format_fecha(fecha):
    if not fecha:
        return "Fecha por confirmar"
    try:
        from datetime import datetime
        d = datetime.strptime(fecha[:10], "%Y-%m-%d")
        return d.strftime("%d/%m/%Y")
    except Exception:
        return str(fecha)


# Patrones para limpiar títulos (ruido de las webs)
_RE_LEADING_DIA_MES = re.compile(
    r"^\s*\d{1,2}\s+(?:de\s+)?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)(?:\s+de\s+\d{2,4})?\s*[-–:]?\s*",
    re.I,
)
_RE_PROXIMOS_AGENDA = re.compile(
    r"^(?:Proximos\s+eventos\s+Agenda\s+completa\s*)?(?:\d{1,2}\s+(?:de\s+)?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)\s*)?",
    re.I,
)
_RE_BUSCADOR_FILTROS = re.compile(
    r"^Buscador\s+de\s+agenda\s+Filtros\s+.*?Resultados:\s*\d+\s*PROXIMOS\s+EVENTOS\s*",
    re.I | re.DOTALL,
)
_RE_TRAILING_FECHA = re.compile(r"\s+Fecha:\s*\d{1,2}/\d{1,2}/\d{2,4}\s*$", re.I)
_RE_LEADING_HORA = re.compile(r"^\s*\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}\s+", re.I)
_RE_LEADING_FECHA_SLASH = re.compile(r"^\s*\d{1,2}/\d{1,2}/\d{2,4}\s*[·\-–]\s*", re.I)
# Ruido que puede aparecer en medio del título (bloque "Próximos eventos Agenda completa 19 febrero ...")
_RE_PROXIMOS_AGENDA_EN_MEDIO = re.compile(
    r"\s*Proximos\s+eventos\s+Agenda\s+completa\s*(\d{1,2}\s+(?:de\s+)?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)\s*)?",
    re.I,
)
# Sufijo tipo " 19-02-2026" al final del título
_RE_TRAILING_FECHA_GUION = re.compile(r"\s+\d{1,2}-\d{1,2}-\d{2,4}\s*$")


def clean_title_for_display(titulo: str) -> str:
    """Quita del título ruido: fechas al inicio, texto de agenda (también en medio), 'Fecha: DD/MM/YYYY' al final."""
    if not titulo or not titulo.strip():
        return titulo
    s = titulo.strip()
    s = _RE_LEADING_FECHA_SLASH.sub("", s)
    s = _RE_LEADING_DIA_MES.sub("", s)
    s = _RE_PROXIMOS_AGENDA.sub("", s)
    s = _RE_BUSCADOR_FILTROS.sub("", s)
    s = _RE_TRAILING_FECHA.sub("", s)
    # Quitar "Proximos eventos Agenda completa 19 febrero" (y variantes) en cualquier parte del título
    s = _RE_PROXIMOS_AGENDA_EN_MEDIO.sub(" ", s)
    s = _RE_TRAILING_FECHA_GUION.sub("", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s or titulo.strip()


def _normalize_title_for_dedup(titulo: str) -> str:
    """Título normalizado para deduplicar (sin tildes, minúsculas, sin espacios extra)."""
    s = clean_title_for_display(titulo).lower()
    s = re.sub(r"\s+", " ", s).strip()[:80]
    return s


def clean_description_snippet(desc: str, titulo: str, max_len: int = 180) -> Optional[str]:
    """Devuelve un fragmento útil de la descripción o None si es ruido (menús, filtros, repetición del título)."""
    if not desc or not desc.strip():
        return None
    d = desc.strip()
    # No mostrar si parece contenido de página (buscador, filtros, resultados)
    if re.search(r"Buscador\s+de\s+agenda|Filtros\s+Texto\s+Libre|Ano\s+--\s+\d{4}|Mes\s+--\s+", d, re.I):
        return None
    if re.match(r"^Resultados:\s*\d+\s*PROXIMOS", d, re.I):
        return None
    # No mostrar si es el bloque "Próximos eventos Agenda completa ..." (lista de eventos de la web)
    if "Proximos eventos" in d and "Agenda completa" in d:
        return None
    # Tampoco si repite muchas fechas tipo "19 febrero ... 24 febrero" (listado de agenda)
    if len(re.findall(r"\d{1,2}\s+(?:de\s+)?(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)", d, re.I)) >= 2:
        return None
    d = _RE_LEADING_HORA.sub("", d)
    # Quitar repetición del título al inicio
    titulo_short = (titulo or "")[:60].strip()
    if titulo_short and d.startswith(titulo_short):
        d = d[len(titulo_short):].strip().lstrip(".-: \t")
    if len(d) > max_len:
        d = d[:max_len].rstrip() + "…"
    d = re.sub(r"\s+", " ", d).strip()
    return d if len(d) >= 15 else None


def deduplicate_eventos(eventos: list) -> list:
    """Elimina duplicados por (url, fecha) y por (título normalizado, fecha). Se queda la primera ocurrencia."""
    seen_url = set()
    seen_title = set()
    out = []
    for e in eventos:
        url = (e.get("url_evento") or "").strip()
        fecha = str(e.get("fecha_evento") or "")[:10]
        titulo_norm = _normalize_title_for_dedup(e.get("titulo") or "")
        key_url = (url or titulo_norm, fecha)
        key_title = (titulo_norm, fecha)
        if key_url in seen_url or key_title in seen_title:
            continue
        seen_url.add(key_url)
        seen_title.add(key_title)
        out.append(e)
    return out


def format_fecha_hora(fecha_val, hora_evento: Optional[str] = None) -> str:
    """Fecha en dd/mm/yyyy; si hay hora, añade ', 9:30' o ', 9:30 - 11:00'. Todo para mostrar en negrita."""
    fecha = format_fecha(fecha_val)
    hora = (hora_evento or "").strip()
    if hora:
        return f"{fecha}, {hora}"
    return fecha


# Un emoji fijo por fuente (organización): así los de Oviedo tienen uno, La Curtidora otro, etc.
_EMOJI_POR_FUENTE = {
    "Cámara Oviedo": "🏛️",
    "Oviedo Emprende": "📅",
    "Cámara Gijón": "🏢",
    "Gijón Impulsa": "🌱",
    "La Curtidora": "🎪",
    "Club Calidad": "⭐",
    "Innovasturias": "🚀",
    "IDEPA": "💼",
    "CEEI": "🔗",
    "ASATA": "📢",
    "Empresas de Asturias": "🏭",
    "Empresas de Asturias - Agenda": "📋",
    "El Referente": "💡",
    "Instagram (ellassonvitamina)": "📸",
}
_EMOJI_DEFAULT = "📌"


def _emoji_para_fuente(fuente: str) -> str:
    """Devuelve el emoji asignado a esta fuente/organización."""
    if not fuente:
        return _EMOJI_DEFAULT
    return _EMOJI_POR_FUENTE.get(fuente.strip(), _EMOJI_DEFAULT)


def build_html(eventos, titulo_semana: str):
    items = []
    for e in eventos:
        fuente_nombre = e.get("fuente") or ""
        emoji = _emoji_para_fuente(fuente_nombre)
        fecha_hora = format_fecha_hora(e["fecha_evento"], e.get("hora_evento"))
        raw_titulo = e.get("titulo") or ""
        titulo = clean_title_for_display(raw_titulo)
        titulo = titulo.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        url_raw = (e.get("url_evento") or "").strip()
        url_esc = url_raw.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
        # Solo enlace si hay URL válida (evitar links vacíos, rotos o javascript:)
        if url_raw and (url_raw.startswith("http://") or url_raw.startswith("https://")):
            titulo_con_link = f'<a href="{url_esc}" style="color:#166;text-decoration:none;">{titulo}</a>'
        else:
            titulo_con_link = titulo
        fuente = (e.get("fuente") or "").replace("&", "&amp;").replace("<", "&lt;")
        lugar_str = (e.get("lugar") or "")
        lugar = ""
        if lugar_str:
            lugar = " · " + str(lugar_str).replace("&", "&amp;").replace("<", "&lt;")
        desc = ""
        snippet = clean_description_snippet(e.get("descripcion") or "", raw_titulo)
        if snippet:
            d = snippet.replace("&", "&amp;").replace("<", "&lt;")
            desc = f'<p style="margin:0.35em 0 0 0;color:#555;font-size:0.9em;line-height:1.4;">{d}</p>'
        items.append(
            f'<li style="margin-bottom:1.75em;padding-bottom:1.25em;border-bottom:1px solid #eee;line-height:1.5;">'
            f'{emoji} <strong>{fecha_hora}</strong> · {titulo_con_link} '
            f'<span style="color:#666;">({fuente}){lugar}</span>{desc}</li>'
        )
    body = "\n".join(items)
    return f"""<!DOCTYPE html>
<html>
<head><meta charset="UTF-8"><title>Eventos Asturias</title></head>
<body style="font-family:Segoe UI,Arial,sans-serif;max-width:640px;margin:0 auto;padding:1.5em;">
<h1 style="color:#333;">Eventos de negocio, emprendimiento y tecnología en Asturias</h1>
<p style="margin-bottom:1.5em;">{titulo_semana}</p>
<ul style="list-style:none;padding:0;margin:0;">
{body}
</ul>
<p style="color:#666;font-size:0.85em;margin-top:1.5em;">Generado automáticamente. Próximos 15 días.</p>
</body>
</html>"""


def _ensure_hora_evento_column(conn):
    """Añade columna hora_evento si no existe (BD creada antes del cambio)."""
    try:
        info = conn.execute("PRAGMA table_info(eventos)").fetchall()
        if not any(row[1] == "hora_evento" for row in info):
            conn.execute("ALTER TABLE eventos ADD COLUMN hora_evento VARCHAR(50)")
            conn.commit()
    except Exception:
        pass


def main():
    preview_only = "--preview" in sys.argv or "-p" in sys.argv
    hoy = datetime.now().date()
    fin_15 = hoy + timedelta(days=15)
    titulo_semana = f"Eventos de los próximos 15 días (del {hoy.strftime('%d/%m/%Y')} al {fin_15.strftime('%d/%m/%Y')})."

    conn = sqlite3.connect(DB_PATH)
    _ensure_hora_evento_column(conn)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("""
        SELECT e.titulo, e.descripcion, e.fecha_evento, e.fecha_fin_evento, e.url_evento, e.lugar, e.hora_evento, f.nombre AS fuente
        FROM eventos e
        JOIN fuentes f ON f.id = e.id_fuente
        WHERE e.fecha_evento IS NOT NULL
          AND date(e.fecha_evento) >= date(?)
          AND date(e.fecha_evento) <= date(?)
        ORDER BY e.fecha_evento ASC, f.nombre ASC, e.titulo
    """, (hoy.isoformat(), fin_15.isoformat()))
    eventos = [dict(row) for row in cur.fetchall()]
    eventos = deduplicate_eventos(eventos)

    if preview_only:
        html = build_html(eventos, titulo_semana)
        out_path = Path(DB_PATH).parent.parent / "preview_newsletter.html"
        out_path.write_text(html, encoding="utf-8")
        print("Vista previa guardada en:", out_path.resolve())
        print("Abre ese archivo en el navegador para ver el correo.")
        conn.close()
        return

    cur.execute("SELECT email FROM destinatarios WHERE activo = 1")
    destinatarios = [row[0] for row in cur.fetchall()]
    if not destinatarios:
        print("No hay destinatarios activos.", file=sys.stderr)
        conn.close()
        return
    if not SMTP_USER or not SMTP_PASSWORD:
        print("Configura SMTP_USER y SMTP_PASSWORD en .env (Gmail: contraseña de aplicación).", file=sys.stderr)
        print("Eventos próximos 15 días:", len(eventos), "| Destinatarios:", destinatarios)
        conn.close()
        return

    subject = os.getenv("EMAIL_SUBJECT", "").strip() or _DEFAULT_SUBJECT
    html = build_html(eventos, titulo_semana)
    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as smtp:
            smtp.starttls()
            smtp.login(SMTP_USER, SMTP_PASSWORD)
            for to in destinatarios:
                msg = MIMEMultipart("alternative")
                msg["Subject"] = subject
                msg["From"] = f"{FROM_NAME} <{FROM_EMAIL}>"
                msg["To"] = to
                msg.attach(MIMEText(html, "html", "utf-8"))
                smtp.sendmail(FROM_EMAIL, to, msg.as_string())
        cur.execute("INSERT INTO envios_realizados (eventos_incluidos, destinatarios) VALUES (?, ?)", (len(eventos), len(destinatarios)))
        conn.commit()
        print(f"Enviado a {len(destinatarios)} destinatarios. Eventos próximos 15 días: {len(eventos)}.")
    except Exception as e:
        print(f"Error enviando: {e}", file=sys.stderr)
        sys.exit(1)
    finally:
        conn.close()


if __name__ == "__main__":
    main()
