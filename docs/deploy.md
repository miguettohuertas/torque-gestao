# Deploy em produção

Publicado em **https://torquegestao.duckdns.org** (workstation própria, Docker + nginx + DuckDNS).

## Arquitetura

```
Internet → nginx do host (80/443, Let's Encrypt)
             ├─ /      → 127.0.0.1:3210  (web: nginx servindo apps/prototype)
             ├─ /api/  → 127.0.0.1:8210  (api: FastAPI, prefixo /api removido)
             └─ /config.js → define TORQUE_API_URL='/api' (mesma origem, sem CORS)
Rede Docker interna: api → db (PostgreSQL 16, sem porta publicada)
```

Tudo é publicado só em `127.0.0.1`; a única entrada pública é o nginx.

## Subir

```sh
cp deploy/.env.prod.example deploy/.env.prod && chmod 600 deploy/.env.prod
# preencha DB_PASSWORD e JWT_SECRET_KEY (openssl rand -hex 32)
docker compose -f docker-compose.prod.yml --env-file deploy/.env.prod up -d --build --force-recreate
docker compose -f docker-compose.prod.yml --env-file deploy/.env.prod exec api python -m app.seed
```

As migrations rodam sozinhas na subida da API. O `seed` cria o admin com a senha
`torque123`: **troque-a imediatamente**. O `seed_demo` se recusa a rodar em produção.

## DNS, certificado e nginx (exige root)

Crie o subdomínio em duckdns.org e execute `sudo bash deploy/instalar.sh`: adiciona o
domínio ao updater do DuckDNS, emite o certificado (renovação automática pelo certbot) e
ativa `deploy/nginx-torquegestao.conf`.

## Telegram (RF07)

1. Preencha `TELEGRAM_BOT_TOKEN` e `TELEGRAM_BOT_USERNAME` (sem `@`) em `deploy/.env.prod`.
2. Com o token preenchido, os scripts de `deploy/` ativam sozinhos o perfil `telegram`
   (`deploy/comum.sh`), e o deploy contínuo reconstrói o poller junto com a API. À mão:
   `docker compose -f docker-compose.prod.yml --env-file deploy/.env.prod --profile telegram up -d`.
3. Um token só pode ter um poller ativo; pare o bot local antes (senão: erro 409).

## Atualizar (deploy contínuo)

O servidor se atualiza sozinho. O timer `torque-deploy` roda `deploy/atualizar.sh`
a cada 5 minutos:

1. busca `origin/main`; se não mudou, termina;
2. só segue se o CI do commit passou no GitHub Actions (falhou: não publica;
   rodando: tenta no próximo ciclo);
3. faz backup do banco;
4. atualiza o código e reconstrói os containers (as migrations rodam na subida da API);
5. espera o `/health` e roda o smoke test em modo produção;
6. se o smoke falhar, volta ao commit anterior e reconstrói.

Ou seja: **merge na `main` com CI verde = em produção em até ~10 minutos**, sem
ninguém entrar no servidor. O modelo é "pull" (o servidor consulta o GitHub), então
não é preciso abrir porta nem guardar chave SSH no GitHub.

```sh
journalctl -u torque-deploy -n 50 --no-pager   # o que o último deploy fez
bash deploy/atualizar.sh                        # rodar na hora
FORCAR=1 bash deploy/atualizar.sh               # ignora o status do CI (emergência)
```

## Backup e restauração

O timer `torque-backup` roda `deploy/backup.sh` todo dia às 03:00, e o deploy faz um
backup antes de cada atualização. O dump (`pg_dump` em formato custom) vai para
`backups/` (fora do git, permissão 600), é conferido com `pg_restore --list` assim que
é gerado e os arquivos com mais de 14 dias são apagados.

```sh
bash deploy/backup.sh                  # backup na hora
bash deploy/testar-restauracao.sh      # restaura o último backup num Postgres temporário e confere os dados
```

O teste de restauração não toca na produção. Rode-o pelo menos uma vez por mês.
Restaurar de verdade (apaga o banco atual):

```sh
docker compose -f docker-compose.prod.yml --env-file deploy/.env.prod exec -T db \
  pg_restore -U torque -d torque_gestao --clean --if-exists < backups/torque-AAAA-MM-DD_HHMMSS.dump
```

Os backups ficam no mesmo disco do servidor. Para sobreviver a uma pane do disco,
copie `backups/` para outro lugar (HD externo ou nuvem): ver pendências.

## Verificar e monitorar

```sh
curl -s https://torquegestao.duckdns.org/api/health   # {"status":"ok","database":"connected"}
python3 apps/api/tests/smoke.py https://torquegestao.duckdns.org/api \
  --front https://torquegestao.duckdns.org --producao
systemctl list-timers 'torque-*'
```

O workflow `Smoke test da produção` roda o mesmo smoke test **de hora em hora**; se a
produção cair, o GitHub avisa por e-mail.

## Segurança

- Segredos só em `deploy/.env.prod` (fora do git). Sem credenciais no repositório.
- CORS restrito ao próprio domínio (`CORS_ORIGINS`); HSTS e demais cabeçalhos no nginx.
- `/docs`, `/redoc` e `/openapi.json` respondem 404 em produção (`ENVIRONMENT=production`).
- Força bruta no login barrada em duas camadas: a API bloqueia por 15 minutos depois de
  5 senhas erradas para a mesma conta (ou 30 de um mesmo IP), com 429 e `Retry-After`
  (`app/core/limite_login.py`); o nginx limita `/api/auth/login` a 10 requisições por
  minuto por IP.

## Aplicar esta versão num servidor que já estava no ar

```sh
git pull
sudo bash deploy/instalar.sh     # nginx com limite de login + timers de backup e deploy
docker compose -f docker-compose.prod.yml --env-file deploy/.env.prod up -d --build --force-recreate
bash deploy/backup.sh && bash deploy/testar-restauracao.sh
```

O usuário dono do repositório precisa estar no grupo `docker` (os timers rodam como ele).

## Testar localmente antes de publicar

Num Mac sem Docker Desktop, o [Colima](https://github.com/abiosoft/colima) basta:

```sh
brew install colima docker docker-compose docker-buildx
mkdir -p ~/.docker/cli-plugins
ln -sfn "$(brew --prefix)/opt/docker-compose/bin/docker-compose" ~/.docker/cli-plugins/docker-compose
ln -sfn "$(brew --prefix)/opt/docker-buildx/bin/docker-buildx" ~/.docker/cli-plugins/docker-buildx
colima start --cpu 4 --memory 6
```

Depois, a mesma stack de produção sobe local (só em `127.0.0.1`):

```sh
cp deploy/.env.prod.example deploy/.env.prod   # preencha com openssl rand -hex 32
docker compose -f docker-compose.prod.yml --env-file deploy/.env.prod up -d --build --force-recreate
docker compose -f docker-compose.prod.yml --env-file deploy/.env.prod exec api python -m app.seed
python3 apps/api/tests/smoke.py http://127.0.0.1:8210 --front http://127.0.0.1:3210 --producao
bash deploy/backup.sh && bash deploy/testar-restauracao.sh
```

## Pendências

- Cópia dos backups para fora do servidor (HD externo ou nuvem).
- Telegram (RF07): trocar o polling por webhook.
- Limite de login em memória vale para um processo só; com vários workers, mover para o Redis.
