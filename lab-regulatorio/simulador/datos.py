"""Banco ficticio: genera los archivos de un día, con errores a propósito, y calcula
en Python puro qué cifras debería dar el reporte (para no confiar en el pipeline)."""

import csv
import json
import random
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from comun import Espacio

CLIENTES = [f"C{i:03}" for i in range(1, 61)]
CUENTAS = [(f"A{i:04}", CLIENTES[i % 60], "AHORRO" if i % 3 else "CORRIENTE") for i in range(1, 101)]
NOMBRES = "Ana Luis Rosa Jorge Carla Diego Elena Mateo Lucía Bruno".split()
APELLIDOS = "Quispe Flores Rojas Torres Vargas Castro".split()
COLUMNAS = "transaccion_id cuenta_id tipo canal moneda monto registrado_en".split()
MONEDAS = {"PEN", "USD"}


def riesgo(cliente: str, fecha: str) -> str:
    """Los clientes C001 a C010 pasan de BAJO a ALTO el día 4 de cada mes."""
    n = int(cliente[1:])
    if n <= 10:
        return "ALTO" if date.fromisoformat(fecha).day >= 4 else "BAJO"
    return ("BAJO", "MEDIO", "ALTO")[n % 3]


def a_decimal(texto: str) -> Decimal | None:
    try:
        return Decimal(texto)
    except InvalidOperation:
        return None


def generar(e: Espacio, fecha: str, filas: int = 600, correccion: bool = False, truncar: int = 0):
    """Escribe transacciones, clientes, cuentas y, al final, el archivo de control.

    correccion: el banco reenvía el día con el monto de una transacción cambiado.
    truncar:    el archivo llega cortado, pero el control declara el total original.
    """
    azar = random.Random(fecha)  # misma fecha, mismos datos
    dia = datetime.fromisoformat(fecha)
    base = [
        {
            "transaccion_id": f"T{fecha.replace('-', '')}{i:07}",
            "cuenta_id": azar.choice(CUENTAS)[0],
            "tipo": azar.choice(["DEPOSITO", "RETIRO", "TRANSFERENCIA"]),
            "canal": azar.choice(["APP", "WEB", "AGENCIA", "CAJERO"]),
            "moneda": azar.choices(["PEN", "USD"], [4, 1])[0],
            "monto": f"{azar.uniform(5, 5000):.2f}",
            "registrado_en": (dia + timedelta(seconds=azar.randrange(80_000))).isoformat(),
        }
        for i in range(filas)
    ]
    if correccion:
        base[100]["monto"] = str(Decimal(base[100]["monto"]) + 1000)

    # Retransmisiones: mismo ID, registradas más tarde; la mitad trae otro monto.
    duplicadas = []
    for i, fila in enumerate(base[20:32]):
        tarde = (datetime.fromisoformat(fila["registrado_en"]) + timedelta(hours=1)).isoformat()
        monto = fila["monto"] if i % 2 else str(Decimal(fila["monto"]) + 10)
        duplicadas.append({**fila, "registrado_en": tarde, "monto": monto})
    # Errores: cada lista de posiciones rompe una columna.
    for posiciones, columna, valor in (
        (range(0, 4), "monto", ""),
        (range(4, 6), "monto", "N/D"),
        (range(6, 9), "monto", "-50.00"),
        (range(9, 12), "cuenta_id", "A9999"),
        (range(12, 15), "transaccion_id", ""),
        (range(15, 18), "moneda", "XXX"),
    ):
        for p in posiciones:
            base[p][columna] = valor

    transacciones = base + duplicadas
    azar.shuffle(transacciones)
    montos = [a_decimal(t["monto"]) for t in transacciones]
    control = {"filas": len(transacciones), "monto": str(sum(m for m in montos if m is not None))}
    if truncar:
        transacciones = transacciones[:-truncar]

    ruta = e.entrada("transacciones", fecha)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", newline="") as f:
        w = csv.DictWriter(f, COLUMNAS)
        w.writeheader()
        w.writerows(transacciones)
    with e.entrada("clientes", fecha).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fecha", "cliente_id", "nombre", "riesgo"])
        for i, c in enumerate(CLIENTES):
            w.writerow([fecha, c, f"{NOMBRES[i % 10]} {APELLIDOS[i // 10]}", riesgo(c, fecha)])
    with e.entrada("cuentas", fecha).open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cuenta_id", "cliente_id", "tipo_cuenta"])
        w.writerows(CUENTAS)
    # El control va último: su presencia indica que la entrega está completa.
    e.entrada("control", fecha).write_text(json.dumps(control))


def esperado(ruta_transacciones, fecha: str) -> dict:
    """{(riesgo, moneda): (operaciones, monto)} según las reglas de negocio del README."""
    cliente_de = {cuenta: cliente for cuenta, cliente, _ in CUENTAS}
    vigentes = {}
    with open(ruta_transacciones, newline="") as f:
        for t in csv.DictReader(f):
            monto = a_decimal(t["monto"])
            valida = (
                t["transaccion_id"]
                and t["cuenta_id"] in cliente_de
                and t["moneda"] in MONEDAS
                and monto is not None
                and monto > 0
            )
            previa = vigentes.get(t["transaccion_id"])
            if valida and (previa is None or t["registrado_en"] > previa["registrado_en"]):
                vigentes[t["transaccion_id"]] = {**t, "monto": monto}
    total = defaultdict(lambda: (0, Decimal(0)))
    for t in vigentes.values():
        clave = (riesgo(cliente_de[t["cuenta_id"]], fecha), t["moneda"])
        operaciones, monto = total[clave]
        total[clave] = (operaciones + 1, monto + t["monto"])
    return dict(total)
