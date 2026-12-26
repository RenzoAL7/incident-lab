"""Entrena una regresión lineal con el histórico y guarda sus coeficientes en modelo.json."""

import json

from variables import variables

avisos = json.load(open("/srv/modelo/datos/entrenamiento.json"))
X = [variables(a) for a in avisos]
y = [a["precio"] for a in avisos]
n = len(X[0])

# Mínimos cuadrados: resuelve (X'X) w = X'y por eliminación de Gauss.
M = [[sum(f[i] * f[j] for f in X) for j in range(n)] + [sum(f[i] * p for f, p in zip(X, y))] for i in range(n)]
for i in range(n):
    pivote = M[i][i]
    M[i] = [v / pivote for v in M[i]]
    for k in range(n):
        if k != i:
            M[k] = [a - M[k][i] * b for a, b in zip(M[k], M[i])]

pesos = [round(fila[n], 4) for fila in M]
json.dump({"version": "v2", "pesos": pesos}, open("/srv/modelo/modelo.json", "w"))
print(f"modelo v2 entrenado con {len(avisos)} avisos, pesos {pesos}")
