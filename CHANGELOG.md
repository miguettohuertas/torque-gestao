# Changelog

## v1.0.0 — 30/11/2026 (versão final do PAC VI)

Versão final, prevista para 29/11 e entregue em 30/11. Registro da entrega em
[`docs/entregas/versao-final-29-11.md`](docs/entregas/versao-final-29-11.md).

### Funcionalidades

- **RF06 (ago/2026):** login com JWT e Bcrypt e permissões por perfil: Admin, Mecânico e Cliente.
- **RF01 a RF05 (31/08):** clientes (CPF/CNPJ validados, busca), veículos (placa Mercosul
  e antiga), catálogo de serviços e peças, e ordens de serviço com orçamento calculado
  pelo catálogo, mão de obra e peças separadas, fluxo de status e histórico.
- **Integração (21/09, PR #1):** front-end e portal do cliente ligados à API real.
- **RF07 (05/10, PRs #2, #3 e #9):** avisos de status da OS pelo Telegram, com vínculo
  opt-in do cliente.

### Operação e segurança

- Produção em servidor próprio com Docker, nginx, HTTPS e DuckDNS (PR #5).
- Deploy contínuo: merge na `main` com CI verde vai sozinho para a produção,
  com backup antes e volta automática se o smoke test falhar (PRs #8, #10).
- Backup diário com teste de restauração e monitoramento de hora em hora (PR #8).
- Limite de tentativas de login e documentação da API fechada em produção (PR #8).

### Qualidade

- 410 testes cobrindo 11 tipos de teste, com cobertura de 100% no back-end, exigida
  pelo CI em SQLite e PostgreSQL (PRs #6, #7).
- Correções encontradas pelos testes: erro 500 no preço do catálogo, texto com
  caractere nulo, consultas N+1 na listagem de OS e problemas de acessibilidade (PR #7).
