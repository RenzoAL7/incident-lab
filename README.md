# Incident Lab

Practica incidentes de producción en un servidor Linux real que corre dentro de tu navegador. Cada caso
abre con algo roto: lees la alerta, investigas en la terminal, lo arreglas y compruebas el resultado.

| Rol | Caso |
|---|---|
| DevOps | La tienda responde 502 |
| Data Engineer | Las ventas del 2 de marzo salen al doble |
| ML Engineer | El modelo v2 infla los precios |

## Cómo funciona

El emulador [v86](https://github.com/copy/v86) restaura en el navegador la memoria de un Alpine Linux con
nginx, Postgres y Python ya corriendo y con el error ya ocurrido. Una sonda dentro del servidor mide el
síntoma en vivo. No hay servidores por visitante: el sitio solo entrega archivos.

- [Cómo se hacen los labs](docs/plan-de-labs.md): diseño, formato de un caso, roles y fases.
- [Despliegue](docs/despliegue.md): imágenes, promoción a K3s-Cortex y primera publicación.

## Usarlo en tu máquina

Necesitas Docker. La primera construcción tarda unos minutos y deja la página en http://localhost:8088.

```bash
make site
```

Para probar que cada caso empieza roto y que su solución lo arregla:

```bash
make casos
```

## Versión con Spark y Airflow

[lab-regulatorio](lab-regulatorio/README.md) es un laboratorio aparte, con PySpark, Airflow y Postgres en
Docker, para practicar un pipeline con seis fallas de un reporte regulatorio.

## Licencias de terceros

v86 (BSD-2-Clause), xterm.js (MIT), Instrument Sans e IBM Plex Mono (OFL-1.1). La máquina contiene paquetes
de [Alpine Linux 3.21](https://pkgs.alpinelinux.org/packages?branch=v3.21), cada uno con su propia licencia.
