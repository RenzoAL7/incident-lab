# Etapa 1: el Linux de 32 bits que verá quien practique.
# (Docker avisa por la plataforma fija; aquí es a propósito: v86 solo emula 32 bits.)
FROM --platform=linux/386 i386/alpine:3.21 AS rootfs
COPY machine/rootfs.sh /tmp/
COPY machine/agent.py /opt/lab/agent.py
RUN sh /tmp/rootfs.sh

# Etapa 2: convierte ese Linux al formato de v86, lo enciende una vez y guarda la foto.
# El resultado no depende de la arquitectura, así que corre en la del constructor.
FROM --platform=$BUILDPLATFORM node:24.22.1-alpine AS machine
RUN apk add --no-cache python3 zstd
WORKDIR /build
# Herramientas y BIOS de v86, del mismo commit que la versión de npm fijada en package.json.
ARG V86=https://raw.githubusercontent.com/copy/v86/3d290f2
ADD --checksum=sha256:546b0ce7d0b172fa855587209318a8d473bce6de23fa327ceeb5b6c115fda23f $V86/tools/fs2json.py tools/
ADD --checksum=sha256:7bfb94736afbb9753b6deea922184eec2f9b205be0214bc5f9866cf990bfa77c $V86/tools/copy-to-sha256.py tools/
ADD --checksum=sha256:73e3f359102e3a9982c35fce98eb7cd08f18303ac7f1ba6ebfbe6cdc1c244d98 $V86/bios/seabios.bin bios/
ADD --checksum=sha256:a4bc0d80cc3ca028c73dafa8fee396b8d054ce87ebd8abfbd31b06b437607880 $V86/bios/vgabios.bin bios/
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY --from=rootfs /tmp/rootfs.tar ./
RUN mkdir -p out && python3 tools/fs2json.py --zstd --out out/fs.json rootfs.tar \
    && mkdir out/fs && python3 tools/copy-to-sha256.py rootfs.tar out/fs > /dev/null 2>&1 \
    && find out/fs -name '*.bin' -exec zstd -q --rm -12 {} + \
    && test "$(ls out/fs | wc -l)" -gt 1000
COPY machine/maquina.mjs machine/foto.mjs machine/
RUN node machine/foto.mjs out

# Etapa 3: una foto por caso, ya preparada, para que abra al instante.
FROM machine AS casos
COPY scripts/casos.mjs scripts/
COPY machine/preparar.mjs machine/
COPY cases cases
RUN ls cases | xargs -P 4 -I{} node machine/preparar.mjs out {} \
    && rm out/base.bin && zstd -q -19 -T0 --rm out/estados/*.bin && chmod -R a+rX out && ls -l out/estados
# La carpeta lleva el hash de su contenido: durante un despliegue, una réplica vieja responde
# 404 en vez de entregar su máquina con la URL de la nueva (y que la caché la guarde).
RUN cat out/fs.json out/estados/* | sha256sum | cut -c1-12 > id && mkdir publico && mv out "publico/$(cat id)"

# Etapa 4 (solo CI): cada caso debe empezar roto y quedar arreglado con su solución.
FROM casos AS prueba
COPY tests tests
RUN ls cases | xargs -P 4 -I{} node tests/cases.mjs "publico/$(cat id)" {}

# Etapa 5: la página, con la versión del commit en las URLs de CSS y JS.
FROM --platform=$BUILDPLATFORM node:24.22.1-alpine AS page
ARG VCS_REF=dev
WORKDIR /build
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts --no-audit --no-fund
COPY scripts scripts
COPY cases cases
COPY site site
COPY --from=casos /build/id ./
RUN node scripts/vendor.mjs && node scripts/casos.mjs \
    && sed -i "s#machine/dev#machine/$(cat id)#g" site/maquina.js && grep -q "machine/$(cat id)" site/maquina.js \
    && v=$(printf '%s' "$VCS_REF" | cut -c1-12) \
    && sed -i "s/?v=dev/?v=$v/g" site/*.html site/*.js \
    && ! grep -q "?v=dev" site/*.html site/*.js

FROM nginxinc/nginx-unprivileged:1.31.7-alpine
ARG VCS_REF=dev
COPY docker/nginx-site.conf /etc/nginx/conf.d/default.conf
COPY --from=casos /build/publico /usr/share/nginx/html/machine
COPY --from=page /build/site /usr/share/nginx/html
LABEL org.opencontainers.image.source=https://github.com/RenzoAL7/incident-lab \
      org.opencontainers.image.revision=$VCS_REF
