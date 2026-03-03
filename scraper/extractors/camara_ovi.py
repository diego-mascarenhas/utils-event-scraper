# -*- coding: utf-8 -*-
"""
Cámara Oviedo: la agenda tiene bloques "Eventos para 17 febrero" y debajo los títulos.
Extraemos la fecha de ese encabezado y la asignamos a cada evento hasta el siguiente encabezado.
"""
import re
from typing import List
from urllib.parse import urljoin, urlparse

import dateparser
from bs4 import BeautifulSoup

from .base import EventoDict
from .generic import _text


def _parse_fecha_es(texto: str):
    if not texto or not texto.strip():
        return None
    t = texto.strip()
    # "Eventos para 26 enero" -> extraer 26 y enero, añadir año
    m = re.search(r"(?:eventos\s+para\s+)?(\d{1,2})\s+(?:de\s+)?(\w+)", t, re.I)
    if m:
        dia, mes = m.group(1), m.group(2)
        try:
            dt = dateparser.parse("{} {} 2026".format(dia, mes), languages=["es"])
            if dt:
                return dt.date()
        except Exception:
            pass
    try:
        dt = dateparser.parse(t, languages=["es"])
        if dt:
            return dt.date()
    except Exception:
        pass
    return None


def extract_camara_ovi(soup: BeautifulSoup, page_url: str) -> List[EventoDict]:
    events = []
    base = f"{urlparse(page_url).scheme}://{urlparse(page_url).netloc}"
    skip_titles = ("evento de todo el día", "formación on line", "on-live")

    # Enlaces a eventos: /events/
    event_links = soup.find_all("a", href=re.compile(r"/events/"))
    for link in event_links:
        href = link.get("href")
        if not href or "#" in href:
            continue
        titulo = _text(link).strip()
        if len(titulo) < 5 or titulo.lower() in skip_titles or re.match(r"^\d{2}:\d{2}\s*-\s*\d{2}:\d{2}$", titulo):
            continue
        url_evento = urljoin(base, href)
        fecha = None
        parent = link
        for _ in range(25):
            if parent is None:
                break
            prev = parent.find_previous(class_=re.compile(r"mec-table-side-title", re.I))
            if prev:
                t = _text(prev).strip()
                if "eventos para" in t.lower():
                    fecha = _parse_fecha_es(t)
                    break
            parent = parent.parent
        # Lugar y hora: en Cámara Oviedo suele aparecer "Formación on line", "On-Live" o sede; la hora tipo "9:30 - 11:00"
        lugar = None
        hora_evento = None
        cont = link.find_parent(class_=re.compile(r"mec-event|event|agenda", re.I)) or link.parent
        if cont:
            loc_el = cont.find(class_=re.compile(r"location|venue|lugar|sede|mec-event", re.I))
            if loc_el:
                lugar = _text(loc_el).strip()[:255]
            if not lugar:
                for sibling in (link.find_next_sibling() or link.find_previous_sibling(), link.parent.find_next_sibling() if link.parent else None):
                    if sibling and sibling.name not in ("h4", "h5", "h6"):
                        t = _text(sibling).strip()
                        if t and len(t) < 120 and t.lower() not in ("evento de todo el día",):
                            if "on line" in t.lower() or "on-live" in t.lower() or "presencial" in t.lower() or "online" in t.lower():
                                lugar = t
                                break
            # Buscar hora en el bloque (ej. "9:30 - 11:00")
            block_text = _text(cont)
            hora_match = re.search(r"\d{1,2}:\d{2}\s*[-–]\s*\d{1,2}:\d{2}", block_text)
            if hora_match:
                hora_evento = hora_match.group(0).strip()
            if not hora_evento and re.match(r"^\d{1,2}:\d{2}\s*[-–]\s*\d{1,2}:\d{2}$", titulo):
                hora_evento = titulo.strip()
        events.append(
            EventoDict(
                titulo=titulo[:500],
                descripcion=None,
                fecha_evento=fecha,
                url_evento=url_evento,
                lugar=lugar or None,
                hora_evento=hora_evento,
            )
        )

    # Quitar duplicados
    seen = set()
    out = []
    for e in events:
        k = (e.titulo[:80], e.url_evento)
        if k not in seen:
            seen.add(k)
            out.append(e)
    if not out:
        from .generic import extract_generic
        return extract_generic(soup, page_url)
    return out
