-- SQLite: mismo esquema lógico que MySQL
CREATE TABLE IF NOT EXISTS fuentes (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nombre VARCHAR(255) NOT NULL,
  url_base VARCHAR(500) NOT NULL,
  url_agenda VARCHAR(500) NOT NULL,
  activo INTEGER DEFAULT 1,
  creado_en DATETIME DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(url_agenda)
);

CREATE TABLE IF NOT EXISTS eventos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  id_fuente INTEGER NOT NULL REFERENCES fuentes(id),
  titulo VARCHAR(500) NOT NULL,
  descripcion TEXT,
  fecha_evento DATE,
  fecha_fin_evento DATE,
  url_evento VARCHAR(1000),
  lugar VARCHAR(255),
  hora_evento VARCHAR(50),
  hash_identificador VARCHAR(64) NOT NULL UNIQUE,
  primera_vez_visto DATETIME DEFAULT CURRENT_TIMESTAMP,
  actualizado_en DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_eventos_fecha ON eventos(fecha_evento);
CREATE INDEX IF NOT EXISTS idx_eventos_fuente ON eventos(id_fuente);

CREATE TABLE IF NOT EXISTS destinatarios (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  email VARCHAR(255) NOT NULL UNIQUE,
  activo INTEGER DEFAULT 1,
  creado_en DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS envios_realizados (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ejecutado_en DATETIME DEFAULT CURRENT_TIMESTAMP,
  eventos_incluidos INTEGER DEFAULT 0,
  destinatarios INTEGER DEFAULT 0
);

INSERT OR IGNORE INTO fuentes (nombre, url_base, url_agenda, activo) VALUES
('El Referente', 'https://elreferente.es', 'https://elreferente.es/actualidad/calendario-de-eventos-para-startups-y-emprendedores-en-espana-durante-2025/', 1),
('Empresas de Asturias - Agenda', 'https://www.empresasdeasturias.org', 'https://www.empresasdeasturias.org/es/agenda/', 1),
('Empresas de Asturias', 'https://www.empresasdeasturias.org', 'https://www.empresasdeasturias.org/es/', 1),
('Gijón Impulsa', 'https://www.gijonimpulsa.es', 'https://www.gijonimpulsa.es/agenda/', 1),
('Oviedo Emprende', 'https://oviedoemprende.es', 'https://oviedoemprende.es/agenda/que-va-a-pasar/', 1),
('La Curtidora', 'https://www.curtidora.com', 'https://www.curtidora.com/actividades/', 1),
('Club Calidad', 'https://www.clubcalidad.com', 'https://www.clubcalidad.com/actividades-intro/', 1),
('ASATA', 'https://asata.es', 'https://asata.es/noticias/', 1),
('IDEPA', 'https://www.idepa.es', 'https://www.idepa.es/agenda', 1),
('CEEI', 'https://www.ceei.es', 'https://www.ceei.es/sites/agenda/', 1),
('Cámara Gijón', 'https://www.camaragijon.es', 'https://www.camaragijon.es/es/agenda/', 1),
('Cámara Oviedo', 'https://www.camara-ovi.es', 'https://www.camara-ovi.es/agenda/', 1),
('Innovasturias', 'https://www.innovasturias.org', 'https://www.innovasturias.org/', 1),
('Instagram (ellassonvitamina)', 'https://www.instagram.com', 'https://www.instagram.com/ellassonvitamina/', 1);

INSERT OR IGNORE INTO destinatarios (email, activo) VALUES ('babyomogos@gmail.com', 1);
