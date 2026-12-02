-- =============================================================================
-- Proyecto  : Inflacion_Mexico - UABC - Grupo 952
-- Integrantes: Soberanis Arteaga Jesús Antonio, Misael Alejandro Felix Camacho,
--              Leonel Antonio Mendoza Gonzalez
-- ARCHIVO   : esquema_bd.sql
-- Descripción:
--   Estructura de la base de datos economia_sexenios_mx en tercera forma
--   normal (3FN): 4 tablas de catálogo, 1 tabla de hechos y 3 vistas que
--   alimentan los dashboards. Este archivo NO trae datos; lo ejecuta
--   creacion_bd.py (paso 3) para crear la estructura.
--   El archivo con estructura + datos (INSERTs) es economia_sexenios_mx.sql.
--   Es repetible: usa IF NOT EXISTS y CREATE OR REPLACE VIEW.
-- =============================================================================

CREATE DATABASE IF NOT EXISTS economia_sexenios_mx
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE economia_sexenios_mx;

-- -----------------------------------------------------------------------------
-- Catálogo 1: fuentes de datos
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cat_fuentes (
  fuente_id   INT UNSIGNED NOT NULL AUTO_INCREMENT,
  clave       VARCHAR(20)  NOT NULL,
  nombre      VARCHAR(120) NOT NULL,
  url         VARCHAR(255) NOT NULL,
  PRIMARY KEY (fuente_id),
  UNIQUE KEY uq_fuentes_clave (clave)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Catálogo 2: sexenios (periodos de gobierno)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cat_sexenios (
  sexenio_id    INT UNSIGNED NOT NULL AUTO_INCREMENT,
  nombre_corto  VARCHAR(40)  NOT NULL,
  presidente    VARCHAR(80)  NOT NULL,
  fecha_inicio  DATE         NOT NULL,
  fecha_fin     DATE         NOT NULL,
  PRIMARY KEY (sexenio_id),
  UNIQUE KEY uq_sexenios_nombre (nombre_corto),
  CONSTRAINT chk_sexenios_fechas CHECK (fecha_fin > fecha_inicio)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Catálogo 3: periodos mensuales (siempre el primer día del mes) y el
--             sexenio al que pertenece cada mes
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cat_periodos (
  periodo_id  INT UNSIGNED      NOT NULL AUTO_INCREMENT,
  fecha       DATE              NOT NULL,
  anio        SMALLINT UNSIGNED NOT NULL,
  mes         TINYINT UNSIGNED  NOT NULL,
  sexenio_id  INT UNSIGNED      NOT NULL,
  PRIMARY KEY (periodo_id),
  UNIQUE KEY uq_periodos_fecha (fecha),
  KEY idx_periodos_sexenio (sexenio_id),
  CONSTRAINT chk_periodos_mes CHECK (mes BETWEEN 1 AND 12),
  CONSTRAINT chk_periodos_dia CHECK (DAY(fecha) = 1),
  CONSTRAINT fk_periodos_sexenio FOREIGN KEY (sexenio_id)
    REFERENCES cat_sexenios (sexenio_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Catálogo 4: indicadores económicos (series de Banxico)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS cat_indicadores (
  indicador_id      INT UNSIGNED NOT NULL AUTO_INCREMENT,
  clave_serie       VARCHAR(20)  NOT NULL,
  nombre            VARCHAR(150) NOT NULL,
  unidad            VARCHAR(60)  NOT NULL,
  tipo_variacion    ENUM('porcentual','puntos') NOT NULL,
  frecuencia_origen VARCHAR(20)  NOT NULL,
  fuente_id         INT UNSIGNED NOT NULL,
  PRIMARY KEY (indicador_id),
  UNIQUE KEY uq_indicadores_clave (clave_serie),
  CONSTRAINT fk_indicadores_fuente FOREIGN KEY (fuente_id)
    REFERENCES cat_fuentes (fuente_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Hechos: valor mensual de cada indicador y su variación (%) contra el mes
--         anterior y contra el mismo mes del año anterior
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS mediciones_economicas (
  medicion_id       INT UNSIGNED  NOT NULL AUTO_INCREMENT,
  periodo_id        INT UNSIGNED  NOT NULL,
  indicador_id      INT UNSIGNED  NOT NULL,
  valor             DECIMAL(14,4) NOT NULL,
  variacion_mensual DECIMAL(10,4) NULL,
  variacion_anual   DECIMAL(10,4) NULL,
  PRIMARY KEY (medicion_id),
  UNIQUE KEY uq_medicion_periodo_indicador (periodo_id, indicador_id),
  KEY idx_mediciones_indicador (indicador_id),
  CONSTRAINT fk_mediciones_periodo FOREIGN KEY (periodo_id)
    REFERENCES cat_periodos (periodo_id) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT fk_mediciones_indicador FOREIGN KEY (indicador_id)
    REFERENCES cat_indicadores (indicador_id) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- Vista 1 (Dashboard 1): inflación general por mes y sexenio
--   inflacion_anual = variación anual del INPC (SP1)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_inflacion_sexenio AS
SELECT
  p.fecha,
  p.anio,
  p.mes,
  s.nombre_corto                                                         AS sexenio,
  MAX(CASE WHEN i.clave_serie = 'SP1' THEN m.valor END)                  AS inpc_general,
  MAX(CASE WHEN i.clave_serie = 'SP1' THEN m.variacion_mensual END)      AS inflacion_mensual,
  MAX(CASE WHEN i.clave_serie = 'SP1' THEN m.variacion_anual END)        AS inflacion_anual
FROM mediciones_economicas m
JOIN cat_periodos p    ON p.periodo_id = m.periodo_id
JOIN cat_sexenios s    ON s.sexenio_id = p.sexenio_id
JOIN cat_indicadores i ON i.indicador_id = m.indicador_id
WHERE i.clave_serie = 'SP1'
GROUP BY p.fecha, p.anio, p.mes, s.nombre_corto;

-- -----------------------------------------------------------------------------
-- Vista 2 (Dashboard 2): salario mínimo nominal vs real
--   salario_minimo_mensual = salario diario x 30.4 días
--   salario_real_diario    = salario diario / INPC x 100
--     (pesos con el poder de compra de la 2a quincena de julio de 2018,
--      que es la base del INPC = 100)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_salario_real AS
SELECT
  p.fecha,
  p.anio,
  p.mes,
  s.nombre_corto                                                             AS sexenio,
  MAX(CASE WHEN i.clave_serie = 'SL11298' THEN m.valor END)                  AS salario_minimo_diario,
  ROUND(MAX(CASE WHEN i.clave_serie = 'SL11298' THEN m.valor END) * 30.4, 2) AS salario_minimo_mensual,
  MAX(CASE WHEN i.clave_serie = 'SL11298' THEN m.variacion_anual END)        AS aumento_salario_anual,
  MAX(CASE WHEN i.clave_serie = 'SP1'     THEN m.valor END)                  AS inpc_general,
  MAX(CASE WHEN i.clave_serie = 'SP1'     THEN m.variacion_anual END)        AS inflacion_anual,
  ROUND(MAX(CASE WHEN i.clave_serie = 'SL11298' THEN m.valor END)
        / MAX(CASE WHEN i.clave_serie = 'SP1' THEN m.valor END) * 100, 2)    AS salario_real_diario
FROM mediciones_economicas m
JOIN cat_periodos p    ON p.periodo_id = m.periodo_id
JOIN cat_sexenios s    ON s.sexenio_id = p.sexenio_id
JOIN cat_indicadores i ON i.indicador_id = m.indicador_id
WHERE i.clave_serie IN ('SL11298', 'SP1')
GROUP BY p.fecha, p.anio, p.mes, s.nombre_corto;

-- -----------------------------------------------------------------------------
-- Vista 3 (Dashboard 3): tipo de cambio (dólar) vs inflación
--   tipo_cambio = promedio mensual del FIX (pesos por dólar)
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_dolar_vs_inflacion AS
SELECT
  p.fecha,
  p.anio,
  p.mes,
  s.nombre_corto                                                         AS sexenio,
  MAX(CASE WHEN i.clave_serie = 'SF43718' THEN m.valor END)              AS tipo_cambio,
  MAX(CASE WHEN i.clave_serie = 'SF43718' THEN m.variacion_anual END)    AS variacion_dolar_anual,
  MAX(CASE WHEN i.clave_serie = 'SP1'     THEN m.variacion_anual END)    AS inflacion_anual
FROM mediciones_economicas m
JOIN cat_periodos p    ON p.periodo_id = m.periodo_id
JOIN cat_sexenios s    ON s.sexenio_id = p.sexenio_id
JOIN cat_indicadores i ON i.indicador_id = m.indicador_id
WHERE i.clave_serie IN ('SF43718', 'SP1')
GROUP BY p.fecha, p.anio, p.mes, s.nombre_corto;
