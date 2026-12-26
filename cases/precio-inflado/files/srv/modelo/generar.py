import json, os, random

ZONAS = {"Miraflores": 1.0, "Barranco": 0.8, "Lince": 0.35, "Comas": 0.0}


def avisos(semilla, n):
    azar = random.Random(semilla)
    for _ in range(n):
        techada, zona = azar.randint(45, 160), azar.choice(list(ZONAS))
        dormitorios = min(4, 1 + techada // 45)
        precio = (450 + 17 * techada + 160 * dormitorios + 1400 * ZONAS[zona]) * azar.uniform(0.9, 1.1)
        total = round(techada * azar.uniform(1.15, 1.75))
        yield {"distrito": zona, "area_total": total, "area_techada": techada, "dormitorios": dormitorios, "precio": round(precio)}


os.makedirs("/srv/modelo/datos", exist_ok=True)
for nombre, semilla, n in (("entrenamiento", 1, 800), ("evaluacion", 2, 200)):
    with open(f"/srv/modelo/datos/{nombre}.json", "w") as f:
        json.dump(list(avisos(semilla, n)), f, indent=1)

# Los avisos de hoy con los que se mide producción: el precio real va aparte.
hoy = list(avisos(3, 300))
json.dump([a["precio"] for a in hoy], open("/opt/lab/precios.json", "w"))
json.dump([{k: v for k, v in a.items() if k != "precio"} for a in hoy], open("/opt/lab/avisos.json", "w"))
