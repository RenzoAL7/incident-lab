.PHONY: check test render casos site
check:
	npm run -s check
	node scripts/casos.mjs
	for f in cases/*/*.sh machine/*.sh tests/*.sh; do bash -n "$$f" || exit 1; done
test:
	python3 -m pytest -q
render:
	kubectl kustomize deploy/k3s/overlays/prod > /dev/null
# Prueba todos los casos en la máquina real (necesita Docker).
casos:
	docker build -f docker/site.Dockerfile --target prueba .
# Sirve la página completa en http://localhost:8088
site:
	docker build -f docker/site.Dockerfile -t incident-lab:site .
	docker run --rm -p 127.0.0.1:8088:8080 incident-lab:site
