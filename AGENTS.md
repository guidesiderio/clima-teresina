# Clima de Teresina

Painel e análise que respondem se Teresina está mais quente, com dados do INMET, ERA5 e OpenWeatherMap, mais um agente local texto → SQL. O projeto está concluído: só entra manutenção. O escopo está em `docs/PLANO.md`.

## Comandos

```bash
uv sync
uv run pytest
uv run pytest tests/test_parser.py::test_converter_numero   # um teste só
uv run ruff check . && uv run ruff format --check .

cd painel
npm ci
npm test
npm test -- src/lib/dados.test.ts                           # um arquivo só
npm run lint && npm run build
```

## O que o push na `main` dispara

- O CI (lint e testes) e, em paralelo, a publicação do painel em produção na Vercel. Nada no repositório faz a publicação esperar o CI: rode os testes antes.
- `atualizar-historico.yml` faz commit direto na `main` no dia 10 de cada mês, se os dados mudaram. Atualize a branch antes de enviar.

## Armadilhas

- `docs/qualidade.md` e os JSONs de `painel/public/dados/` são gerados e versionados. Não edite à mão: `tudo`, `qualidade`, `metricas` e `reanalise` os regravam, inclusive quando rodados só para testar.
- `convencional.json` só é refeito localmente, a partir de `data/raw/bdmep/teresina_82578.csv`. Não apague esse CSV: ele fica fora do git e só volta com um pedido por e-mail ao INMET.
- O registro horário do INMET marca o fim do intervalo. Diários e mensais usam a hora em que ele começa (uma hora antes), senão chuva e extremos caem no dia errado.
- No Neon, escreva só no schema `clima_teresina`. `public.clima_atual` é legado de outro projeto e é só leitura.
- `coletar` e `exportar-neon` gravam no banco de produção, porque o `.env` local aponta para ele.
- Com `DATABASE_URL` exportada no ambiente, o pytest também roda os testes `neon` contra o banco real (só leitura).
- `perguntar`, `avaliar` e a interface Streamlit gastam créditos da OpenAI. Mantenha os tetos de gasto e não publique a interface, porque ela usa a chave do dono.
- SQL de referência em `avaliacao/perguntas.yaml` roda no DuckDB e no Postgres. Use `NULLS LAST` em `ORDER BY ... DESC`, porque os dois ordenam nulos de forma diferente.
- Não troque o agendamento da coleta para corrigir buracos: o cron do GitHub é de melhor esforço e a limitação foi aceita (`docs/DECISOES.md`).

## Convenções

- Documentação, commits e interface em português do Brasil; datas em AAAA-MM-DD.
- Decisão técnica nova vai para `docs/DECISOES.md` com o motivo; mudança concluída, para o topo de `docs/PROGRESSO.md`.
- O repositório é público. Não imprima nem versione valores do `.env`.
