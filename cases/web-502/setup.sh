# Deja la tienda como quedó tras el despliegue: la app sana en 9000 y nginx apuntando a 8000.
chmod +x /etc/init.d/tienda
echo 'PORT=9000' > /etc/tienda.env
rc-service tienda start
rc-service nginx start
until curl -s -o /dev/null localhost:9000; do sleep 0.5; done
for i in 1 2 3; do curl -s -o /dev/null localhost; done
