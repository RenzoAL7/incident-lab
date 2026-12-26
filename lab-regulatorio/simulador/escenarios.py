"""Seis simulaciones. Cada una provoca una situación y comprueba cómo quedó el datamart."""

import hashlib
import shutil
import time
from decimal import Decimal

import psycopg2

from comun import Espacio, conectar
from simulador import airflow
from simulador.datos import esperado, generar


class Prueba:
    def __init__(self, variante: str, escenario: str):
        self.dag, self.e, self.resultados = variante, Espacio(variante, escenario), []
        shutil.rmtree(self.e.carpeta, ignore_errors=True)
        with conectar(self.e) as c, c.cursor() as cur:
            cur.execute(f"DROP SCHEMA {self.e.esquema} CASCADE")

    def comprobar(self, ok, que: str, detalle: str = "") -> bool:
        self.resultados.append((bool(ok), que, detalle))
        return bool(ok)

    def sql(self, consulta: str, *valores) -> list[tuple]:
        with conectar(self.e) as c, c.cursor() as cur:
            cur.execute(consulta, valores)
            return cur.fetchall()

    def correr(self, fecha: str) -> str:
        return airflow.esperar(self.dag, airflow.lanzar(self.dag, fecha, self.e.nombre))

    def cifras(self, fecha: str) -> dict:
        """Lo que el pipeline debería reportar con el archivo que hay ahora."""
        return esperado(self.e.entrada("transacciones", fecha), fecha)

    def comprobar_fact(self, fecha: str, cifras: dict):
        filas, monto = self.sql(
            "SELECT COUNT(*), COALESCE(SUM(monto), 0) FROM fact_transacciones WHERE fecha = %s", fecha
        )[0]
        debe = sum(n for n, _ in cifras.values()), sum((m for _, m in cifras.values()), Decimal(0))
        self.comprobar(
            (filas, monto) == debe,
            f"fact_transacciones del {fecha} es correcta",
            f"debería tener {debe[0]} filas por {debe[1]}; tiene {filas} por {monto}",
        )

    def comprobar_reporte(self, fecha: str, cifras: dict, tabla="reporte_vigente", filtro="TRUE", que=None):
        filas = self.sql(
            f"SELECT riesgo, moneda, operaciones, monto FROM {tabla} WHERE fecha = %s AND {filtro}", fecha
        )
        real = {(r, m): (n, monto) for r, m, n, monto in filas}
        self.comprobar(
            real == cifras and len(filas) == len(cifras),
            que or f"El reporte vigente del {fecha} es correcto",
            f"debería ser {_texto(cifras)}; es {_texto(real) if real else 'vacío'}",
        )


def _texto(cifras: dict) -> str:
    return f"{sum(n for n, _ in cifras.values())} operaciones por {sum(m for _, m in cifras.values())}"


def idempotencia(p: Prueba):
    """Ejecuta el mismo día dos veces."""
    fecha = "2026-03-02"
    generar(p.e, fecha)
    estados = [p.correr(fecha), p.correr(fecha)]
    p.comprobar(estados == ["success"] * 2, "Las dos corridas terminan bien", f"terminaron: {estados}")
    p.comprobar_fact(fecha, p.cifras(fecha))
    p.comprobar_reporte(fecha, p.cifras(fecha))


def backfill(p: Prueba):
    """Carga cinco días, corrige el segundo y reprocesa solo el 2 y el 3."""
    dias = [f"2026-03-0{d}" for d in range(1, 6)]
    for d in dias:
        generar(p.e, d)
    estados = airflow.backfill(p.dag, dias[0], dias[4], p.e.nombre)
    p.comprobar(estados == ["success"] * 5, "La carga inicial de cinco días termina bien", str(estados))

    def archivos(dia):
        return sorted(a.name for a in (p.e.carpeta / "curado" / f"fecha={dia}").glob("*.parquet"))

    antes = {d: archivos(d) for d in dias}
    generar(p.e, dias[1], correccion=True)
    estados = airflow.backfill(p.dag, dias[1], dias[2], p.e.nombre)
    p.comprobar(estados == ["success"] * 2, "El backfill de dos días termina bien", str(estados))

    perdidos = [d for d in dias if not archivos(d)]
    p.comprobar(not perdidos, "La zona curada conserva los cinco días", f"faltan: {', '.join(perdidos)}")
    ajenos = [d for d in (dias[0], dias[3], dias[4]) if antes[d] and archivos(d) != antes[d]]
    p.comprobar(not ajenos, "Los días ajenos al backfill no se reescriben", f"cambiaron: {', '.join(ajenos)}")
    for d in dias:
        p.comprobar_fact(d, p.cifras(d))
        p.comprobar_reporte(d, p.cifras(d))
    historia = [
        p.sql(
            """SELECT riesgo FROM dim_cliente
               WHERE cliente_id = 'C001' AND %s >= vigente_desde AND %s < vigente_hasta""", d, d
        )
        for d in (dias[1], dias[4])
    ]
    p.comprobar(
        historia == [[("BAJO",)], [("ALTO",)]],
        "dim_cliente recuerda que C001 era BAJO el día 2 y ALTO el día 5",
        f"devuelve {historia}",
    )


