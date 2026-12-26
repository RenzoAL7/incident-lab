"""Validación, carga, reconciliación y publicación. Cada función es una tarea del DAG."""

import json
from decimal import Decimal

from comun import Espacio, conectar, copiar_csv, copiar_parquet

COLUMNAS = [
    "transaccion_id", "fecha", "cuenta_id", "cliente_id", "tipo", "canal", "moneda", "monto",
    "registrado_en", "archivo_origen", "sha256_origen",
]
MAX_RECHAZO = 0.10


class NoCuadra(Exception):
    """Los totales no coinciden: reintentar no sirve, hay que revisar el origen."""


def leer_resumen(e: Espacio, fecha: str) -> dict:
    return json.loads((e.carpeta / "resumen" / f"{fecha}.json").read_text())


def validar(e: Espacio, fecha: str) -> None:
    """Lo leído contra lo que declara el origen. Corre antes de tocar el datamart."""
    control, r = e.control(fecha), leer_resumen(e, fecha)
    if r["filas_leidas"] != control["filas"] or Decimal(r["monto_leido"]) != Decimal(control["monto"]):
        raise NoCuadra(
            f"El origen declara {control['filas']} filas por {control['monto']}, "
            f"pero se leyeron {r['filas_leidas']} por {r['monto_leido']}"
        )
    if r["filas_rechazadas"] > MAX_RECHAZO * r["filas_leidas"]:
        raise NoCuadra(f"Demasiados rechazos: {r['filas_rechazadas']} de {r['filas_leidas']}")


def cargar(e: Espacio, fecha: str) -> None:
    """Todo en una transacción: o el día queda completo, o queda como estaba."""
    with conectar(e) as conexion, conexion.cursor() as cur:
        # Dos fechas pueden cargarse a la vez en un backfill, y ambas reconstruyen dim_cliente.
        cur.execute("LOCK TABLE dim_cliente IN EXCLUSIVE MODE")

        cur.execute("DELETE FROM dim_fecha WHERE fecha = %s", [fecha])
        cur.execute(
            """INSERT INTO dim_fecha
               SELECT d, EXTRACT(year FROM d), EXTRACT(month FROM d), EXTRACT(quarter FROM d),
                      EXTRACT(dow FROM d) IN (0, 6)
               FROM (SELECT %s::date AS d) x""",
            [fecha],
        )

        cur.execute("CREATE TEMP TABLE stg_cuenta (LIKE dim_cuenta) ON COMMIT DROP")
        copiar_csv(cur, "stg_cuenta", "cuenta_id, cliente_id, tipo_cuenta", e.entrada("cuentas", fecha))
        cur.execute(
            """MERGE INTO dim_cuenta USING stg_cuenta s ON dim_cuenta.cuenta_id = s.cuenta_id
               WHEN MATCHED THEN UPDATE SET cliente_id = s.cliente_id, tipo_cuenta = s.tipo_cuenta
               WHEN NOT MATCHED THEN INSERT VALUES (s.cuenta_id, s.cliente_id, s.tipo_cuenta)"""
        )

        cur.execute("DELETE FROM cliente_diario WHERE fecha = %s", [fecha])
        copiar_csv(cur, "cliente_diario", "fecha, cliente_id, nombre, riesgo", e.entrada("clientes", fecha))
        reconstruir_dim_cliente(cur)

        # Borrar e insertar la fecha completa hace que repetir la carga no duplique.
        cur.execute("DELETE FROM fact_transacciones WHERE fecha = %s", [fecha])
        copiar_parquet(cur, "fact_transacciones", COLUMNAS, e.carpeta / "curado" / f"fecha={fecha}")


def reconstruir_dim_cliente(cur) -> None:
    """SCD2 a partir de las fotos diarias: una versión nueva solo cuando algo cambia.

    Con millones de clientes convendría procesar solo los que cambiaron; reconstruir es más
    simple y da el mismo resultado aunque los días se carguen en desorden.
    """
    cur.execute("DELETE FROM dim_cliente")
    cur.execute(
        """INSERT INTO dim_cliente
           WITH comparado AS (
               SELECT *,
                      LAG(nombre) OVER (PARTITION BY cliente_id ORDER BY fecha) AS nombre_previo,
                      LAG(riesgo) OVER (PARTITION BY cliente_id ORDER BY fecha) AS riesgo_previo
               FROM cliente_diario
           ), cambios AS (
               SELECT *, LEAD(fecha) OVER (PARTITION BY cliente_id ORDER BY fecha) AS siguiente
               FROM comparado
               WHERE riesgo_previo IS NULL OR riesgo <> riesgo_previo OR nombre <> nombre_previo
           )
           SELECT cliente_id, nombre, riesgo, fecha,
                  COALESCE(siguiente, DATE '9999-12-31'), siguiente IS NULL
           FROM cambios"""
    )


def reconciliar(e: Espacio, fecha: str) -> None:
    """Lo que quedó en el datamart contra lo que produjo Spark."""
    r = leer_resumen(e, fecha)
    with conectar(e) as conexion, conexion.cursor() as cur:
        cur.execute("SELECT COUNT(*), SUM(monto) FROM fact_transacciones WHERE fecha = %s", [fecha])
        filas, monto = cur.fetchone()
    if filas != r["filas_validas"] or monto != Decimal(r["monto_valido"]):
        raise NoCuadra(
            f"Spark produjo {r['filas_validas']} filas por {r['monto_valido']}, "
            f"pero el datamart tiene {filas} por {monto}"
        )


def publicar(e: Espacio, fecha: str) -> None:
    """Agrega una versión nueva solo si cambió algo respecto de la vigente."""
    with conectar(e) as conexion, conexion.cursor() as cur:
        cur.execute("LOCK TABLE reporte IN EXCLUSIVE MODE")
        # El riesgo es el que tenía el cliente ese día, no el actual.
        cur.execute(
            """CREATE TEMP TABLE nuevo ON COMMIT DROP AS
               SELECT f.fecha, d.riesgo, f.moneda, COUNT(*) AS operaciones, SUM(f.monto) AS monto,
                      f.sha256_origen
               FROM fact_transacciones f
               JOIN dim_cliente d ON d.cliente_id = f.cliente_id
                AND f.fecha >= d.vigente_desde AND f.fecha < d.vigente_hasta
               WHERE f.fecha = %s
               GROUP BY f.fecha, d.riesgo, f.moneda, f.sha256_origen""",
            [fecha],
        )
        columnas = "riesgo, moneda, operaciones, monto, sha256_origen"
        cur.execute(f"SELECT {columnas} FROM nuevo ORDER BY 1, 2")
        nuevo = cur.fetchall()
        cur.execute(f"SELECT {columnas} FROM reporte_vigente WHERE fecha = %s ORDER BY 1, 2", [fecha])
        if nuevo == cur.fetchall():
            print("Sin cambios: se conserva la versión vigente")
            return
        cur.execute(
            f"""INSERT INTO reporte (fecha, version, {columnas})
                SELECT fecha, (SELECT COALESCE(MAX(version), 0) + 1 FROM reporte WHERE fecha = %s),
                       {columnas} FROM nuevo""",
            [fecha],
        )
