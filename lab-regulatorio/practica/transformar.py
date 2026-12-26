"""Job PySpark. La limpieza ya funciona; el problema está en cómo se escribe y qué no se registra."""

import argparse

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F

from comun import Espacio

ESQUEMA = """transaccion_id STRING, cuenta_id STRING, tipo STRING, canal STRING,
             moneda STRING, monto STRING, registrado_en STRING"""
ESQUEMA_CUENTAS = "cuenta_id STRING, cliente_id STRING, tipo_cuenta STRING"


def transformar(spark: SparkSession, e: Espacio, fecha: str) -> None:
    crudo = spark.read.csv(str(e.entrada("transacciones", fecha)), header=True, schema=ESQUEMA)
    cuentas = spark.read.csv(str(e.entrada("cuentas", fecha)), header=True, schema=ESQUEMA_CUENTAS)

    reciente = Window.partitionBy("transaccion_id").orderBy(F.col("registrado_en").desc())
    validas = (
        crudo.withColumn("monto", F.expr("try_cast(monto AS DECIMAL(18, 2))"))
        .join(F.broadcast(cuentas.select("cuenta_id", "cliente_id")), "cuenta_id")
        .where("transaccion_id IS NOT NULL AND moneda IN ('PEN', 'USD') AND monto > 0")
        .withColumn("orden", F.row_number().over(reciente))
        .where("orden = 1")
        .withColumn("fecha", F.lit(fecha).cast("date"))
        .select(
            "transaccion_id", "cuenta_id", "cliente_id", "tipo", "canal", "moneda", "monto",
            F.col("registrado_en").cast("timestamp_ntz").alias("registrado_en"), "fecha",
        )
    )
    validas.write.mode("overwrite").partitionBy("fecha").parquet(str(e.carpeta / "curado"))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--espacio", required=True)
    p.add_argument("--fecha", required=True)
    args = p.parse_args()
    spark = (
        SparkSession.builder.master("local[2]")
        .config("spark.driver.memory", "700m")
        .config("spark.sql.shuffle.partitions", "4")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    transformar(spark, Espacio("practica", args.espacio), args.fecha)
