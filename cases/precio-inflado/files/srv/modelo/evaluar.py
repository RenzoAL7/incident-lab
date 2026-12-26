"""Evalúa modelo.json con avisos que no vio al entrenar."""

import json

from variables import variables

pesos = json.load(open("/srv/modelo/modelo.json"))["pesos"]
avisos = json.load(open("/srv/modelo/datos/evaluacion.json"))
errores = [abs(sum(w * v for w, v in zip(pesos, variables(a))) - a["precio"]) / a["precio"] for a in avisos]
print(f"error medio en {len(avisos)} avisos: {100 * sum(errores) / len(errores):.1f} %")
