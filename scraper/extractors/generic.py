# -*- coding: utf-8 -*-
import json
import re
from datetime import date, datetime
from typing import List, Optional
from urllib.parse import urljoin, urlparse

import dateparser
from bs4 import BeautifulSoup

from .base import EventoDict, is_valid_event_title

# Patrones para fecha en texto (español)
_FECHA_DD_MM_YYYY = re.compile(r"(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{4})")
_FECHA_DE_MES = re.compile(r"(\d{1,2})\s+de\s+(\w+)\s+(?:de\s+)?(\d{4})?", re.I)


def _parse_fecha(texto: Optional[str]) -> Optional[date]:
    if not texto or not str(texto).strip():
        return None
    try:
        dt = dateparser.parse(str(texto).strip(), languages=["es"])
        if dt:
            return dt.date()
    except Exception:
        pass
    return None


def _extract_hora_from_iso(dt_str: Optional[str]) -> Optional[str]:
    """De una fecha ISO con hora (ej. 2026-02-19T09:30:00) devuelve '9:30'."""
    if not dt_str or "T" not in str(dt_str):
        return None
    try:
        # Quitar zona horaria para simplificar
        s = str(dt_str).split("+")[0].split("Z")[0].strip()
        if "T" not in s:
            return None
        _, time_part = s.split("T", 1)
        if not time_part or ":" not in time_part:
            return None
        parts = time_part.split(":")
        h, m = int(parts[0]), int(parts[1]) if len(parts) > 1 else 0
        return f"{h}:{m:02d}"
    except (ValueError, IndexError):
        return None


def _format_hora_rango(start_iso: Optional[str], end_iso: Optional[str]) -> Optional[str]:
    """Si start/end tienen hora, devuelve '9:30' o '9:30 - 11:00'."""
    h_start = _extract_hora_from_iso(start_iso)
    h_end = _extract_hora_from_iso(end_iso)
    if h_start and h_end and h_start != h_end:
        return f"{h_start} - {h_end}"
    return h_start or h_end


def _normalize_jsonld_location(loc) -> Optional[str]:
    """Extrae nombre del lugar desde JSON-LD (puede ser dict con name/address o string)."""
    if not loc:
        return None
    if isinstance(loc, dict):
        return (loc.get("name") or loc.get("address") or "").strip()[:255] or None
    return str(loc).strip()[:255] or None


def _text(soup_element, max_len: int = 2000) -> str:
    if soup_element is None:
        return ""
    t = soup_element.get_text(separator=" ", strip=True)
    return (t or "")[:max_len]


def _extract_fecha_from_text(texto: str) -> Optional[date]:
    """Extrae fecha de un texto (dd/mm/yyyy o 'X de febrero de 2026')."""
    if not texto or not texto.strip():
        return None
    m = _FECHA_DD_MM_YYYY.search(texto)
    if m:
        try:
            from datetime import datetime
            return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))).date()
        except Exception:
            pass
    m = _FECHA_DE_MES.search(texto)
    if m:
        dia, mes, anio = m.group(1), m.group(2), m.group(3) or "2026"
        return _parse_fecha("{} {} {}".format(dia, mes, anio))
    return _parse_fecha(texto)


def _mejor_titulo_del_bloque(block) -> str:
    """Elige el nombre del evento dentro del bloque: prioriza titulos que parecen nombre de evento (no hora ni etiqueta)."""
    candidates = []
    for tag in ["h1", "h2", "h3", "h4"]:
        for el in block.find_all(tag):
            t = _text(el).strip()[:500]
            if t:
                candidates.append(t)
    for a in block.find_all("a", href=True):
        if (a.get("href") or "").strip().startswith("#"):
            continue
        t = _text(a).strip()[:500]
        if t:
            candidates.append(t)
    validas = [c for c in candidates if is_valid_event_title(c)]
    if validas:
        return max(validas, key=len)
    if candidates:
        return max(candidates, key=len)
    return ""


def _extract_lugar_from_block(block) -> Optional[str]:
    """Busca en el bloque el lugar/sede/venue donde se hace el evento."""
    if block is None:
        return None
    # Clases típicas de ubicación
    for sel in [
        "[class*='location']", "[class*='venue']", "[class*='lugar']",
        "[class*='sede']", "[class*='place']", "[class*='address']",
        "[class*='donde']", "[class*='ubicacion']", "[itemprop='address']",
        ".event-location", ".event-place", ".event-venue",
    ]:
        try:
            el = block.select_one(sel)
            if el:
                t = _text(el)[:255].strip()
                if t and len(t) > 2 and t.lower() not in ("n/a", "por determinar", "por confirmar"):
                    return t
        except Exception:
            continue
    # Texto tipo "Lugar: X" / "Sede: X" / "En: X"
    texto = _text(block)
    for pref in (r"lugar\s*:\s*([^\n|\.]+)", r"sede\s*:\s*([^\n|\.]+)", r"en\s+([A-ZÁÉÍÓÚÑa-záéíóúñ][^\n|\.]{3,50})"):
        m = re.search(pref, texto, re.I)
        if m:
            t = m.group(1).strip()[:255]
            if t:
                return t
    return None


