nginx -t 2>/dev/null || { echo "La configuración de nginx tiene un error: revisa nginx -t."; exit 1; }
# Una app que está arrancando merece unos segundos; una caída, no.
responde() {
  for i in $(seq 40); do
    ss -ltnp | grep -q '"python3"' && break
    pgrep -f /srv/tienda/app.py >/dev/null || break
    sleep 0.5
  done
  for i in 1 2 3; do
    curl -s -m 5 localhost | grep "Tienda" >/dev/null && return
    sleep 0.5
  done
  return 1
}
responde || { echo "La tienda todavía no responde bien en localhost."; exit 1; }
# El arreglo tiene que sobrevivir a un reinicio: lo que se arrancó a mano desaparece.
{ rc-service tienda stop; pkill -f /srv/tienda/app.py; rc-service tienda start; nginx -s reload; } >/dev/null 2>&1
responde || { echo "Funcionaba, pero dejó de responder al reiniciar los servicios."; exit 1; }
echo "La tienda responde y el arreglo resiste un reinicio."
