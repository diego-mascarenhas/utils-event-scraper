# -*- coding: utf-8 -*-
import re
from typing import List, Optional
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .base import EventoDict
from .generic import _parse_fecha, _text


# Fechas tipo "18 de febrero de 2026" o "18th febrero" en texto
_FECHA_ES = re.compile(r"(\d{1,2})\s*(?:de|st|nd|rd|th)?\s*(\w+)\s*(?:de\s*)?(\d{4})?", re.I)


def _extract_lugar_fade(bloque) -> Optional[str]:
    """Extrae sede/lugar de bloques FADE (FADE Oviedo, Casa Bárcena, La Curtidora, etc.)."""
    if bloque is None:
        return None
    texto = _text(bloque)
    # Patrones: "FADE Oviedo", "Casa Bárcena. Carreña de Cabrales", "Centro de Empresas La Curtidora", "AS-HUB"
    for pat in [
        r"(?:sede|en|lugar)\s*:\s*([^\n|\.]{5,80})",
        r"(FADE\s+Oviedo|Casa\s+Bárcena[^\n.]*|La\s+Curtidora|AS-HUB|Centro\s+de\s+Empresas[^\n.]*|Pozo\s+Sotón[^\n.]*)",
    ]:
        m = re.search(pat, texto, re.I)
        if m:
            t = m.group(1).strip()[:255]
            if len(t) > 2:
                return t
    for el in bloque.select("[class*='location'], [class*='venue'], [class*='sede'], [class*='lugar']"):
        t = _text(el).strip()[:255]
        if t:
            return t
    return None


def _extraer_fecha_del_texto(bloque) -> Optional[object]:
    """Busca en el texto del bloque 'X de febrero de 2026' y lo parsea."""
    texto = _text(bloque)
    m = _FECHA_ES.search(texto)
    if not m:
        return None
    dia, mes, anio = m.group(1), m.group(2), m.group(3) or "2026"
    s = f"{dia} {mes} {anio}"
    return _parse_fecha(s)


def extract_empresas_asturias(soup: BeautifulSoup, page_url: str) -> List[EventoDict]:
    """Extrae eventos de empresasdeasturias.org / FADE (agenda). Incluye fechas tipo '18 de febrero de 2026'."""
    events = []
    base = f"{urlparse(page_url).scheme}://{urlparse(page_url).netloc}"

    # Listado: enlaces a eventos con fecha en el mismo bloque o en texto cercano
    for link in soup.select("a[href*='eventos'], a[href*='EventoWeb']"):
        href = link.get("href")
        if not href or "javascript" in href:
            continue
        titulo = _text(link).strip()
        if len(titulo) < 5:
            continue
        url_evento = urljoin(base, href)
        # Fecha: buscar en contenedor amplio (li, article, div con clase, o varios padres)
        contenedor = (
            link.find_parent("li")
            or link.find_parent("article")
            or link.find_parent("div", class_=re.compile(r"agenda|event|item|card|list", re.I))
            or link.find_parent("div", recursive=True)
            or link.parent
        )
        time_el = contenedor.find("time", attrs={"datetime": True}) if contenedor else None
        fecha = _parse_fecha(time_el["datetime"]) if time_el else (_extraer_fecha_del_texto(contenedor) if contenedor else None)
        if not fecha and link.find_next_sibling():
            fecha = _extraer_fecha_del_texto(link.find_next_sibling())
        if not fecha and link.find_previous_sibling():
            fecha = _extraer_fecha_del_texto(link.find_previous_sibling())
        # Lugar: en FADE suele aparecer "FADE Oviedo", "Casa Bárcena", "La Curtidora", etc. en el bloque
        lugar = None
        if contenedor:
            lugar = _extract_lugar_fade(contenedor)
        events.append(
            EventoDict(
                titulo=titulo[:500],
                descripcion=None,
                fecha_evento=fecha,
                url_evento=url_evento,
                lugar=lugar,
            )
        )

    # Bloques con encabezado "Eventos para 18th febrero": igual que Cámara
    date_pattern = re.compile(r"eventos\s+para\s+\d+(?:st|nd|rd|th)?\s*\w+", re.I)
    current_date = None
    for el in soup.find_all(["h4", "h5", "h6"]):
        t = _text(el).strip()
        if date_pattern.search(t):
            current_date = _parse_fecha(t.replace("th", "").replace("st", "").replace("nd", "").replace("rd", ""))
            continue
        a = el.find("a", href=True)
        if a and current_date and len(_text(a).strip()) > 5:
            titulo = _text(a).strip()
            url_evento = urljoin(base, a["href"])
            lugar = _extract_lugar_fade(el.parent) if el.parent else None
            events.append(
                EventoDict(titulo=titulo[:500], descripcion=None, fecha_evento=current_date, url_evento=url_evento, lugar=lugar)
            )

    # Deduplicar por (titulo, url)
    seen = set()
    out = []
    for e in events:
        k = (e.titulo[:80], e.url_evento)
        if k in seen:
            continue
        seen.add(k)
        out.append(e)

    if not out:
        from .generic import extract_generic
        return extract_generic(soup, page_url)
    return out
