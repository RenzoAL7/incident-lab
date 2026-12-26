"""Carga y publicación. Cada función es una tarea del DAG."""

from comun import Espacio, conectar, copiar_csv, copiar_parquet

COLUMNAS = [
    "transaccion_id", "cuenta_id", "cliente_id", "tipo", "canal", "moneda", "monto", "registrado_en",
]


def cargar(e: Espacio, fecha: str) -> None:
    with conectar(e) as conexion, conexion.cursor() as cur:
        cur.execute("CREATE TEMP TABLE stg_cliente (fecha DATE, LIKE dim_cliente) ON COMMIT DROP")
        copiar_csv(cur, "stg_cliente", "fecha, cliente_id, nombre, riesgo", e.entrada("clientes", fecha))
        cur.execute("DELETE FROM dim_cliente")
        cur.execute("INSERT INTO dim_cliente SELECT cliente_id, nombre, riesgo FROM stg_cliente")

        cur.execute("CREATE TEMP TABLE stg_fact (LIKE fact_transacciones) ON COMMIT DROP")
        copiar_parquet(cur, "stg_fact", COLUMNAS, e.carpeta / "curado" / f"fecha={fecha}")
        cur.execute("UPDATE stg_fact SET fecha = %s", [fecha])
        cur.execute("INSERT INTO fact_transacciones SELECT * FROM stg_fact")


def publicar(e: Espacio, fecha: str) -> None:
    with conectar(e) as conexion, conexion.cursor() as cur:
        cur.execute("DELETE FROM reporte WHERE fecha = %s", [fecha])
        cur.execute(
            """INSERT INTO reporte (fecha, riesgo, moneda, operaciones, monto)
               SELECT f.fecha, d.riesgo, f.moneda, COUNT(*), SUM(f.monto)
               FROM fact_transacciones f
               JOIN dim_cliente d ON d.cliente_id = f.cliente_id
               WHERE f.fecha = %s
               GROUP BY f.fecha, d.riesgo, f.moneda""",
            [fecha],
        )
