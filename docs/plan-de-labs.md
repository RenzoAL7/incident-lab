# Cómo se hacen los labs

Cada lab es un servidor Linux de verdad, ya roto, que corre dentro del navegador de quien practica.
No es una terminal dibujada: tiene kernel, procesos, puertos, registros y disco propios. Por eso
funciona cualquier comando y se acepta cualquier arreglo que resuelva el problema.

## Qué hace que se sienta real

| Decisión | Por qué |
|---|---|
| **El servidor abre ya roto** | Los servicios están corriendo y el error ya ocurrió. Nadie espera un arranque ni ve cómo se prepara el caso. |
| **La alerta cuenta el síntoma, no la causa** | Es lo que recibes en una guardia: "la tienda responde 502", no "el puerto está mal". |
| **El síntoma se mide en vivo** | Una sonda dentro del servidor lo mide cada pocos segundos. La cabecera está roja mientras falla y verde cuando se recupera. |
| **Los registros los escriben los programas** | El `connect() failed (111: Connection refused)` lo escribe nginx porque de verdad no puede conectarse. |
| **Las fechas coinciden** | El reloj del servidor, los archivos y los datos están en el día de la historia. |
| **Se comprueba el resultado, no los comandos** | "Comprobar arreglo" mide si el sistema funciona, si resiste un reinicio o una repetición y si nada más se dañó. |
| **Es desechable** | Se puede borrar todo. "Empezar de cero" lo devuelve al inicio y al cerrar la pestaña desaparece. |

Si algo no se puede hacer real en este servidor, no se finge: el caso se rediseña o va a otro motor.

## Qué pasa al abrir un caso

1. El navegador descarga la **foto** del caso: la memoria del servidor en el instante en que quedó roto
   (unos 30 MB; después queda en caché).
