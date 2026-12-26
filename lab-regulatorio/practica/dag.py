"""Tu DAG. Funciona cuando todo sale bien; tu trabajo es que aguante cuando no."""

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import CronDataIntervalTimetable, Param, dag, task

from comun import Espacio

# Fecha de negocio: la que se pide a mano o, si no, la del intervalo de datos.
FECHA = "{{ params.fecha or ds }}"
ESPACIO = "{{ params.espacio }}"


@dag(
    dag_id="practica",
    # Corre a las 5:00 con los datos del día anterior; el reporte vence a las 7:00.
    schedule=CronDataIntervalTimetable("0 5 * * *", timezone="America/Lima"),
    # El end_date evita corridas automáticas en el laboratorio. En producción no va.
    start_date=pendulum.datetime(2026, 1, 1, tz="America/Lima"),
    end_date=pendulum.datetime(2026, 6, 30, tz="America/Lima"),
    catchup=False,
    is_paused_upon_creation=False,
    params={
        "fecha": Param(None, type=["null", "string"], format="date"),
        "espacio": Param("lab", type="string"),
    },
    tags=["ejercicio"],
)
def reporte_regulatorio():
    # En AWS: GlueJobOperator(job_name=..., script_args={"--fecha": FECHA})
    transformar = BashOperator(
        task_id="transformar",
        bash_command=f"python /lab/practica/transformar.py --espacio {ESPACIO} --fecha {FECHA}",
        pool="spark",
    )

    def paso(nombre: str):
        """Crea una tarea que ejecuta la función `nombre` de practica/cargar.py."""

        @task(task_id=nombre)
        def ejecutar(espacio, fecha):
            from practica import cargar

            getattr(cargar, nombre)(Espacio("practica", espacio), fecha)

        return ejecutar(ESPACIO, FECHA)

    transformar >> paso("cargar") >> paso("publicar")


reporte_regulatorio()
