# -*- coding: utf-8 -*-
"""
Scraper de eventos de negocio/emprendimiento/tecnología en Asturias.
Usa Selenium por defecto para cargar el JavaScript de las agendas y guardar las fechas en la BD.
Ejecutar cada jueves a las 17:00 (cron).
"""
import sys
from urllib.parse import urlparse

# Para que la salida se vea en la consola al ejecutar con doble clic o desde Programador de tareas
try:
    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=True)
    if sys.stderr and hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(line_buffering=True)
except Exception:
    pass

import requests
from bs4 import BeautifulSoup

import config
from db import get_connection, get_fuentes_activas, insert_evento, borrar_todos_eventos
from extractors import get_extractor_for_url
from extractors.base import EventoDict, is_valid_event_title
from extractors.instagram import extract_instagram_events


def scrape_instagram(conn, id_fuente: int, nombre: str, url_agenda: str) -> int:
    """Rastrea un perfil de Instagram con instaloader y guarda los posts como eventos."""
    eventos = extract_instagram_events(url_agenda)
    if not isinstance(eventos, list):
        eventos = []
    inserted = 0
    cursor = conn.cursor()
    try:
        for e in eventos:
            if not e.titulo or len(e.titulo.strip()) < 2:
                continue
            if not is_valid_event_title(e.titulo):
                continue
            lugar = (e.lugar or "").strip() or nombre
            if insert_evento(
                cursor,
                id_fuente=id_fuente,
                titulo=e.titulo,
                descripcion=e.descripcion,
                fecha_evento=e.fecha_evento,
                fecha_fin_evento=e.fecha_fin_evento,
                url_evento=e.url_evento,
                lugar=lugar,
                hora_evento=getattr(e, "hora_evento", None),
            ):
                inserted += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
    return inserted


def fetch_url(url: str) -> str | None:
    """Obtiene el HTML: con Selenium si USE_SELENIUM=1 (para que carguen fechas en todas las páginas)."""
    if getattr(config, "USE_SELENIUM", False):
        try:
            from fetch_selenium import fetch_html
            html = fetch_html(url)
            if html:
                return html
        except Exception as e:
            print(f"Selenium falló ({url}), intentando con requests: {e}", file=sys.stderr)
    try:
        r = requests.get(
            url,
            headers={"User-Agent": config.USER_AGENT},
            timeout=config.REQUEST_TIMEOUT,
            allow_redirects=True,
        )
        r.raise_for_status()
        r.encoding = r.apparent_encoding or "utf-8"
        return r.text
    except Exception as e:
        print(f"Error fetching {url}: {e}", file=sys.stderr)
        return None


def scrape_fuente(conn, id_fuente: int, nombre: str, url_agenda: str) -> int:
    html = fetch_url(url_agenda)
    if not html:
        return 0
    soup = BeautifulSoup(html, "lxml")
    extractor = get_extractor_for_url(url_agenda)
    eventos = extractor(soup, url_agenda)
    if not isinstance(eventos, list):
        eventos = []
    inserted = 0
    cursor = conn.cursor()
    try:
        for e in eventos:
            if not e.titulo or not is_valid_event_title(e.titulo):
                continue
            lugar = (e.lugar or "").strip() or nombre
            if insert_evento(
                cursor,
                id_fuente=id_fuente,
                titulo=e.titulo,
                descripcion=e.descripcion,
                fecha_evento=e.fecha_evento,
                fecha_fin_evento=e.fecha_fin_evento,
                url_evento=e.url_evento,
                lugar=lugar,
                hora_evento=getattr(e, "hora_evento", None),
            ):
                inserted += 1
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
    return inserted


def main():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        fuentes = get_fuentes_activas(cursor)
        cursor.close()
        if not fuentes:
            print("No hay fuentes activas. Ejecuta el esquema SQL (db/schema_sqlite.sql) para insertar las webs.", flush=True)
            return
        deleted = borrar_todos_eventos(conn)
        print(f"Eventos anteriores borrados: {deleted}", flush=True)
        total = 0
        for id_fuente, nombre, url_agenda in fuentes:
            domain = urlparse(url_agenda).netloc
            if "instagram.com" in domain.lower():
                print(f"Rastreando: {nombre} ({url_agenda})", flush=True)
                n = scrape_instagram(conn, id_fuente, nombre, url_agenda)
                total += n
                print(f"  -> {n} eventos nuevos", flush=True)
                continue
            print(f"Rastreando: {nombre} ({url_agenda})", flush=True)
            n = scrape_fuente(conn, id_fuente, nombre, url_agenda)
            total += n
            print(f"  -> {n} eventos nuevos", flush=True)
        print(f"Total eventos nuevos insertados: {total}", flush=True)
    finally:
        conn.close()
        if getattr(config, "USE_SELENIUM", False):
            try:
                from fetch_selenium import close_driver
                close_driver()
            except Exception:
                pass


if __name__ == "__main__":
    main()
