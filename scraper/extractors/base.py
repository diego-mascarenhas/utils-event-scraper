# -*- coding: utf-8 -*-
import re
from dataclasses import dataclass
from datetime import date
from typing import List, Optional

from bs4 import BeautifulSoup

# Para que el titulo guardado sea el nombre del evento (no hora ni etiquetas)
_TITULO_SOLO_NUMEROS = re.compile(r"^\d+$")
_TITULO_HORA_O_RANGO = re.compile(
    r"^\d{1,2}:\d{2}\s*(?:a|y|–|-)\s*\d{1,2}:\d{2}\s*(?:horas?)?$|^\d{1,2}:\d{2}\s+horas?$",
    re.I,
)
_TITULOS_GENERICOS = frozenset({
    "agenda", "agenda completa", "ver más", "ver mas", "mas info", "más info",
    "buscador de agenda", "datos actividad", "sesión", "sesion", "editar", "edit",
    "1 día", "1 dia", "1 año", "1 ano", "2 años", "2 anos",
    "innovasturias", "club calidad", "el referente", "camara gijon", "camara oviedo",
    "idepa", "ceei", "asata", "empresas de asturias",
    "evento", "eventos", "evento de todo el día",
})


def is_valid_event_title(titulo: str) -> bool:
    """True si el texto parece el nombre de un evento (no hora, número ni etiqueta de web)."""
    if not titulo or len(titulo.strip()) < 5:
        return False
    t = titulo.strip().lower()
    if _TITULO_SOLO_NUMEROS.match(t):
        return False
    if _TITULO_HORA_O_RANGO.search(t) or re.match(r"^\d{1,2}:\d{2}\s*(?:a\.?m\.?|p\.?m\.?|horas?)?$", t):
        return False
    if t in _TITULOS_GENERICOS:
        return False
    if re.match(r"^\d{1,2}\s*:\s*\d{2}\s", t):
        return False
    return True


@dataclass
class EventoDict:
    titulo: str
    descripcion: Optional[str] = None
    fecha_evento: Optional[date] = None
    fecha_fin_evento: Optional[date] = None
    url_evento: Optional[str] = None
    lugar: Optional[str] = None
    hora_evento: Optional[str] = None  # Ej. "9:30", "9:30 - 11:00" si la web lo indica


def extract_eventos(soup: BeautifulSoup, page_url: str, extractor_fn) -> List[EventoDict]:
    """Llama al extractor y devuelve lista de EventoDict."""
    return extractor_fn(soup, page_url)
