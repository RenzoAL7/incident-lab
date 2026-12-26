"""DAG de referencia: cada protección responde a uno de los seis escenarios."""

from datetime import timedelta

import pendulum
from airflow.exceptions import AirflowFailException
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import (
    CronDataIntervalTimetable,
    DeadlineAlert,
    DeadlineReference,
    Param,
    SyncCallback,
    dag,
    task,
)

from comun import Espacio

# Fecha de negocio: la que se pide a mano o, si no, la del intervalo de datos.
FECHA = "{{ params.fecha or ds }}"
ESPACIO = "{{ params.espacio }}"


@dag(
    dag_id="solucion",
    # Corre a las 5:00 con los datos del día anterior; el reporte vence a las 7:00.
    schedule=CronDataIntervalTimetable("0 5 * * *", timezone="America/Lima"),
    # El end_date evita corridas automáticas en el laboratorio. En producción no va.
    start_date=pendulum.datetime(2026, 1, 1, tz="America/Lima"),
    end_date=pendulum.datetime(2026, 6, 30, tz="America/Lima"),
    catchup=False,
    is_paused_upon_creation=False,
    # Tiempo a escala: "vence" a los 90 s y se avisa a los 30 s. En producción sería
    # DAGRUN_LOGICAL_DATE + 25 h 30 min: las 6:30, media hora antes del vencimiento.
    deadline=DeadlineAlert(
        reference=DeadlineReference.DAGRUN_QUEUED_AT,
        interval=timedelta(seconds=30),
        callback=SyncCallback("solucion.alertas.avisar_retraso"),
    ),
    params={
        "fecha": Param(None, type=["null", "string"], format="date"),
        "espacio": Param("lab", type="string"),
    },
    default_args={"retries": 1, "retry_delay": timedelta(seconds=5)},
    tags=["referencia"],
)
def reporte_regulatorio():
    # mode="reschedule" libera el worker entre una revisión y otra.
    @task.sensor(poke_interval=5, timeout=300, mode="reschedule")
    def esperar_archivo(espacio, fecha) -> bool:
        return Espacio("solucion", espacio).entrada("control", fecha).exists()

    # En AWS: GlueJobOperator(job_name=..., script_args={"--fecha": FECHA})
    transformar = BashOperator(
        task_id="transformar",
        bash_command=f"python /lab/solucion/transformar.py --espacio {ESPACIO} --fecha {FECHA}",
        pool="spark",
    )

    def paso(nombre: str):
        @task(task_id=nombre)
        def ejecutar(espacio, fecha):
            from solucion import cargar

            try:
                getattr(cargar, nombre)(Espacio("solucion", espacio), fecha)
            except cargar.NoCuadra as error:
                raise AirflowFailException(str(error)) from error  # falla sin reintentar

        return ejecutar(ESPACIO, FECHA)

    (
        esperar_archivo(ESPACIO, FECHA)
        >> transformar
        >> paso("validar")
        >> paso("cargar")
        >> paso("reconciliar")
        >> paso("publicar")
    )


reporte_regulatorio()
