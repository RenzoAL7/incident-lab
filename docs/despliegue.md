# Despliegue

Sigue el mismo camino que `peru-spend-tracker`.

1. Un push a `main` construye la imagen `ghcr.io/renzoal7/incident-lab` para ARM64.
2. Antes de publicarla, el workflow juega cada caso en la máquina real y revisa lo que sirve el sitio.
3. El job `promote` ejecuta `scripts/promote.py`: copia `deploy/k3s` a `apps/incident-lab` en
   `RenzoAL7/K3s-Cortex`, fija el digest y hace un commit directo en `main`, sin PR.
4. Argo CD lo aplica. Para revertir, se revierte ese commit en K3s-Cortex.

En las PR, `ci.yml` revisa el código, los manifiestos y los casos. `monitor.yml` revisa el sitio público cada
3 horas y abre un issue si algo falla.

## Primera publicación

En este orden:

1. **Secreto.** Agrega `CORTEX_REPO_TOKEN` a este repositorio, como en `peru-spend-tracker`.
2. **DNS.** En Cloudflare, crea un registro `A` llamado `incident-lab` hacia la IP del balanceador, con el
   proxy activado.
3. **Argo CD.** En K3s-Cortex, copia `deploy/argocd/incident-lab-application.yaml` a `clusters/rnz-prod/` y
   agrégalo a su `kustomization.yaml`. Hasta el paso 4 la aplicación aparece con error, porque su carpeta
   todavía no existe.
4. **Push a `main`** de este repositorio.
5. **Imagen pública.** Si GHCR creó el paquete como privado, cámbialo a público: el clúster descarga sin
   credenciales.

## Decisiones

- **La máquina vive en `machine/<hash>/`.** Hay dos réplicas; durante un despliegue la vieja podría recibir el
  pedido de una máquina nueva. Con el hash en la ruta responde 404, que no se guarda en caché, en vez de
  entregar la suya con el nombre de la otra.
- **Caché.** Las fotos y el disco se guardan un año y Cloudflare los sirve sin llegar a la VM. HTML, JS y CSS
  se revalidan en cada visita.
- **CSP.** `'wasm-unsafe-eval'` compila el emulador, `worker-src blob:` es su temporizador y
  `style-src 'unsafe-inline'` lo necesita xterm.js. No se permite `eval()` ni conexiones a otros sitios, salvo
  la analítica sin cookies de Cloudflare.
- **El pod no tiene salida a la red.** Solo recibe pedidos de Traefik.
- **El Linux es de 32 bits,** porque es lo que emula v86. En el runner ARM sus paquetes se instalan con QEMU.
