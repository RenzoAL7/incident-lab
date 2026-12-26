# Error medio (%) de la API en los avisos de hoy, que no están en /srv/modelo.
curl -sf -m 10 -d @/opt/lab/avisos.json http://127.0.0.1:8500/ \
  | jq -er --slurpfile real /opt/lab/precios.json \
    '[., $real[0]] | transpose | map((.[0] - .[1]) / .[1] | fabs) | add / length * 1000 | round / 10'
