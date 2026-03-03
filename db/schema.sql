-- Base de datos para eventos de negocio/emprendimiento/tecnología en Asturias
-- Ejecutar como usuario con permisos CREATE DATABASE o usar una BD existente

CREATE DATABASE IF NOT EXISTS eventos_asturias
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE eventos_asturias;

-- Fuentes (webs que rastreamos)
CREATE TABLE IF NOT EXISTS fuentes (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre VARCHAR(255) NOT NULL,
  url_base VARCHAR(500) NOT NULL,
  url_agenda VARCHAR(500) NOT NULL COMMENT 'URL de la página de agenda/eventos',
  activo TINYINT(1) DEFAULT 1,
  creado_en DATETIME DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_url_agenda (url_agenda(255))
) ENGINE=InnoDB;

-- Eventos extraídos
CREATE TABLE IF NOT EXISTS eventos (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_fuente INT UNSIGNED NOT NULL,
  titulo VARCHAR(500) NOT NULL,
  descripcion TEXT,
  fecha_evento DATE COMMENT 'Fecha del evento si se conoce',
  fecha_fin_evento DATE COMMENT 'Fecha fin si es de varios días',
  url_evento VARCHAR(1000) COMMENT 'Enlace al evento en la web fuente',
  lugar VARCHAR(255),
  hora_evento VARCHAR(50) COMMENT 'Hora del evento si la web la indica (ej. 9:30, 9:30 - 11:00)',
  hash_identificador VARCHAR(64) NOT NULL COMMENT 'SHA256 de url+titulo+fecha para detectar duplicados',
  primera_vez_visto DATETIME DEFAULT CURRENT_TIMESTAMP,
  actualizado_en DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_hash (hash_identificador),
  KEY idx_fecha_evento (fecha_evento),
  KEY idx_primera_vez (primera_vez_visto),
  KEY idx_fuente (id_fuente),
  CONSTRAINT fk_eventos_fuente FOREIGN KEY (id_fuente) REFERENCES fuentes (id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- Destinatarios del email semanal
CREATE TABLE IF NOT EXISTS destinatarios (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  email VARCHAR(255) NOT NULL,
  activo TINYINT(1) DEFAULT 1,
  creado_en DATETIME DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uk_email (email)
) ENGINE=InnoDB;

-- Registro de envíos (opcional, para no repetir envíos)
CREATE TABLE IF NOT EXISTS envios_realizados (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  ejecutado_en DATETIME DEFAULT CURRENT_TIMESTAMP,
  eventos_incluidos INT UNSIGNED DEFAULT 0,
  destinatarios INT UNSIGNED DEFAULT 0
) ENGINE=InnoDB;

-- Insertar fuentes iniciales
INSERT INTO fuentes (nombre, url_base, url_agenda, activo) VALUES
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
('Instagram (ellassonvitamina)', 'https://www.instagram.com', 'https://www.instagram.com/ellassonvitamina/', 1)
ON DUPLICATE KEY UPDATE activo = 1;

-- Destinatario del boletín semanal
INSERT INTO destinatarios (email, activo) VALUES ('babyomogos@gmail.com', 1)
ON DUPLICATE KEY UPDATE activo = 1;
