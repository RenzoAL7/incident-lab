# Entrena el modelo v2 y levanta la API, que todavía arma las variables como en la v1.
chmod +x /etc/init.d/modelo
cd /srv/modelo && python3 generar.py && rm generar.py
python3 entrenar.py > /var/log/entrenamiento.log
rc-service modelo start
until ss -ltn | grep -q :8500; do sleep 0.5; done
