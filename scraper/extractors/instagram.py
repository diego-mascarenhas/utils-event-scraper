# -*- coding: utf-8 -*-
"""
Extrae publicaciones recientes de un perfil público de Instagram como "eventos".
Requiere instaloader: pip install instaloader
Si el perfil es privado, no se obtendrá nada sin login.
"""
from typing import List
from urllib.parse import urlparse

from .base import EventoDict


def _username_from_url(url: str) -> str:
    """Extrae el nombre de usuario de una URL de Instagram."""
    if not url:
        return ""
    path = urlparse(url).path.strip("/")
    return path.split("/")[0] if path else ""


def extract_instagram(soup, page_url: str) -> List[EventoDict]:
    """
    No usa BeautifulSoup: Instagram carga el contenido por API/JS.
    Obtiene posts recientes del perfil con instaloader.
    """
    username = _username_from_url(page_url)
    if not username:
        return []
    try:
        import instaloader
    except ImportError:
        return []

    events = []
    try:
        loader = instaloader.Instaloader()
        loader.context.raise_all_http_errors = False
        profile = instaloader.Profile.from_username(loader.context, username)
        count = 0
        max_posts = 25
        for post in profile.get_posts():
            if count >= max_posts:
                break
            titulo = (post.caption or "").strip().split("\n")[0][:500] if post.caption else f"Post de {username}"
            if not titulo:
                titulo = f"Post de {username}"
            fecha = post.date_utc.date() if post.date_utc else None
            url_post = f"https://www.instagram.com/p/{post.shortcode}/" if post.shortcode else page_url
            events.append(
                EventoDict(
                    titulo=titulo,
                    descripcion=(post.caption or "")[:2000] if post.caption else None,
                    fecha_evento=fecha,
                    fecha_fin_evento=None,
                    url_evento=url_post,
                    lugar=username,
                )
            )
            count += 1
    except Exception:
        pass
    return events


def extract_instagram_events(page_url: str) -> List[EventoDict]:
    """Llama al extractor de Instagram (no usa soup). Para usar desde main.py."""
    return extract_instagram(None, page_url)
