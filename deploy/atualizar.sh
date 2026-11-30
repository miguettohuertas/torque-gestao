#!/bin/bash
# Deploy contínuo (CD) da produção, no modelo "pull": o próprio servidor
# confere o GitHub e se atualiza. Não exige abrir porta nem guardar chave SSH
# no GitHub, o que combina com a hospedagem em workstation própria.
#
# Roda a cada 5 minutos pelo timer torque-deploy (deploy/instalar.sh):
#
#   1. busca origin/main; se não mudou, termina;
#   2. só segue se o CI do commit novo passou no GitHub Actions
#      (falhou: não publica; ainda rodando: tenta na próxima vez);
#   3. faz backup do banco (deploy/backup.sh);
#   4. atualiza o código, reconstrói e sobe os containers (as migrations
#      rodam na subida da API);
#   5. espera o /health e roda o smoke test em modo produção;
#   6. se o smoke falhar, volta para o commit anterior e reconstrói.
#
# Para rodar à mão: bash deploy/atualizar.sh   (FORCAR=1 ignora o status do CI)
set -euo pipefail

source "$(dirname "$0")/comum.sh"
API_LOCAL=http://127.0.0.1:8210

log() { echo "[$(date '+%F %T')] $*"; }

# Uma execução por vez (o timer pode disparar durante um build demorado).
if command -v flock >/dev/null; then  # Linux; no macOS (teste local) não existe
    exec 9>"${TMPDIR:-/tmp}/torque-deploy.lock"
    flock -n 9 || { log "Outro deploy em andamento; saindo."; exit 0; }
fi

git fetch --quiet origin main
ATUAL=$(git rev-parse HEAD)
NOVO=$(git rev-parse origin/main)
[ "$ATUAL" = "$NOVO" ] && exit 0

log "Novo commit em main: ${NOVO:0:7} (em produção: ${ATUAL:0:7})"

if [ "${FORCAR:-0}" != 1 ]; then
    # Mudança em código dispara o CI (ver os "paths" em ci.yml): aí os jobs têm
    # de aparecer e passar. Lista vazia = o GitHub ainda não registrou o CI.
    EXIGE_CI=0
    git diff --quiet "$ATUAL" "$NOVO" -- apps .github/workflows/ci.yml || EXIGE_CI=1
    # Check runs do commit (repositório público: a API do GitHub dispensa token).
    SITUACAO=$(curl -fsS -m 20 -H "Accept: application/vnd.github+json" \
        "https://api.github.com/repos/miguettohuertas/torque-gestao/commits/$NOVO/check-runs?per_page=100" |
        EXIGE_CI=$EXIGE_CI python3 -c '
import json, os, sys
# O smoke agendado da produção também aparece como check no commit de main:
# ele mede o servidor, não o código, e não pode travar o deploy que o conserta.
runs = [r for r in json.load(sys.stdin)["check_runs"]
        if not r["name"].startswith("Smoke test (produ")]
if not runs and os.environ["EXIGE_CI"] == "1":
    print("rodando")
elif any(r["status"] != "completed" for r in runs):
    print("rodando")
elif any(r["conclusion"] not in ("success", "skipped", "neutral") for r in runs):
    print("falhou")
else:
    print("ok")  # inclui commits só de documentação, que não disparam o CI
')
    case "$SITUACAO" in
        rodando) log "CI ainda rodando; tento de novo no próximo ciclo."; exit 0 ;;
        falhou)  log "CI FALHOU para ${NOVO:0:7}; deploy cancelado."; exit 1 ;;
    esac
    log "CI verde."
fi

# --force-recreate: no Compose 2.37 do servidor, `up --build` gerava a imagem nova
# mas mantinha os containers antigos rodando. Recria tudo (o banco reinicia em
# segundos; os dados ficam no volume).
subir() { "${COMPOSE[@]}" up -d --build --force-recreate --remove-orphans; }

saudavel() {
    for _ in $(seq 1 40); do
        curl -fsS -m 5 "$API_LOCAL/health" >/dev/null 2>&1 && return 0
        sleep 3
    done
    return 1
}

verificar() {
    saudavel && python3 apps/api/tests/smoke.py "$API_LOCAL" --front http://127.0.0.1:3210 --producao
}

log "Backup antes do deploy..."
bash deploy/backup.sh

git merge --ff-only --quiet "$NOVO"
log "Construindo e subindo ${NOVO:0:7}..."
subir

if verificar; then
    log "Deploy de ${NOVO:0:7} concluído."
    exit 0
fi

log "Smoke test FALHOU; voltando para ${ATUAL:0:7}."
git reset --hard --quiet "$ATUAL"
subir
if verificar; then
    log "Versão anterior restabelecida. Se a nova versão tinha migration, confira o banco (backup em backups/)."
else
    log "ATENÇÃO: a versão anterior também não respondeu. Intervenção manual necessária."
fi
exit 1