def _extract_jsonld_events(soup: BeautifulSoup, page_url: str) -> List[EventoDict]:
    events = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string)
            if isinstance(data, dict):
                data = [data]
            if not isinstance(data, list):
                continue
            for item in data:
                if item.get("@type") == "Event" or "Event" in item.get("@type", []):
                    name = item.get("name") or item.get("title")
                    if not name:
                        continue
                    start = item.get("startDate")
                    end = item.get("endDate")
                    hora = _format_hora_rango(start, end)
                    events.append(
                        EventoDict(
                            titulo=str(name)[:500],
                            descripcion=(item.get("description") or "")[:5000] or None,
                            fecha_evento=_parse_fecha(start) if start else None,
                            fecha_fin_evento=_parse_fecha(end) if end else None,
                            url_evento=item.get("url") or page_url,
                            lugar=_normalize_jsonld_location(item.get("location")),
                            hora_evento=hora,
                        )
                    )
        except (json.JSONDecodeError, TypeError, KeyError):
            continue
    return events


def _extract_from_semantic_html(soup: BeautifulSoup, page_url: str) -> List[EventoDict]:
    events = []
    base = f"{urlparse(page_url).scheme}://{urlparse(page_url).netloc}"

    selectors = [
        "article",
        "[class*='event']",
        "[class*='agenda']",
        "[class*='actividad']",
        ".evento",
        ".event",
        ".agenda-item",
        ".event-list-item",
        "li.event",
    ]
    seen_titles = set()
    for sel in selectors:
        for block in soup.select(sel):
            titulo = _mejor_titulo_del_bloque(block)
            if not titulo or len(titulo) < 5 or titulo in seen_titles:
                continue
            time_el = block.find("time") or block.find(attrs={"datetime": True})
            fecha = None
            hora = None
            if time_el and time_el.get("datetime"):
                dt_val = time_el["datetime"]
                fecha = _parse_fecha(dt_val)
                hora = _extract_hora_from_iso(dt_val)
            if not fecha and time_el:
                fecha = _parse_fecha(_text(time_el))
            if not fecha:
                fecha = _extract_fecha_from_text(_text(block))
            link = block.find("a", href=True)
            url_evento = urljoin(base, link["href"]) if link else page_url
            lugar = _extract_lugar_from_block(block)
            desc = _text(block)[:2000] if block else ""
            if titulo and titulo not in seen_titles:
                seen_titles.add(titulo)
                events.append(
                    EventoDict(
                        titulo=titulo,
                        descripcion=desc or None,
                        fecha_evento=fecha,
                        url_evento=url_evento,
                        lugar=lugar,
                        hora_evento=hora,
                    )
                )
    return events


def _extract_from_tables_or_lists(soup: BeautifulSoup, page_url: str) -> List[EventoDict]:
    events = []
    base = f"{urlparse(page_url).scheme}://{urlparse(page_url).netloc}"
    for table in soup.find_all("table"):
        for row in table.find_all("tr")[1:]:
            cells = row.find_all(["td", "th"])
            if len(cells) < 2:
                continue
            fecha = _parse_fecha(_text(cells[0])) or _extract_fecha_from_text(_text(cells[0]))
            titulo_el = cells[1].find("a") or cells[1]
            titulo = _text(titulo_el)[:500].strip()
            if not titulo:
                continue
            if not is_valid_event_title(titulo):
                for c in cells:
                    if c is titulo_el:
                        continue
                    alt = _text(c).strip()[:500]
                    if alt and is_valid_event_title(alt):
                        titulo = alt
                        break
                else:
                    continue
            link = cells[1].find("a", href=True)
            url_evento = urljoin(base, link["href"]) if link else page_url
            lugar = _text(cells[2]).strip()[:255] if len(cells) > 2 else None
            if not lugar:
                lugar = _extract_lugar_from_block(row)
            events.append(
                EventoDict(
                    titulo=titulo,
                    descripcion=None,
                    fecha_evento=fecha,
                    url_evento=url_evento,
                    lugar=lugar or None,
                )
            )
    return events


def extract_generic(soup: BeautifulSoup, page_url: str) -> List[EventoDict]:
    """Extrae eventos: primero JSON-LD, luego HTML semántico y tablas."""
    out = []
    seen = set()

    for e in _extract_jsonld_events(soup, page_url):
        key = (e.titulo[:100], e.fecha_evento)
        if key not in seen:
            seen.add(key)
            out.append(e)

    for e in _extract_from_semantic_html(soup, page_url):
        key = (e.titulo[:100], e.fecha_evento)
        if key not in seen:
            seen.add(key)
            out.append(e)

    for e in _extract_from_tables_or_lists(soup, page_url):
        key = (e.titulo[:100], e.fecha_evento)
        if key not in seen:
            seen.add(key)
            out.append(e)

    return out
