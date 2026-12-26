"""Piezas compartidas: dónde viven los archivos y cómo conectarse al datamart.

Un "espacio" es un entorno aislado (carpeta + esquema en Postgres), para que cada
escenario empiece desde cero sin pisar a los demás.
"""

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

LAB = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Espacio:
    variante: str  # "practica" o "solucion"
    nombre: str = "lab"

    def __post_init__(self):
        if not re.fullmatch(r"[a-z_]+", f"{self.variante}_{self.nombre}"):
            raise ValueError("El espacio solo admite minúsculas y guion bajo")

    @property
    def esquema(self) -> str:
        return f"{self.variante}_{self.nombre}"

    @property
    def carpeta(self) -> Path:  # en AWS sería un prefijo de S3
        return LAB / "datos" / self.variante / self.nombre

    def entrada(self, tipo: str, fecha: str) -> Path:
        extension = "json" if tipo == "control" else "csv"
        return self.carpeta / "entrada" / f"{tipo}_{fecha}.{extension}"

    def control(self, fecha: str) -> dict:
        """Totales que declara el sistema de origen: {"filas": 627, "monto": "123.45"}."""
        return json.loads(self.entrada("control", fecha).read_text())


def conectar(espacio: Espacio):
    """Conexión con el esquema del espacio activo. `with conectar(e) as c:` es una transacción."""
    import psycopg2

    conexion = psycopg2.connect(os.environ["LAB_DSN"])
    with conexion, conexion.cursor() as cur:
        # Dos tareas a la vez no deben crear las mismas tablas.
        cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [espacio.esquema])
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS {espacio.esquema}")
        cur.execute(f"SET search_path TO {espacio.esquema}")
        cur.execute((LAB / espacio.variante / "modelo.sql").read_text())
    return conexion


def copiar_csv(cur, tabla: str, columnas: str, ruta: Path) -> None:
    """Equivale a `COPY tabla FROM 's3://...' FORMAT CSV IGNOREHEADER 1` en Redshift."""
    with ruta.open() as archivo:
        cur.copy_expert(f"COPY {tabla} ({columnas}) FROM STDIN WITH (FORMAT csv, HEADER)", archivo)


def copiar_parquet(cur, tabla: str, columnas: list[str], ruta: Path) -> None:
    """Equivale a `COPY tabla FROM 's3://...' FORMAT PARQUET` en Redshift."""
    import io

    import pyarrow.csv
    import pyarrow.parquet

    datos = pyarrow.parquet.read_table(ruta, columns=columnas, partitioning=None)
    memoria = io.BytesIO()
    pyarrow.csv.write_csv(datos, memoria)
    memoria.seek(0)
    cur.copy_expert(
        f"COPY {tabla} ({', '.join(columnas)}) FROM STDIN WITH (FORMAT csv, HEADER)", memoria
    )
