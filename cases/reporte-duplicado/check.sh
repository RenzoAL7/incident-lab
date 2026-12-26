total() { psql -U postgres ventas -Atc "SELECT count(*) || '|' || coalesce(sum(monto), 0) FROM ventas WHERE fecha = '$1'"; }
archivo() { awk -F, 'NR > 1 { n++; s += $4 } END { printf "%d|%.2f", n, s }' "/opt/lab/original/ventas_$1.csv"; }
for d in 2026-03-01 2026-03-03; do
  [ "$(total $d)" = "$(archivo $d)" ] || { echo "El $d cuadraba y ahora no: $(total $d) en la tabla, $(archivo $d) en el archivo."; exit 1; }
done
debe=$(archivo 2026-03-02)
[ "$(total 2026-03-02)" = "$debe" ] || { echo "El 2 de marzo todavía no cuadra: la tabla tiene $(total 2026-03-02) y el archivo $debe (filas|monto)."; exit 1; }
python3 /srv/etl/cargar.py 2026-03-02 > /tmp/carga.txt 2>&1 || { echo "La carga falló al repetirla:"; tail -2 /tmp/carga.txt; exit 1; }
[ "$(total 2026-03-02)" = "$debe" ] || { echo "Los datos cuadraban, pero al repetir la carga se duplicaron otra vez."; exit 1; }
echo "El 2 de marzo cuadra, los otros días siguen igual y la carga se puede repetir."
