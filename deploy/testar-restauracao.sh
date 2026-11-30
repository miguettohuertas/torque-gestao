#!/bin/bash
# Teste de restauração: restaura um backup num PostgreSQL TEMPORÁRIO e confere
# que os dados voltam. Não toca no banco de produção.
#
#   bash deploy/testar-restauracao.sh                       # usa o backup mais recente
#   bash deploy/testar-restauracao.sh backups/torque-....dump
#
# Backup que nunca foi restaurado não é backup: rode depois de mudar o banco
# e, pelo menos, uma vez por mês.
set -euo pipefail

source "$(dirname "$0")/comum.sh"
ARQUIVO=${1:-$(ls -t "$BACKUP_DIR"/torque-*.dump 2>/dev/null | head -1)}
[ -f "$ARQUIVO" ] || { echo "Nenhum backup encontrado (rode deploy/backup.sh)." >&2; exit 1; }

NOME="torque-teste-restauracao-$$"
trap 'docker rm -f "$NOME" >/dev/null 2>&1 || true' EXIT

echo "Restaurando $ARQUIVO num banco temporário..."
docker run -d --name "$NOME" -e POSTGRES_PASSWORD=teste -e POSTGRES_USER=torque \
    -e POSTGRES_DB=torque_gestao postgres:16-alpine >/dev/null
for _ in $(seq 1 30); do
    docker exec "$NOME" pg_isready -U torque -d torque_gestao >/dev/null 2>&1 && break
    sleep 1
done

docker exec -i "$NOME" pg_restore -U torque -d torque_gestao --no-owner --exit-on-error < "$ARQUIVO"

echo "Registros restaurados:"
docker exec "$NOME" psql -U torque -d torque_gestao -At -F ' ' -c "
    SELECT 'usuarios', count(*) FROM usuarios UNION ALL
    SELECT 'clientes', count(*) FROM clientes UNION ALL
    SELECT 'veiculos', count(*) FROM veiculos UNION ALL
    SELECT 'ordens_servico', count(*) FROM ordens_servico UNION ALL
    SELECT 'catalogo_servicos', count(*) FROM catalogo_servicos" | sed 's/^/  /'

ADMINS=$(docker exec "$NOME" psql -U torque -d torque_gestao -At -c "SELECT count(*) FROM usuarios WHERE role = 'admin'")
[ "$ADMINS" -ge 1 ] || { echo "FALHOU: backup restaurado sem nenhum admin." >&2; exit 1; }
echo "RESTAURAÇÃO OK"
