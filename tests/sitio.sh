#!/usr/bin/env bash
# Levanta la imagen con las mismas restricciones que en el clúster y revisa lo que sirve.
# Uso: tests/sitio.sh <imagen> <versión esperada en las URLs>
set -euo pipefail
imagen=$1 version=$2 url=http://127.0.0.1:${PUERTO:-8088}
contenedor=$(docker run -d --read-only --tmpfs /tmp:rw,noexec,nosuid,size=32m \
  --cap-drop ALL --security-opt no-new-privileges -p "127.0.0.1:${PUERTO:-8088}:8080" "$imagen")
trap 'docker rm -f "$contenedor" > /dev/null' EXIT
falla() { echo "FALLA: $1"; exit 1; }
cabecera() { curl -fsSI -H 'Accept-Encoding: gzip' "$url/$1" | tr -d '\r' | grep -i "^$2:" || true; }

for _ in $(seq 1 20); do curl -fsS "$url/healthz" > /dev/null 2>&1 && break; sleep 1; done
portada=$(curl -fsS "$url/")
grep -q "<title>Incident Lab</title>" <<< "$portada" || falla "la portada no es la esperada"
grep -q "app.js?v=$version" <<< "$portada" || falla "las URLs no llevan la versión $version"
! grep -q "?v=dev" <<< "$portada" || falla "quedó ?v=dev en la portada"
[ "$(curl -s -o /dev/null -w '%{http_code}' "$url/no-existe")" = 404 ] || falla "/no-existe no da 404"

# La máquina: su carpeta lleva el hash del contenido y se guarda en caché; un 404, nunca.
carpeta=$(curl -fsS "$url/maquina.js" | grep -oE 'machine/[0-9a-f]{12}' | head -1)
[ -n "$carpeta" ] || falla "maquina.js no apunta a una máquina publicada"
casos=$(curl -fsS "$url/cases/index.json" | python3 -c 'import json,sys; print(*[c["id"] for c in json.load(sys.stdin)])')
[ -n "$casos" ] || falla "no hay casos"
for ruta in "$carpeta/fs.json" $(printf "$carpeta/estados/%s.bin.zst $carpeta/estados/%s.json " $(for c in $casos; do echo "$c $c"; done)); do
  grep -q immutable <<< "$(cabecera "$ruta" cache-control)" || falla "$ruta no se guarda en caché"
done
faltante=$(curl -sI "$url/machine/000000000000/fs.json" | tr -d '\r')
grep -q " 404 " <<< "$faltante" && grep -qi "^cache-control: no-cache$" <<< "$faltante" || falla "un 404 de la máquina se guardaría en caché"

for id in $casos; do
  ! curl -fsS "$url/cases/$id.json" | grep -q "solution" || falla "$id publica su solución"
done
for ruta in "" app.js styles.css cases/index.json; do
  grep -qi "no-cache" <<< "$(cabecera "$ruta" cache-control)" || falla "/$ruta no se revalida"
done
grep -q "application/wasm" <<< "$(cabecera vendor/v86/v86.wasm content-type)" || falla "el emulador no se sirve como wasm"
grep -q "wasm-unsafe-eval" <<< "$(cabecera "" content-security-policy)" || falla "falta la política de seguridad"
for ruta in favicon.svg vendor/xterm/xterm.mjs vendor/xterm/addon-fit.mjs vendor/fuentes/ibm-plex-mono-latin-400-normal.woff2; do
  curl -fsS -o /dev/null "$url/$ruta" || falla "falta /$ruta"
done
echo "ok     sitio: $(wc -w <<< "$casos" | tr -d ' ') casos en $carpeta"
