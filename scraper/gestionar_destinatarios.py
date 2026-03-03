# -*- coding: utf-8 -*-
"""
Gestiona destinatarios del newsletter (solo SQLite).
Uso:
  python gestionar_destinatarios.py list
  python gestionar_destinatarios.py add <email>
  python gestionar_destinatarios.py remove <email>
  python gestionar_destinatarios.py set <email>   # deja solo este activo, quita el resto
"""
import sqlite3
import sys
from pathlib import Path

from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent / ".env")
import config

DB = config.SQLITE_PATH or str(Path(__file__).parent / "data" / "eventos.db")


def get_conn():
    return sqlite3.connect(DB)


def listar(cur):
    cur.execute("SELECT email, activo FROM destinatarios ORDER BY activo DESC, email")
    for email, activo in cur.fetchall():
        print("  ", email, " [activo]" if activo else " [inactivo]")


def main():
    if len(sys.argv) < 2:
        print("Uso: list | add <email> | remove <email> | set <email>")
        return
    cmd = sys.argv[1].lower()
    conn = get_conn()
    cur = conn.cursor()
    try:
        if cmd == "list":
            print("Destinatarios:")
            listar(cur)
            return
        if cmd in ("add", "remove", "set") and len(sys.argv) < 3:
            print("Falta el email. Ej: add victor@humano.app")
            return
        email = sys.argv[2].strip()
        if not email or "@" not in email:
            print("Email no válido.")
            return
        if cmd == "add":
            cur.execute("INSERT OR IGNORE INTO destinatarios (email, activo) VALUES (?, 1)", (email,))
            cur.execute("UPDATE destinatarios SET activo = 1 WHERE email = ?", (email,))
            conn.commit()
            print("Añadido/activado:", email)
        elif cmd == "remove":
            cur.execute("DELETE FROM destinatarios WHERE email = ?", (email,))
            conn.commit()
            print("Eliminado:", email)
        elif cmd == "set":
            cur.execute("UPDATE destinatarios SET activo = 0")
            cur.execute("DELETE FROM destinatarios WHERE email = ?", (email,))
            cur.execute("INSERT OR IGNORE INTO destinatarios (email, activo) VALUES (?, 1)", (email,))
            cur.execute("UPDATE destinatarios SET activo = 1 WHERE email = ?", (email,))
            conn.commit()
            print("Solo activo:", email)
        else:
            print("Comando no válido. Usar: list | add | remove | set")
            return
        print("Activos ahora:", [r[0] for r in cur.execute("SELECT email FROM destinatarios WHERE activo = 1").fetchall()])
    finally:
        conn.close()


if __name__ == "__main__":
    main()
