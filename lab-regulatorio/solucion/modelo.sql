-- Las claves primarias de Redshift son solo informativas: no impiden duplicados.
-- Por eso fact_transacciones no declara ninguna y la carga se encarga de no duplicar.

CREATE TABLE IF NOT EXISTS dim_fecha (
    fecha DATE, anio INT, mes INT, trimestre INT, es_fin_de_semana BOOLEAN
);

CREATE TABLE IF NOT EXISTS dim_cuenta (cuenta_id TEXT, cliente_id TEXT, tipo_cuenta TEXT);

-- Foto diaria de clientes. dim_cliente se deriva de aquí, sin importar el orden de carga.
CREATE TABLE IF NOT EXISTS cliente_diario (fecha DATE, cliente_id TEXT, nombre TEXT, riesgo TEXT);

-- SCD tipo 2: una fila por cada versión del cliente. vigente_hasta es exclusivo.
CREATE TABLE IF NOT EXISTS dim_cliente (
    cliente_id TEXT, nombre TEXT, riesgo TEXT,
    vigente_desde DATE, vigente_hasta DATE, es_actual BOOLEAN
);

-- En Redshift: DISTKEY(cliente_id) SORTKEY(fecha)
CREATE TABLE IF NOT EXISTS fact_transacciones (
    transaccion_id TEXT, fecha DATE, cuenta_id TEXT, cliente_id TEXT, tipo TEXT, canal TEXT,
    moneda TEXT, monto NUMERIC(18, 2), registrado_en TIMESTAMP,
    archivo_origen TEXT, sha256_origen TEXT
);

-- Solo se agregan filas: una versión publicada nunca se modifica.
CREATE TABLE IF NOT EXISTS reporte (
    fecha DATE, version INT, riesgo TEXT, moneda TEXT, operaciones BIGINT, monto NUMERIC(18, 2),
    sha256_origen TEXT, publicado_en TIMESTAMPTZ DEFAULT now()
);

CREATE OR REPLACE VIEW reporte_vigente AS
SELECT r.* FROM reporte r
JOIN (SELECT fecha, MAX(version) AS version FROM reporte GROUP BY fecha) u
  ON u.fecha = r.fecha AND u.version = r.version;

CREATE TABLE IF NOT EXISTS alertas (
    fecha DATE, mensaje TEXT, creada_en TIMESTAMPTZ DEFAULT now()
);
