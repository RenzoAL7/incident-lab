# Tres días cargados; el segundo, dos veces.
createdb -U postgres ventas
psql -q -U postgres ventas -c "CREATE TABLE ventas (id text, fecha date, tienda text, monto numeric(12, 2))"
python3 /srv/etl/generar.py && rm /srv/etl/generar.py
hoy=$(date +%F)
for corrida in 2026-03-01 2026-03-02 2026-03-02 2026-03-03; do
  python3 /srv/etl/cargar.py $corrida > /dev/null
done
cat > /var/log/etl.log <<LOG
$hoy 02:00:01 INFO  carga 2026-03-01 iniciada
$hoy 02:00:04 INFO  carga 2026-03-01 terminada: 400 filas
$hoy 02:10:01 INFO  carga 2026-03-02 iniciada
$hoy 02:10:35 ERROR carga 2026-03-02: se perdió la conexión esperando la confirmación
$hoy 02:15:01 WARN  carga 2026-03-02: reintento 1 de 3
$hoy 02:15:05 INFO  carga 2026-03-02 terminada: 400 filas
$hoy 02:20:01 INFO  carga 2026-03-03 iniciada
$hoy 02:20:04 INFO  carga 2026-03-03 terminada: 400 filas
LOG
