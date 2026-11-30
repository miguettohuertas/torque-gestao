# Versão final — prevista para 29/11/2026, entregue em 30/11/2026

Versão **v1.0.0**, publicada em [torquegestao.duckdns.org](https://torquegestao.duckdns.org).
Mudanças em [`CHANGELOG.md`](../../CHANGELOG.md).

## Atraso reconhecido

A agenda previa a versão final em 29/11, já com o retorno do cliente parceiro
incorporado. Ela foi fechada em 30/11, no mesmo dia em que as melhorias da N2 foram
entregues e publicadas (ver [`n2-05-11.md`](n2-05-11.md)).

A implantação no cliente, prevista para 16/11, também não aconteceu: o retorno abaixo
veio de uma demonstração, não do uso da oficina.

## Retorno do cliente parceiro

- **Avaliadora:** Patrícia Honorato dos Santos, gerente e analista financeira da
  oficina parceira. É mãe do integrante Lucas Honorato dos Santos.
- **Como avaliou:** de 23 a 29/11/2026, acompanhou o Lucas usando o sistema no
  computador dele, com o sistema rodando localmente (Docker), e não em produção.
- **Implantação na oficina:** não realizada. A oficina ainda não usa o sistema em
  produção; os acessos ao servidor nesse período não mostram uso pela oficina.

Retorno, na íntegra:

> O Torque Gestão atendeu muito bem às necessidades reais da nossa operação. Em uma
> oficina com mais de 40 anos de atuação, sair de um sistema antigo e defasado para uma
> ferramenta moderna e intuitiva faz muita diferença logo nos primeiros minutos de uso.
> A interface facilita a organização do dia a dia, torna o fluxo de trabalho mais ágil
> para a equipe e traz um nível de transparência que passa muito mais confiança para o
> cliente. É uma solução prática, bem pensada e com aplicação direta na rotina da empresa.

O retorno não pediu ajustes. Por isso a versão final não traz mudanças de
funcionalidade em relação ao que já estava em produção. Os ajustes desta versão são de
correção de informação:

- tela "Sobre" do sistema: versão `1.0.0-beta` passou a `1.0.0`, e a hospedagem
  ("Render + Vercel", que nunca foi usada) passou a mostrar o servidor próprio;
- README do front-end: removida a referência ao deploy em Render/Vercel.

## Validação

- CI verde no PR da versão: lint, 391 testes da API em SQLite e PostgreSQL com
  cobertura de 100%, fluxo E2E e acessibilidade no navegador, e teste de carga.
- Publicada pelo deploy contínuo: backup antes, containers recriados e smoke test
  da produção aprovado.

## Pendente

- Implantar o sistema em produção na oficina e cadastrar os dados reais. As contas,
  o backup diário e o deploy contínuo já estão prontos para isso.
