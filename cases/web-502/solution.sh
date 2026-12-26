sed -i 's/127.0.0.1:8000/127.0.0.1:9000/' /etc/nginx/http.d/tienda.conf
nginx -s reload
sleep 1
