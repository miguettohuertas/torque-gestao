#!/bin/bash
# Backup do PostgreSQL de produção (pg_dump em formato custom, comprimido).
#
#   bash deploy/backup.sh      # gera backups/torque-AAAA-MM-DD_HHMMSS.dump
#
# Roda todo dia pelo timer torque-backup (instalado por deploy/instalar.sh) e
# também antes de cada deploy automático (deploy/atualizar.sh). Mantém os
# últimos 14 dias. O arquivo é conferido com pg_restore
# --list logo depois de gerado: um dump corrompido falha aqui, não no dia
# em que for preciso restaurar. Teste de restauração completo:
# deploy/testar-restauracao.sh.
set -euo pipefail

source "$(dirname "$0")/comum.sh"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
ARQUIVO="$BACKUP_DIR/torque-$(date +%F_%H%M%S).dump"
TEMP="$ARQUIVO.parcial"
trap 'rm -f "$TEMP"' EXIT

"${COMPOSE[@]}" exec -T db pg_dump -U torque -d torque_gestao --format=custom --compress=9 > "$TEMP"

# Confere que o dump é legível e tem as tabelas principais antes de aceitá-lo.
INDICE=$("${COMPOSE[@]}" exec -T db pg_restore --list < "$TEMP")
for tabela in usuarios clientes veiculos ordens_servico; do
    grep -q "TABLE DATA public $tabela " <<< "$INDICE" || { echo "ERRO: backup sem a tabela $tabela" >&2; exit 1; }
done

mv "$TEMP" "$ARQUIVO"
chmod 600 "$ARQUIVO"
echo "Backup ok: $ARQUIVO ($(du -h "$ARQUIVO" | cut -f1))"

# Rotação: apaga backups com mais de 14 dias.
find "$BACKUP_DIR" -name 'torque-*.dump' -mtime +14 -print -delete | sed 's/^/Removido: /'