def archivo_tardio(p: Prueba):
    """Lanza la corrida sin archivo y lo entrega recién después del aviso."""
    fecha = "2026-03-02"
    corrida, inicio = airflow.lanzar(p.dag, fecha, p.e.nombre), time.monotonic()
    aviso = None
    while time.monotonic() - inicio < 90 and airflow.estado(p.dag, corrida) in ("queued", "running"):
        if p.sql("SELECT 1 FROM alertas WHERE fecha = %s", fecha):
            aviso = time.monotonic() - inicio
            break
        time.sleep(1)
    vivo = airflow.estado(p.dag, corrida) in ("queued", "running")
    p.comprobar(vivo, "La corrida espera el archivo", "falló porque el archivo todavía no existía")
    p.comprobar(aviso, "Avisa antes de la hora límite (90 s)", "no hay ninguna fila en alertas")
    generar(p.e, fecha)
    final = airflow.esperar(p.dag, corrida)
    p.comprobar(final == "success", "Termina bien cuando llega el archivo", f"terminó: {final}")
    p.comprobar_reporte(fecha, p.cifras(fecha))


def reconciliacion(p: Prueba):
    """Entrega un archivo cortado: el control declara más filas de las que llegaron."""
    fecha = "2026-03-02"
    generar(p.e, fecha, truncar=20)
    final = p.correr(fecha)
    p.comprobar(final == "failed", "La corrida se detiene si los totales no cuadran", f"terminó: {final}")
    publicado = p.sql("SELECT COUNT(*) FROM reporte WHERE fecha = %s", fecha)[0][0]
    p.comprobar(publicado == 0, "No publica cifras incompletas", f"publicó {publicado} filas")
    generar(p.e, fecha)
    final = p.correr(fecha)
    p.comprobar(final == "success", "Con el archivo completo termina bien", f"terminó: {final}")
    p.comprobar_reporte(fecha, p.cifras(fecha))


def _publicar_y_corregir(p: Prueba, fecha: str) -> tuple[dict, dict]:
    generar(p.e, fecha)
    original = p.cifras(fecha)
    estados = [p.correr(fecha)]
    generar(p.e, fecha, correccion=True)
    estados.append(p.correr(fecha))
    p.comprobar(estados == ["success"] * 2, "Las dos corridas terminan bien", f"terminaron: {estados}")
    return original, p.cifras(fecha)


def correccion(p: Prueba):
    """Publica un día y luego recibe el mismo archivo con un monto corregido."""
    fecha = "2026-03-02"
    original, corregido = _publicar_y_corregir(p, fecha)
    p.comprobar_reporte(fecha, corregido)
    p.comprobar_reporte(fecha, original, "reporte", "version = 1", "La versión 1 sigue intacta")
    p.comprobar_reporte(fecha, corregido, "reporte", "version = 2", "La corrección es la versión 2")


def auditoria(p: Prueba):
    """El regulador pregunta de dónde salió una cifra que ya fue corregida."""
    fecha = "2026-03-02"
    original, _ = _publicar_y_corregir(p, fecha)
    huellas = {hashlib.sha256(a.read_bytes()).hexdigest(): a for a in p.e.carpeta.rglob("*.csv")}

    actual = hashlib.sha256(p.e.entrada("transacciones", fecha).read_bytes()).hexdigest()
    origenes = p.sql("SELECT DISTINCT sha256_origen FROM fact_transacciones WHERE fecha = %s", fecha)
    p.comprobar(origenes == [(actual,)], "Cada transacción apunta a su archivo", f"apunta a {origenes}")

    citado = p.sql("SELECT DISTINCT sha256_origen FROM reporte WHERE fecha = %s AND version = 1", fecha)
    archivo = huellas.get(citado[0][0]) if len(citado) == 1 else None
    if p.comprobar(archivo, "El archivo original de la versión 1 aún existe", f"no se encontró {citado}"):
        p.comprobar(
            esperado(archivo, fecha) == original,
            "Recalcular desde ese archivo da la misma cifra",
            "la cifra recalculada es distinta",
        )


ESCENARIOS = {f.__name__: f for f in (
    idempotencia, backfill, archivo_tardio, reconciliacion, correccion, auditoria
)}


def simular(variante: str, escenario: str) -> Prueba:
    p = Prueba(variante, escenario)
    try:
        ESCENARIOS[escenario](p)
    except (psycopg2.errors.UndefinedColumn, psycopg2.errors.UndefinedTable) as error:
        p.comprobar(False, "El modelo tiene lo que pide el escenario", str(error).splitlines()[0])
    return p
