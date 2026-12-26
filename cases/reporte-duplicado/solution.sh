sed -i 's/^\( *\)cur.executemany(/\1cur.execute("DELETE FROM ventas WHERE fecha = %s", [fecha])\n&/' /srv/etl/cargar.py
python3 /srv/etl/cargar.py 2026-03-02
