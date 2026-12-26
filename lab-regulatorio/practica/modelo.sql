-- Este archivo se ejecuta en cada conexión, por eso usa IF NOT EXISTS.
-- Si cambias una tabla, `./lab verificar` recrea todo desde cero.

CREATE TABLE IF NOT EXISTS dim_cliente (cliente_id TEXT, nombre TEXT, riesgo TEXT);

CREATE TABLE IF NOT EXISTS fact_transacciones (
    transaccion_id TEXT, fecha DATE, cuenta_id TEXT, cliente_id TEXT, tipo TEXT, canal TEXT,
    moneda TEXT, monto NUMERIC(18, 2), registrado_en TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reporte (
    fecha DATE, riesgo TEXT, moneda TEXT, operaciones BIGINT, monto NUMERIC(18, 2),
    publicado_en TIMESTAMPTZ DEFAULT now()
);

-- Lo que consultaría el regulador: siempre la última cifra de cada fecha.
CREATE OR REPLACE VIEW reporte_vigente AS SELECT * FROM reporte;

CREATE TABLE IF NOT EXISTS alertas (
    fecha DATE, mensaje TEXT, creada_en TIMESTAMPTZ DEFAULT now()
);
