"""Cliente mínimo de la API REST de Airflow (se ejecuta dentro del contenedor)."""

import json
import time
import urllib.error
import urllib.request
import uuid

URL = "http://localhost:8080"
_token = None


def pedir(metodo: str, ruta: str, cuerpo: dict | None = None) -> dict:
    global _token
    if _token is None and ruta != "/auth/token":
        _token = pedir("GET", "/auth/token")["access_token"]
    peticion = urllib.request.Request(
        URL + ruta,
        method=metodo,
        data=json.dumps(cuerpo).encode() if cuerpo is not None else None,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {_token}"},
    )
    try:
        with urllib.request.urlopen(peticion, timeout=30) as r:
            return json.loads(r.read() or "{}")
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"{metodo} {ruta}: {error.code} {error.read().decode()[:400]}") from error


def lanzar(dag: str, fecha: str, espacio: str) -> str:
    corrida = f"{espacio}_{fecha}_{uuid.uuid4().hex[:6]}"
    pedir("POST", f"/api/v2/dags/{dag}/dagRuns", {
        "dag_run_id": corrida, "logical_date": None, "conf": {"fecha": fecha, "espacio": espacio},
    })
    return corrida


def estado(dag: str, corrida: str) -> str:
    return pedir("GET", f"/api/v2/dags/{dag}/dagRuns/{corrida}")["state"]


def esperar(dag: str, corrida: str, limite: int = 300) -> str:
    fin = time.monotonic() + limite
    while time.monotonic() < fin:
        actual = estado(dag, corrida)
        if actual in ("success", "failed"):
            return actual
        time.sleep(1)
    return "sin terminar"


def backfill(dag: str, desde: str, hasta: str, espacio: str, limite: int = 300) -> list[str]:
    """Lo mismo que `airflow backfill create --reprocess-behavior completed`."""
    b = pedir("POST", "/api/v2/backfills", {
        "dag_id": dag, "from_date": f"{desde}T00:00:00-05:00", "to_date": f"{hasta}T23:59:59-05:00",
        "dag_run_conf": {"espacio": espacio}, "reprocess_behavior": "completed", "max_active_runs": 2,
    })
    fin = time.monotonic() + limite
    while time.monotonic() < fin:
        if pedir("GET", f"/api/v2/backfills/{b['id']}")["completed_at"]:
            break
        time.sleep(1)
    corridas = pedir(
        "GET",
        f"/api/v2/dags/{dag}/dagRuns?run_type=backfill&limit=100"
        f"&logical_date_gte={desde}T00:00:00-05:00&logical_date_lte={hasta}T23:59:59-05:00",
    )["dag_runs"]
    return [c["state"] for c in corridas]
