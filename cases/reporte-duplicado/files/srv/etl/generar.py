import csv, os, random

os.makedirs("/srv/etl/entrada", exist_ok=True)
os.makedirs("/opt/lab/original", exist_ok=True)
for dia in ("2026-03-01", "2026-03-02", "2026-03-03"):
    azar = random.Random(dia)
    filas = [(f"V{dia[8:]}{i:04}", dia, azar.choice(["Lima", "Cusco", "Piura"]), f"{azar.uniform(8, 900):.2f}") for i in range(400)]
    for carpeta in ("/srv/etl/entrada", "/opt/lab/original"):
        with open(f"{carpeta}/ventas_{dia}.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["id", "fecha", "tienda", "monto"])
            w.writerows(filas)
