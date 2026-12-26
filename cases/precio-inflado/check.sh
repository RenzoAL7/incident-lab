# Una API que está arrancando merece unos segundos; una caída, no.
esperar() {
  for i in $(seq 40); do
    ss -ltnp | grep -q '"python3"' && return
    pgrep -f /srv/modelo/api.py >/dev/null || return
    sleep 0.5
  done
}
revisar() {
  esperar
  error=$(sh /opt/lab/error.sh) || { echo "La API no responde. Revisa rc-service modelo status y /var/log/modelo.log."; exit 1; }
  awk -v e="$error" 'BEGIN { exit !(e < 8) }' || { echo "$1 el error en producción es del $error %. Debe bajar del 8 %."; exit 1; }
}
revisar "Todavía no:"
{ rc-service modelo stop; pkill -f /srv/modelo/api.py; rc-service modelo start; } >/dev/null 2>&1
revisar "Mejoró, pero al reiniciar la API"
echo "El error en producción es del $error %, como en la evaluación, y se mantiene al reiniciar."
