# -*- coding: utf-8 -*-
from typing import List
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from .base import EventoDict
from .generic import _parse_fecha, _text


def extract_elreferente(soup: BeautifulSoup, page_url: str) -> List[EventoDict]:
    """Extrae eventos de elreferente.es (calendario de startups/emprendedores)."""
    events = []
    base = f"{urlparse(page_url).scheme}://{urlparse(page_url).netloc}"

    # Artículos o bloques de evento
    for article in soup.select("article, .evento, .event-item, .entry, .post"):
        titulo_el = article.find(["h1", "h2", "h3", "h4", "a"])
        titulo = _text(titulo_el)[:500].strip() if titulo_el else ""
        if not titulo or len(titulo) < 5:
            continue
        link = article.find("a", href=True)
        url_evento = urljoin(base, link["href"]) if link else page_url
        desc = _text(article)[:2000]
        time_el = article.find("time") or article.find(attrs={"datetime": True})
        fecha = _parse_fecha(time_el["datetime"]) if time_el and time_el.get("datetime") else _parse_fecha(_text(time_el)) if time_el else None
        events.append(
            EventoDict(
                titulo=titulo,
                descripcion=desc or None,
                fecha_evento=fecha,
                url_evento=url_evento,
                lugar=None,
            )
        )

    if not events:
        from .generic import extract_generic
        return extract_generic(soup, page_url)
    return events
