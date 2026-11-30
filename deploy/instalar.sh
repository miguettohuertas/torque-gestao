#!/bin/bash
# Executar como: sudo bash deploy/instalar.sh   (passos que exigem root)
# Idempotente: pode rodar de novo para aplicar mudanças no nginx e nos timers.
set -euo pipefail
D=torquegestao
HERE=$(cd "$(dirname "$0")" && pwd)

# 1. DuckDNS: acrescenta o subdomínio à lista do updater
grep -q "$D" /etc/duckdns.env || sed -i -E "s/^(DUCKDNS_DOMAINS=)(.*)$/\1\2,$D/" /etc/duckdns.env
systemctl start duckdns-update.service

# 2. Certificado (HTTP-01 pela porta 80)
certbot certonly --nginx -d $D.duckdns.org --non-interactive --agree-tos -m migueldufloth@gmail.com

# 3. Site nginx
install -m 644 "$HERE/nginx-torquegestao.conf" /etc/nginx/sites-available/$D
ln -sf /etc/nginx/sites-available/$D /etc/nginx/sites-enabled/$D
nginx -t && systemctl reload nginx

# 4. Timers do systemd: backup diário e deploy contínuo (CD).
#    Rodam como o dono do repositório (precisa estar no grupo docker).
DONO=${SUDO_USER:-$(stat -c %U "$HERE/..")}
RAIZ=$(cd "$HERE/.." && pwd)

cat > /etc/systemd/system/torque-backup.service <<UNIT
[Unit]
Description=Torque Gestão: backup do PostgreSQL
[Service]
Type=oneshot
User=$DONO
WorkingDirectory=$RAIZ
ExecStart=/bin/bash $RAIZ/deploy/backup.sh
UNIT

cat > /etc/systemd/system/torque-backup.timer <<UNIT
[Unit]
Description=Torque Gestão: backup diário às 03:00
[Timer]
OnCalendar=*-*-* 03:00:00
Persistent=true
[Install]
WantedBy=timers.target
UNIT

cat > /etc/systemd/system/torque-deploy.service <<UNIT
[Unit]
Description=Torque Gestão: deploy contínuo a partir do GitHub
After=docker.service network-online.target
[Service]
Type=oneshot
User=$DONO
WorkingDirectory=$RAIZ
ExecStart=/bin/bash $RAIZ/deploy/atualizar.sh
TimeoutStartSec=20min
UNIT

cat > /etc/systemd/system/torque-deploy.timer <<UNIT
[Unit]
Description=Torque Gestão: confere o GitHub a cada 5 minutos
[Timer]
OnBootSec=2min
OnUnitActiveSec=5min
[Install]
WantedBy=timers.target
UNIT

systemctl daemon-reload
systemctl enable --now torque-backup.timer torque-deploy.timer
systemctl list-timers 'torque-*' --no-pager
