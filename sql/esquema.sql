-- Crea la base de datos y las dos tablas del proyecto.
-- Uso: mysql -u root -p < sql/esquema.sql

CREATE DATABASE IF NOT EXISTS segmentacion_logistica
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE segmentacion_logistica;

-- Dataset histórico limpio (sin etiquetas): pedidos de Uber NYC, abril 2014
CREATE TABLE IF NOT EXISTS dataset_limpio (
  id INT AUTO_INCREMENT PRIMARY KEY,
  fecha_hora DATETIME NOT NULL,
  latitud DECIMAL(9,6) NOT NULL,
  longitud DECIMAL(9,6) NOT NULL,
  franja_horaria TINYINT NOT NULL
);

-- Cada consulta hecha desde la web se guarda aquí automáticamente
CREATE TABLE IF NOT EXISTS historial_segmentacion (
  id INT AUTO_INCREMENT PRIMARY KEY,
  latitud_ingresada DECIMAL(9,6) NOT NULL,
  longitud_ingresada DECIMAL(9,6) NOT NULL,
  franja_horaria TINYINT NOT NULL,
  cluster_asignado TINYINT NOT NULL,
  perfil_descriptivo VARCHAR(100) NOT NULL,
  centro_lat DECIMAL(9,6) NOT NULL,
  centro_lon DECIMAL(9,6) NOT NULL,
  distancia_km DECIMAL(8,3) NOT NULL,
  fecha_consulta TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
