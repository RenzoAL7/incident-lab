cargado=$(psql -U postgres ventas -Atc "SELECT coalesce(sum(monto), 0) FROM ventas WHERE fecha = '2026-03-02'") || exit 1
awk -F, -v c="$cargado" 'NR > 1 { s += $4 } END {
  p = 100 * c / s
  printf "{\"ok\": %s, \"value\": \"%.0f %%\"}", (p > 99.999 && p < 100.001) ? "true" : "false", p
}' /srv/etl/entrada/ventas_2026-03-02.csv
