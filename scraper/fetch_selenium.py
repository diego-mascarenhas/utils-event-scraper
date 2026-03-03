# -*- coding: utf-8 -*-
"""
Obtiene el HTML de una URL usando Selenium (Chrome) para que el JavaScript
de la página se ejecute y las fechas/agendas se carguen. Así los extractores
pueden leer las fechas y guardarlas en la BD.
"""
import time
from typing import Optional

import config

_driver = None


def get_driver():
    global _driver
    if _driver is not None:
        return _driver
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
    except ImportError:
        raise ImportError("Instala selenium: pip install selenium webdriver-manager")
    options = Options()
    if config.SELENIUM_HEADLESS:
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument(f"--user-agent={config.USER_AGENT}")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_argument("--disable-blink-features=AutomationControlled")
    try:
        from webdriver_manager.chrome import ChromeDriverManager
        service = Service(ChromeDriverManager().install())
        _driver = webdriver.Chrome(service=service, options=options)
    except Exception:
        _driver = webdriver.Chrome(options=options)
    return _driver


def fetch_html(url: str) -> Optional[str]:
    """Carga la URL con Chrome, espera a que se ejecute el JS y devuelve el HTML."""
    driver = get_driver()
    try:
        driver.get(url)
        time.sleep(config.SELENIUM_WAIT_SECONDS)
        return driver.page_source
    except Exception as e:
        print(f"Error Selenium {url}: {e}", flush=True)
        return None


def close_driver():
    global _driver
    if _driver is not None:
        try:
            _driver.quit()
        except Exception:
            pass
        _driver = None
