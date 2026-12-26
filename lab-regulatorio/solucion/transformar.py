"""Job PySpark. En Glue, los argumentos llegarían por getResolvedOptions y las rutas serían s3://"""

import argparse
import hashlib
import json
import shutil

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

from comun import Espacio

# Todo entra como texto: así un monto "N/D" se puede rechazar con su motivo en vez de perderse.
ESQUEMA = StructType([
    StructField(c, StringType())
    for c in ("transaccion_id", "cuenta_id", "tipo", "canal", "moneda", "monto", "registrado_en")
])
ESQUEMA_CUENTAS = "cuenta_id STRING, cliente_id STRING, tipo_cuenta STRING"


def transformar(spark: SparkSession, e: Espacio, fecha: str) -> dict:
    origen = e.entrada("transacciones", fecha)
    sha256 = hashlib.sha256(origen.read_bytes()).hexdigest()

    # Copia inmutable del insumo, nombrada por su hash. En S3: versionado u Object Lock.
    archivo = e.carpeta / "archivo" / f"{sha256}.csv"
    archivo.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(origen, archivo)

    crudo = spark.read.csv(str(archivo), header=True, schema=ESQUEMA)
    cuentas = spark.read.csv(str(e.entrada("cuentas", fecha)), header=True, schema=ESQUEMA_CUENTAS)

    evaluado = (
        crudo.withColumn("importe", F.expr("try_cast(monto AS DECIMAL(18, 2))"))
        .join(F.broadcast(cuentas.select("cuenta_id", "cliente_id")), "cuenta_id", "left")
        .withColumn(
            "motivo",
            F.when(F.col("transaccion_id").isNull(), "sin identificador")
            .when(F.col("cliente_id").isNull(), "cuenta inexistente")
            .when(F.col("moneda").isNull() | ~F.col("moneda").isin("PEN", "USD"), "moneda inválida")
            .when(F.col("importe").isNull(), "monto ausente o no numérico")
            .when(F.col("importe") <= 0, "monto no positivo"),
        )
        .cache()
    )

    # Primero se rechaza y luego se deduplica: si no, todas las filas sin ID
    # parecerían duplicados de una sola.
    reciente = Window.partitionBy("transaccion_id").orderBy(F.col("registrado_en").desc())
    validas = (
        evaluado.where("motivo IS NULL")
        .withColumn("orden", F.row_number().over(reciente))
        .where("orden = 1")
        .select(
            "transaccion_id", F.lit(fecha).cast("date").alias("fecha"), "cuenta_id", "cliente_id",
            "tipo", "canal", "moneda", F.col("importe").alias("monto"),
            F.col("registrado_en").cast("timestamp_ntz").alias("registrado_en"),
            F.lit(origen.name).alias("archivo_origen"), F.lit(sha256).alias("sha256_origen"),
        )
        .cache()
    )

    # Se sobrescribe solo la partición de esta fecha.
    validas.coalesce(1).write.mode("overwrite").parquet(str(e.carpeta / "curado" / f"fecha={fecha}"))
    evaluado.where("motivo IS NOT NULL").coalesce(1).write.mode("overwrite").parquet(
        str(e.carpeta / "rechazado" / f"fecha={fecha}")
    )

    leido = evaluado.agg(
        F.count("*").alias("filas"), F.sum("importe").alias("monto"), F.count("motivo").alias("malas")
    ).first()
    limpio = validas.agg(F.count("*").alias("filas"), F.sum("monto").alias("monto")).first()
    return {
        "filas_leidas": leido.filas,
        "monto_leido": str(leido.monto),
        "filas_rechazadas": leido.malas,
        "filas_duplicadas": leido.filas - leido.malas - limpio.filas,
        "filas_validas": limpio.filas,
        "monto_valido": str(limpio.monto),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--espacio", required=True)
    p.add_argument("--fecha", required=True)
    args = p.parse_args()
    espacio = Espacio("solucion", args.espacio)
    spark = (
        SparkSession.builder.master("local[2]")
        .config("spark.driver.memory", "700m")
        .config("spark.sql.shuffle.partitions", "4")  # el valor por defecto, 200, es para un clúster
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    resumen = transformar(spark, espacio, args.fecha)
    destino = espacio.carpeta / "resumen" / f"{args.fecha}.json"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(resumen))
    print(resumen)
