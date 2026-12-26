# Laboratorio regulatorio

Un banco ficticio debe entregar cada día un reporte de transacciones por nivel de riesgo del cliente.
Tú mantienes el pipeline: PySpark limpia los archivos, Postgres hace de Redshift y Airflow coordina.

La carpeta `practica/` tiene un pipeline que funciona cuando todo sale bien y falla en seis situaciones
reales. Tu meta es pasar de 0 a 6 escenarios superados.

## Empezar

Necesitas Docker con unos 4 GB de memoria libres.

```bash
./lab up
```

```bash
./lab verificar practica
```

Airflow queda en http://localhost:8080, sin contraseña. Al terminar, esto borra contenedores, base de
datos y archivos generados, pero no tu código:

```bash
./lab down
```

## Cómo practicar

1. Elige un escenario y simúlalo: `./lab verificar practica idempotencia`.
2. Lee qué comprobación falló y mira los datos: `./lab sql practica idempotencia`.
3. Edita `practica/`. Airflow toma los cambios solo; si cambias `dag.py`, espera unos 15 segundos.
4. Repite hasta que pase. Compara con `solucion/` solo después de intentarlo.

Cada escenario empieza de cero, en su propio esquema de Postgres y su propia carpeta dentro de `datos/`.

## Los seis escenarios

Conviene seguir este orden, porque los últimos dependen de los primeros.

### 1. `idempotencia`: el mismo día se ejecuta dos veces
Las cifras se duplican. Las claves primarias de Redshift no lo evitarían, porque son solo informativas.
- **Dónde:** `cargar()` en `practica/cargar.py`.
- **Pista:** ¿qué debería pasar con las filas de esa fecha antes de insertar?

### 2. `reconciliacion`: llega un archivo cortado
El archivo `control_FECHA.json` declara cuántas filas y qué monto envió el origen, pero nadie lo revisa.
- **Dónde:** una tarea nueva en `practica/dag.py` y su función en `practica/cargar.py`.
- **Pista:** `Espacio.control(fecha)` lee ese archivo. El total incluye las filas inválidas y duplicadas.
- **Piensa:** ¿tiene sentido reintentar este fallo?

### 3. `archivo_tardio`: el archivo no llega a tiempo
El DAG falla enseguida, cuando debería esperar y avisar. En el laboratorio, el reporte vence 90 segundos
después de lanzar la corrida.
- **Dónde:** `practica/dag.py` y un archivo nuevo para el aviso, que debe insertar una fila en `alertas`.
- **Pista:** `@task.sensor` con `mode="reschedule"` para esperar y `DeadlineAlert` para avisar.
  El parámetro `sla` de Airflow 2 ya no existe en Airflow 3.

### 4. `backfill`: se reprocesan dos días de cinco
Se pierden archivos de otras fechas y `dim_cliente` olvida qué riesgo tenía cada cliente en el pasado.
- **Dónde:** la escritura en `practica/transformar.py`, y `dim_cliente` en `modelo.sql` y `cargar.py`.
- **Pista:** ¿qué borra `mode("overwrite")` en la raíz de una tabla particionada? Para el historial, usa
  SCD tipo 2 con las columnas `vigente_desde` y `vigente_hasta` (esta última exclusiva).

### 5. `correccion`: el banco corrige un día ya reportado
La cifra nueva reemplaza a la anterior y no queda registro de lo que se publicó.
- **Dónde:** `publicar()` y la tabla `reporte`.
- **Pista:** agrega una columna `version` que empiece en 1. `reporte_vigente` debe mostrar solo la última.

### 6. `auditoria`: ¿de dónde salió esta cifra?
El regulador pregunta por la versión 1, pero su archivo de origen ya fue reemplazado.
- **Dónde:** `transformar.py` y las tablas `fact_transacciones` y `reporte`.
- **Pista:** agrega `sha256_origen` a ambas tablas y guarda una copia de cada archivo recibido.

## Reglas de negocio

- Una transacción es válida si tiene identificador, su cuenta existe, su moneda es PEN o USD y su monto es
  mayor que cero.
- Si un identificador se repite, vale el registro con `registrado_en` más reciente.
- El reporte usa el riesgo que tenía el cliente **ese día**, no el actual.

## Explorar por tu cuenta

```bash
./lab datos 2026-03-10 --dias 3 --filas 100000
```

```bash
./lab correr solucion 2026-03-10
```

```bash
./lab sql solucion
```

## Llevarlo a AWS

| Aquí | En AWS |
|---|---|
| `datos/` | S3 |
| `transformar.py` con Spark 4.1.1 | Job de Glue 6.0, que usa esa misma versión |
| `BashOperator` | `GlueJobOperator` |
| `copiar_csv` y `copiar_parquet` | `COPY ... FROM 's3://...'` |
| Postgres | Redshift Serverless, con `DISTKEY` y `SORTKEY` |
| Airflow en Docker | MWAA |

Lo que este laboratorio no enseña: permisos IAM, redes, costos y rendimiento con mucho volumen. Antes de
crear recursos en AWS, configura una alerta de presupuesto.
