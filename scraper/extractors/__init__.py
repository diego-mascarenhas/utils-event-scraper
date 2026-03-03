# -*- coding: utf-8 -*-
from .base import EventoDict, extract_eventos
from .generic import extract_generic

# Mapeo url_agenda (o dominio) -> función extractora
# Si no está, se usa extract_generic
EXTRACTORS = {
    "elreferente.es": "extract_elreferente",
    "empresasdeasturias.org": "extract_empresas_asturias",
    "gijonimpulsa.es": "extract_generic",
    "oviedoemprende.es": "extract_generic",
    "curtidora.com": "extract_generic",
    "clubcalidad.com": "extract_generic",
    "asata.es": "extract_generic",
    "idepa.es": "extract_generic",
    "ceei.es": "extract_generic",
    "camaragijon.es": "extract_generic",
    "camara-ovi.es": "extract_camara_ovi",
    "innovasturias.org": "extract_generic",
}


def get_extractor_for_url(url: str):
    from urllib.parse import urlparse
    domain = urlparse(url).netloc.lower().replace("www.", "")
    name = EXTRACTORS.get(domain, "extract_generic")
    if name == "extract_elreferente":
        from .elreferente import extract_elreferente
        return extract_elreferente
    if name == "extract_empresas_asturias":
        from .empresas_asturias import extract_empresas_asturias
        return extract_empresas_asturias
    if name == "extract_camara_ovi":
        from .camara_ovi import extract_camara_ovi
        return extract_camara_ovi
    from .generic import extract_generic
    return extract_generic
