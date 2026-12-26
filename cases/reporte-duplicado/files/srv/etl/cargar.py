"""Carga las ventas de un día. Uso: python3 cargar.py 2026-03-02"""

import csv
import sys

import psycopg2

fecha = sys.argv[1]
with open(f"/srv/etl/entrada/ventas_{fecha}.csv", newline="") as f:
    filas = [(v["id"], v["fecha"], v["tienda"], v["monto"]) for v in csv.DictReader(f)]

with psycopg2.connect(dbname="ventas", user="postgres") as conexion, conexion.cursor() as cur:
    cur.executemany("INSERT INTO ventas VALUES (%s, %s, %s, %s)", filas)

print(f"carga {fecha} terminada: {len(filas)} filas")
