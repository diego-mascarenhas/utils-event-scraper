# -*- coding: utf-8 -*-
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

# Por defecto SQLite (no requiere servicio MySQL). Para MySQL: USE_SQLITE=0
USE_SQLITE = os.getenv("USE_SQLITE", "1").strip().lower() in ("1", "true", "yes")
_BASE_DIR = Path(__file__).resolve().parent.parent
SQLITE_PATH = os.getenv("SQLITE_PATH", "").strip() or str(_BASE_DIR / "data" / "eventos.db")

MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "eventos_asturias")
MYSQL_USER = os.getenv("MYSQL_USER", "")
MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")

USER_AGENT = os.getenv(
    "USER_AGENT",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

REQUEST_TIMEOUT = 25

# Usar Selenium para cargar páginas con JavaScript y poder extraer fechas de todas las agendas
USE_SELENIUM = os.getenv("USE_SELENIUM", "1").strip().lower() in ("1", "true", "yes")
SELENIUM_HEADLESS = os.getenv("SELENIUM_HEADLESS", "1").strip().lower() in ("1", "true", "yes")
SELENIUM_WAIT_SECONDS = int(os.getenv("SELENIUM_WAIT_SECONDS", "5"))
