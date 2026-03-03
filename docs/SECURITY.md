# Seguridad

Al modificar código, **revisar**:

- **SQL injection**: solo consultas parametrizadas (`?` / `%s`), nunca concatenar input.
- **XSS**: escapar todo dato que vaya a HTML o email (`htmlspecialchars` en PHP; reemplazo de `<>&"` en Python). En atributos (`href`), escapar también comillas.
- **Credenciales**: no en código; usar `.env` / `config.php` (excluidos de git).
- **URLs en enlaces**: comprobar que sean `http://` o `https://` (no `javascript:`) y escapar para HTML.
- **Header injection (email)**: en From/To/Subject quitar `\r` y `\n` para no inyectar cabeceras.

La regla en `.cursor/rules/security-review.mdc` pide a la IA esta revisión en cada cambio relevante.

---

## Revisión aplicada en el proyecto

| Área | Estado |
|------|--------|
| **SQL (Python)** | Consultas con `?` y tuplas en `db.py`, `send_newsletter.py`, `gestionar_destinatarios.py`. ✅ |
| **SQL (PHP)** | `prepare()` + `execute($params)` en todas las queries. ✅ |
| **XSS (PHP)** | `htmlspecialchars(..., ENT_QUOTES, 'UTF-8')` en título, URL, fuente, lugar, snippet. ✅ |
| **XSS (Python)** | Escape de `& < > "` en título, URL, fuente, lugar, descripción; URL solo si empieza por `http://` o `https://`. ✅ |
| **Header injection (PHP)** | `from_address`, `from_name`, `subject` se sanitizan (quitar `\r`/`\n`) antes de cabeceras. ✅ |
| **Credenciales** | `.env` y `config/config.php` en `.gitignore`. ✅ |