2. El emulador [v86](https://github.com/copy/v86) la restaura en menos de un segundo y los procesos
   continúan donde estaban.
3. La terminal se conecta al puerto serie del servidor.
4. Un agente dentro del servidor recibe la sonda y la comprobación por un segundo puerto serie.
5. Los archivos del disco se descargan según se usan. Los que ese caso necesita se piden juntos al inicio.

Nada se ejecuta en el clúster: el pod solo entrega archivos, con una o con mil personas practicando.

## Anatomía de un caso

```
cases/web-502/
  case.json     alerta, resumen para la portada, meta, tres pistas y explicación (`comandos` entre comillas invertidas)
  files/        archivos que se copian al servidor, con su ruta real
  setup.sh      deja el sistema roto y andando
  probe.sh      mide el síntoma: {"ok": false, "value": "502"}
  check.sh      sale con 0 si está arreglado; si no, dice qué falta
  solution.sh   un arreglo válido; solo lo usan las pruebas y no se publica
```

Al construir la imagen:

1. `machine/foto.mjs` enciende el Linux una vez y guarda la foto base.
2. `machine/preparar.mjs` aplica cada caso sobre esa base y guarda su propia foto.
3. `tests/cases.mjs` abre cada foto y exige que el servidor mida lo que anuncia la portada
   (`metric.start`), que la comprobación **falle** al inicio y que **pase** con la solución. Si un caso
   no cumple, la imagen no se publica.

## Agregar un caso

1. Copia una carpeta de `cases/` y cambia sus archivos.
2. Prueba todos los casos con `make casos`.
3. Juégalo en `http://localhost:8088` con `make site`.

La página no se toca: la lista se arma con lo que haya en `cases/`.

### Antes de publicarlo

- [ ] La causa es algo que pasa en trabajos reales y se explica en dos frases.
- [ ] Se puede descubrir leyendo el sistema, sin adivinar.
- [ ] Hay al menos dos formas de arreglarlo y la comprobación acepta ambas.
- [ ] Un parche que solo tapa el síntoma no pasa la comprobación.
- [ ] El mensaje de error de la comprobación dice qué falta, sin dar la solución.
- [ ] Las pistas van de dónde mirar, a qué comparar, a qué cambiar.
- [ ] Alguien que no lo escribió lo resolvió en el tiempo indicado.

## Qué motor usa cada rol

| Rol | Motor | Estado |
|---|---|---|
| DevOps, Data Engineer, ML Engineer | Servidor Linux: nginx, Postgres 17, Python 3.12, git, vim | Funciona |
| Full Stack | El mismo servidor, con una vista del sitio junto a la terminal | Fase 2 |
| Data Scientist | Cuaderno de Python en el navegador (Pyodide, con pandas y scikit-learn) | Fase 3 |
| Architect | Decisiones con consecuencias sobre tráfico, costo y caídas; sin código | Fase 3 |

ML Engineer comparte el servidor porque sus incidentes suelen estar alrededor del modelo (variables,
versiones, datos viejos) y no en entrenarlo. Data Scientist sí necesita el cuaderno: dentro del servidor
emulado, un entrenamiento pequeño con scikit-learn tarda unos 26 segundos; en Pyodide, un bosque de 100
árboles con 5,000 filas tarda 5.

## Casos

### Fase 1: nueve casos, un solo motor

| Rol | Caso | Qué está roto | Qué exige la comprobación | Estado |
|---|---|---|---|---|
| DevOps | La tienda responde 502 | nginx apunta al puerto de la versión anterior | Responde 200 después de reiniciar | Listo |
| DevOps | El disco se llenó | Un registro sin rotación deja a la app sin espacio | Hay espacio, los datos siguen y el registro rota | Por hacer |
| DevOps | El certificado venció | Se renovó, pero nginx sirve el anterior | Sirve el vigente y la renovación recarga nginx | Por hacer |
| Data Engineer | Las ventas salen al doble | La carga no es idempotente | Cuadra con el archivo y se puede repetir | Listo |
| Data Engineer | El reporte salió incompleto | Se publica aunque falte el archivo de una tienda | Sin el archivo no publica; cuando llega, sí | Por hacer |
| Data Engineer | El reproceso borró correcciones | Recalcular un mes pisa los ajustes de Finanzas | Los ajustes se conservan y el cálculo se puede repetir | Por hacer |
| ML Engineer | El modelo v2 infla los precios | La API calcula una variable distinto que el entrenamiento | El error en producción iguala al de la evaluación | Listo |
| ML Engineer | El modelo nuevo es peor | Se publica solo, sin compararlo con el anterior | Vuelve el anterior y uno peor ya no se publica | Por hacer |
| ML Engineer | Predicciones con datos viejos | La tarea que actualiza las variables falla en silencio | Datos al día y un aviso si vuelve a fallar | Por hacer |

### Fase 2: Full Stack

Doble cobro al reintentar un pago, una página lenta por consultas N+1 y precios viejos por la caché.

### Fase 3: Data Scientist y Architect

- **Data Scientist:** fuga de datos, prueba A/B detenida antes de tiempo y muestra sesgada.
- **Architect:** punto único de fallo, costo disparado y región caída.

La página muestra solo casos que ya se pueden jugar.

## Límites

- **32 bits y sin internet.** No corren Docker, Kubernetes, Spark ni Airflow. Para esos dos últimos está
  [lab-regulatorio](../lab-regulatorio/README.md), que se ejecuta en tu máquina con Docker.
- **Python puro va bien; pandas y scikit-learn, no.** Los casos del servidor evitan librerías pesadas.
- **La primera apertura depende de la conexión:** unos 40 MB entre la foto y los archivos del caso.
- **En el celular se puede leer y probar,** pero escribir comandos es incómodo. La página agrega teclas
  como Tab, Ctrl C y Esc.
- **El avance vive en ese navegador.** No hay cuentas ni tabla de posiciones.
- **`check.sh` viaja a la página,** así que alguien curioso puede leerlo. Sirve para practicar, no para
  evaluar candidatos.
