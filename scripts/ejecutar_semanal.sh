#!/bin/bash
# Ejecucion semanal: scraper + correo (eventos proximos 15 dias).
# Cron: 0 17 * * 4 /ruta/a/eventos-asturias/scripts/ejecutar_semanal.sh

BASE="$(cd "$(dirname "$0")/.." && pwd)"
SCRAPER="$BASE/scraper"
PY="$SCRAPER/venv/bin/python"
[ -x "$PY" ] || PY=python

cd "$BASE" || exit 1
echo "[1/2] Ejecutando scraper..."
"$PY" "$SCRAPER/main.py" || exit 1
echo "[2/2] Enviando correo..."
if command -v php >/dev/null 2>&1; then
    php "$BASE/php/send_newsletter.php"
else
    "$PY" "$SCRAPER/send_newsletter.py"
fi
echo "Listo."
