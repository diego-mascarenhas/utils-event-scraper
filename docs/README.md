# Eventos Asturias – Boletín semanal

Sistema para **cada semana** rastrear eventos de **negocio, emprendimiento y tecnología** en Asturias y enviar un correo con los eventos **de los próximos 15 días**.

- **Scraper (Python)**: al ejecutarse, borra los eventos anteriores, entra en las webs con **Selenium** (Chrome), extrae eventos con fechas y hora (si la web la indica) y los guarda en la BD. Incluye **Instagram** (perfil ellassonvitamina) vía instaloader.
- **Envío (PHP o Python)**: lee de la BD los eventos **de los próximos 15 días**, los deduplica y limpia títulos/descripciones, y envía un correo HTML a los destinatarios activos (se gestionan con `gestionar_destinatarios.py`).

---

## Requisitos

- **Python 3.10+** y **Chrome** (para el scraper con Selenium; las páginas se cargan con JS para extraer fechas).
- **SQLite** (por defecto; no requiere instalar nada) o **MySQL** 5.7+ si prefieres.
- **PHP 7.4+** opcional (envío de email); también puedes usar el script Python `send_newsletter.py`.

---

## Instalación

### 1. Base de datos

```bash
mysql -u root -p < db/schema.sql
```

Crea la BD `eventos_asturias`, tablas `fuentes`, `eventos`, `destinatarios`, `envios_realizados` e inserta las fuentes (webs). Añade al menos un destinatario:

```sql
INSERT INTO destinatarios (email, activo) VALUES ('tu@email.com', 1);
```

### 2. Scraper (Python)

```bash
cd eventos-asturias/scraper
cp .env.example .env
# Editar .env con MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE

python -m venv venv
# Windows: venv\Scripts\activate
# Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python main.py
```

### 3. Envío de email (PHP)

```bash
cp config/config.example.php config/config.php
# Editar config/config.php: BD y email (from_address, from_name, subject)
php php/send_newsletter.php
```

Por defecto usa `mail()` de PHP. En muchos servidores conviene configurar SMTP (PHPMailer, Symfony Mailer, etc.) y llamar a ese envío desde un script propio que siga usando la misma lógica de lectura de eventos desde MySQL.

---

## Automatización semanal (cada jueves 17:00)

Cada semana se ejecuta: **scraper** (borra eventos viejos y rastrea las webs) y **envío** (correo con eventos de los próximos 15 días).

**Linux/macOS (crontab -e):**

```cron
0 17 * * 4 cd /ruta/a/eventos-asturias && ./scripts/ejecutar_semanal.sh
```

**Windows (Programador de tareas):**

1. Abre **Programador de tareas** (taskschd.msc).
2. Crear tarea básica → Nombre: "Eventos Asturias semanal".
3. Desencadenador: **Semanal**, el día que quieras (ej. Jueves), a las 17:00.
4. Acción: **Iniciar un programa** → Programa: `C:\...\eventos-asturias\scripts\ejecutar_semanal.bat`. **Iniciar en:** carpeta `eventos-asturias` (raíz del proyecto).

---

## Estructura

```
eventos-asturias/
├── .cursor/rules/
│   └── security-review.mdc
├── config/
├── css/
├── js/
├── db/
├── docs/
│   ├── README.md          # Este archivo
│   ├── SECURITY.md
│   └── LEEME_PRIMERO.txt  # Guía rápida en español
├── scraper/
│   ├── .env, config.py, db.py, main.py
│   ├── send_newsletter.py
│   ├── gestionar_destinatarios.py
│   ├── requirements.txt
│   └── extractors/
├── php/
├── scripts/
│   ├── ejecutar_semanal.bat
│   ├── ejecutar_semanal.sh
│   └── instalar_bd.bat
└── .gitignore
```

---

## Fuentes rastreadas

El esquema incluye: El Referente, Empresas de Asturias, Gijón Impulsa, Oviedo Emprende, La Curtidora, Club Calidad, ASATA, IDEPA, CEEI, Cámara Gijón, Cámara Oviedo, Innovasturias, Instagram (ellassonvitamina).

---

## Destinatarios (SQLite)

```bash
cd scraper
python gestionar_destinatarios.py list
python gestionar_destinatarios.py add correo@ejemplo.com
python gestionar_destinatarios.py remove correo@ejemplo.com
python gestionar_destinatarios.py set solo@este.com
```

---

## Seguridad

Ver **SECURITY.md** (en esta carpeta). La regla en `.cursor/rules/security-review.mdc` pide a la IA revisar SQL injection, XSS y credenciales en cada cambio.
