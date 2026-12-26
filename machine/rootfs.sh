#!/bin/sh
# Configura el Linux de la máquina. Corre dentro de Alpine i386 al construir la imagen.
set -eu

apk add --no-cache \
  alpine-base openrc agetty linux-virt linux-firmware-none mkinitfs \
  bash bash-completion coreutils grep less procps-ng iproute2-ss jq curl openssl git vim nano \
  python3 py3-psycopg2 postgresql17 postgresql17-openrc nginx

# Consola en el puerto serie, con la sesión ya iniciada.
sed -i '/^tty[0-9]/d' /etc/inittab
echo 'ttyS0::respawn:/sbin/agetty --autologin root --noclear -s ttyS0 115200 xterm-256color' >> /etc/inittab
sed -i 's#^root:.*#root::0:0:root:/root:/bin/bash#' /etc/passwd

for s in devfs dmesg mdev; do rc-update add "$s" sysinit; done
for s in sysctl hostname bootmisc syslog; do rc-update add "$s" boot; done
printf 'auto lo\niface lo inet loopback\n' > /etc/network/interfaces

# Postgres chico y sin fsync: el disco vive en la memoria del navegador.
install -d -o postgres -g postgres /run/postgresql /var/lib/postgresql/17/data
su postgres -c "initdb -D /var/lib/postgresql/17/data -A trust --no-sync" > /dev/null
cat >> /var/lib/postgresql/17/data/postgresql.conf <<'CONF'
shared_buffers = 16MB
max_connections = 15
fsync = off
autovacuum = off
jit = off
max_parallel_workers = 0
CONF
rm -f /etc/nginx/http.d/default.conf

cat > /root/.bash_profile <<'CONF'
export PS1='\[\e[1;32m\]\u@\h\[\e[0m\]:\[\e[1;34m\]\w\[\e[0m\]# ' EDITOR=vim PAGER=less LANG=C.UTF-8 PGUSER=postgres
export HISTFILE=/dev/null
alias ll='ls -la --color=auto' ls='ls --color=auto' grep='grep --color=auto'
. /usr/share/bash-completion/bash_completion 2>/dev/null
cd /root
CONF
: > /etc/motd

mkinitfs -F "base virtio 9p" "$(cat /usr/share/kernel/virt/kernel.release)"
cd / && tar -cf /tmp/rootfs.tar --exclude='proc/*' --exclude='sys/*' --exclude='dev/*' --exclude='tmp/*' \
  $(ls -A | grep -vxE '\.dockerenv')
