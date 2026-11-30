# Configuração comum dos scripts de deploy (carregado com `source`).
RAIZ=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$RAIZ"
COMPOSE=(docker compose -f docker-compose.prod.yml --env-file deploy/.env.prod)
BACKUP_DIR="$RAIZ/backups"
