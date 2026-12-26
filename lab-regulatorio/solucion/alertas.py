"""Callback del DeadlineAlert. Aquí iría el correo, Slack o PagerDuty."""

from comun import Espacio, conectar


def avisar_retraso(context: dict, **_) -> None:
    corrida = context["dag_run"]
    if corrida["run_type"] == "backfill":
        return  # la hora límite de una fecha pasada ya no aplica
    conf = corrida["conf"] or {}
    fecha = conf.get("fecha") or str(corrida["logical_date"])[:10]
    with conectar(Espacio("solucion", conf.get("espacio", "lab"))) as conexion, conexion.cursor() as cur:
        cur.execute(
            "INSERT INTO alertas (fecha, mensaje) VALUES (%s, %s)",
            [fecha, f"El reporte del {fecha} aún no se publica y se acerca la hora límite"],
        )
