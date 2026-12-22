# Progresso

Entradas mais recentes no topo.

## 2026-12-22: documentação enxuta

- README e `AGENTS.md` reescritos. O detalhe que estava no README foi para `docs/arquitetura.md`, `docs/agente.md` e `docs/dados.md`.
- `STATUS` e `PENDENCIAS-PARA-VOCE.md` apagados: o projeto está concluído, sem pendências, e nada no código os lia.
- Licença MIT em `LICENSE`; e-mail pessoal fora do `pyproject.toml`; bloqueios de leitura do `.env` e de comandos git destrutivos em `.claude/settings.json`.

## 2026-12-12 — Projeto concluído

Com o ok do Guilherme, o projeto `clima-teresina` foi marcado como `Completed` no Linear e o `STATUS` passou a `CONCLUIDO`. Daqui em diante só entra manutenção (algo que quebrou), não melhorias novas.

## 2026-12-12 — PRO-10: revisão de segredos e repositório público

Feito pelo Claude direto (era tarefa do Guilherme, pedida ao agente).

- Revisão: os valores de `DATABASE_URL`, `DATABASE_URL_UNPOOLED` (inclusive senha e host separados), `OPENWEATHER_API_KEY` e `OPENAI_API_KEY` do `.env` foram procurados em todo o conteúdo e em todas as mensagens dos 46 commits: nenhum achado. Busca por padrões de chave (`sk-`, `npg_`, `ghp_`, `AKIA`, chave privada, URL de Postgres com senha) só achou as URLs falsas dos testes. `.env`, `data/` e `.vercel/` estão no `.gitignore` e nunca foram versionados.
- Workflows: o CI de pull request não usa segredos; `DATABASE_URL` e `OPENWEATHER_API_KEY` só entram nos workflows agendados ou manuais, e os logs recentes não mostram a URL do banco.
- O e-mail do Guilherme aparece como autor dos commits e no `pyproject.toml`; já é público nos commits dos outros repositórios dele, então ficou como está.
- `gh repo edit --visibility public`: repositório aberto em https://github.com/guidesiderio/clima-teresina. Com isso os minutos do Actions deixam de contar na cota (ver a decisão de 2026-12-11 sobre a coleta).
- Com isso todos os itens da definição de pronto estão marcados; falta o "ok" do Guilherme para dar o projeto como concluído.

## 2026-12-12 — PRO-8 e PRO-9: estação convencional 82578 pedida e integrada

Implementado com o Antigravity (`gemini-4-neon-high`), 0 rodada(s) de correção. O Claude fez o pedido ao BDMEP, escreveu a especificação, revisou (um texto fixo do painel virou condicional), conferiu os números por fora, olhou o painel no navegador e cuidou dos docs.

- PRO-8 (era tarefa do Guilherme, feita pelo agente a pedido dele): o BDMEP não pede cadastro, só um e-mail para confirmação e entrega. Pedido de dados diários da 82578 de 1961-01-01 a 2026-12-11 (precipitação, máxima, média compensada, mínima, umidade média e mínima), confirmado pelo Gmail; o zip chegou em 1 minuto. CSV em `data/raw/bdmep/teresina_82578.csv` (fora do git). A estação consta como fechada; último dia no arquivo 2025-04-24, último com dado 2024-12-07.
- PRO-9: `convencional.py` (parser por nome de coluna, faixas físicas, cobertura por variável, médias anuais por climatologia + anomalia, dias de 40 °C e noites de 25 °C escalados, comparação com a A312 e com o ERA5 por década, tendências), comando `clima-teresina convencional`, `painel/public/dados/convencional.json` e capítulo "Desde 1961: a estação convencional" no painel.
- Resultado: máximas da convencional +0,16 °C/década (IC +0,03 a +0,28, 46 anos), dias ≥ 40 °C +0,4/década; mínimas sem tendência clara e com viés contra o ERA5 variando 1,3 °C entre décadas. A comparação com a A312 confirma o problema de sensor de 2008 e 2018 e o degrau de 2020.
- 416 testes Python passando (4 pulados; 15 novos), 34 do painel (Vitest).

## 2026-12-12 — PRO-24: buracos da coleta aceitos e documentados

- Medição: nenhuma das ~21 execuções agendadas rodou nas ~10,5 h depois da mudança para os minutos 17 e 47; desde 2026-12-10, 1 de ~56. `leituras` tem 2 leituras em 2026-12-10 e 2 em 2026-12-11.
- Decisão do Guilherme: aceitar os buracos (segundo ramo do critério de aceite), sem agendador externo. Registrada em `docs/DECISOES.md`.
- Limitação reescrita no README com os números; diagrama e rodapé do painel ("agendada de hora em hora no GitHub Actions, que pula boa parte das execuções") não prometem mais leitura horária.

## 2026-12-12 — PRO-27: agente com os modelos que substituem o gpt-5-mini e o gpt-5-nano

Implementado com o Antigravity (`gemini-4-neon-high`), 0 rodada(s) de correção. O Claude conferiu os modelos e preços, escreveu a especificação, revisou, testou de verdade e cuidou dos docs.

- Modelos: `gpt-6.1-terra` (padrão) e `gpt-6-luna`, os substitutos indicados pela OpenAI. Não aparecem em `GET /v1/models` desta chave, mas respondem pela Responses API com function calling. A sugestão da tarefa (`gpt-5.4-mini`/`gpt-5.4-nano`) ficou de fora: o nano já tem desligamento marcado para 2027-04-01 (ver `docs/DECISOES.md`).
- O custo passa a contar a escrita em cache (`cache_write_tokens`), cobrada a partir do GPT-5.6. A reserva por pergunta da interface sai da tabela de preços (US$ 0,25 no pior caso do terra).
- CLI usa `MODELO_PADRAO`/`MODELOS_PERMITIDOS` do `llm.py`; `agente/__init__.py` passou a importar sob demanda para a CLI não carregar DuckDB e PyArrow à toa.
- 401 testes passando, 4 pulados. Conferido de verdade: "Qual foi o mês mais quente de 2019?" → novembro, 30,0 °C (CLI, terra, US$ 0,0049); última leitura do Neon pela CLI com o luna (US$ 0,0006); interface respondendo a uma sugestão nas fontes `local` e `neon`.
- A avaliação não foi refeita (fora da tarefa); os números do README são dos modelos antigos.

## 2026-12-11 — PRO-26: pergunte-aos-dados apagado

Pedida "com o Antigravity"; como a parte de código era só texto e o resto eram exclusões que o Antigravity não pode fazer, o Guilherme preferiu que o Claude fizesse direto.

- Antes de apagar: as decisões técnicas do agente que continuam valendo foram trazidas para `docs/DECISOES.md` (seção "herdadas do antigo `pergunte-aos-dados`"); a avaliação e a análise de erros já estavam aqui desde a PRO-23. Nenhuma URL do projeto antigo neste repositório; as menções em tempo presente (README, `exportar_neon.py`, `docs/`) passaram a apontar para a fonte `neon` do agente.
- Apagados: o repositório `guidesiderio/pergunte-aos-dados` no GitHub, a pasta local e, no Linear, o projeto e as tarefas PRO-11, PRO-12, PRO-13 e PRO-20.
- Fora deste repositório, sem edição: o item do `panorama-justica-pi/docs/PLANO.md` que exportava a camada gold "para o pergunte-aos-dados" ficou para o Guilherme decidir. O README do perfil (`guidesiderio/guidesiderio`) lista o repositório, mas é regerado todo dia pela API do GitHub e o card some sozinho.

## 2026-12-11 — PRO-24: coleta com duas tentativas por hora

Pedida "com o Antigravity"; como a mudança era pequena, o Guilherme preferiu que o Claude fizesse direto.

- Medição: desde a entrada do workflow (2026-12-10 05h UTC) até 2026-12-11 17h UTC, só 1 de ~35 execuções agendadas rodou (2026-12-11 04:27 UTC); `clima_teresina.leituras` tinha 3 leituras nesses dois dias (uma manual). O `atualizar-historico.yml` do dia 10 rodou com 17 h de atraso.
- `coleta.yml` agora roda nos minutos 17 e 47; `coletar` sai sem chamar a API se a hora corrente já tem leitura (`--forcar` ignora). Testes da guarda e da CLI.
- Decisão e custo em minutos de Actions em `docs/DECISOES.md`; limitação nova no README.
- Falta conferir o critério de aceite (≥ 20 leituras por dia em 3 dias seguidos) a partir de 2026-12-14.

## 2026-12-11 — PRO-23: avaliação do agente na base unificada

Implementado com o Antigravity (`gemini-4-neon-high`), 0 rodada(s) de correção pelo Antigravity. O Claude revisou e corrigiu o `NULLS LAST` dos SQLs de referência e o `--help` no Windows, rodou as avaliações e escreveu os resultados.

- `src/clima_teresina/agente/avaliacao/` (perguntas, referências, rodada com teto, resumo) e os subcomandos `avaliar`, `referencias`, `resumo` e `recorrigir`.
- `avaliacao/perguntas.yaml`: 53 perguntas (42 do clima + 12 do Neon, sem justiça e sem duplicatas), adaptadas a `diario`/`mensal`/`anual`/`leituras` e à série 2004–2026. As 4 perguntas por hora foram trocadas ou viraram `sem_resposta`; 3 dependem de `leituras` (`fonte: neon`).
- Rodadas reais na fonte `neon`, prompt v2: `gpt-5-mini` 99% (2 rodadas), `gpt-5-nano` 92% (3 rodadas). Gasto de US$ 0,2855 do teto de US$ 0,30.
- **A OpenAI aposentou o `gpt-5-mini` e o `gpt-5-nano` durante a 3ª rodada do mini** (404 "deprecated"). A rodada foi para `avaliacao/resultados/invalidas/`. Com o Guilherme, ficou decidido fechar a PRO-23 com esses números e abrir uma tarefa para trocar de modelo, sem refazer a avaliação por enquanto. Até essa troca, o agente, a CLI e a interface não respondem.
- Gabarito revisado depois da primeira correção (c21, n08: anos incompletos; c23: interpretação "mês mais quente já registrado"); antes dela, 97% e 87%.
- Histórico do pergunte-aos-dados em `avaliacao/historico/` e `docs/ANALISE-DE-ERROS.md`, marcado como medido na base antiga.

## 2026-12-11 — PRO-22: interface local do agente (Streamlit)

Implementado com o Antigravity (`gemini-4-neon-high`), 0 rodada(s) de correção; revisão, docs e publicação pelo Claude.

- `streamlit_app.py` + `src/clima_teresina/agente/interface.py` (camada de serviço sem Streamlit) + `.streamlit/config.toml` com tema claro e escuro.
- Mantidos do pergunte-aos-dados: resposta, SQL, tabela, passos, custo e latência, histórico, sugestões, escolha do modelo, limite por sessão e teto diário. Sem a base de processos; o seletor agora escolhe entre `local` e `neon`.
- Sugestões novas: série 2004–2026 no `local` e coleta recente (`leituras`) no `neon`.
- 16 testes novos (inclusive `AppTest` sem rede); 345 passando. Conferido de verdade: "Qual foi o mês mais quente de 2019?" → novembro, 30,0 °C (local) e a última leitura da coleta (Neon); o servidor responde em http://localhost:8501.

## 2026-12-11 — PRO-25: repositório pipeline_weather apagado

Feito direto pelo Claude (tarefa pequena, sem o Antigravity).

- Links trocados por uma nota histórica sem URL (README, `docs/PLANO.md`, `AGENTS.md`, docstring de `coleta.py`).
- `gh repo delete guidesiderio/pipeline_weather` e pasta local `../pipeline_weather` apagadas. O Docker não estava rodando, então não havia container do Airflow para derrubar. `public.clima_atual` e o projeto do Neon ficaram intactos.
- Perfil do GitHub: o README do perfil é gerado todo dia pelo `scripts/gerar_readme.py` a partir dos repositórios públicos, e editar o cartão à mão seria sobrescrito na manhã seguinte. O workflow foi rodado na hora: o cartão do pipeline_weather saiu e todos os links do perfil respondem. O clima-teresina entra sozinho quando o repositório ficar público.

## 2026-12-11 — PRO-21: agente texto → SQL trazido do pergunte-aos-dados

Implementado com o Antigravity (`gemini-4-neon-high`), 0 rodada(s) de correção; revisão, docs e publicação pelo Claude.

- Subpacote `src/clima_teresina/agente/`: laço do agente (prompts v1 e v2, estratégias esquema no prompt e ferramentas), cliente da OpenAI (só `gpt-5-mini`/`gpt-5-nano`, teto de 2500 tokens de saída), executores DuckDB e Postgres somente leitura e um dicionário único.
- `clima-teresina preparar-agente` monta `data/processed/agente.duckdb` com os mesmos SELECTs de `exportar_neon.TABELAS`; `clima-teresina perguntar` consulta a fonte `local` (padrão) ou `neon`.
- Fonte justiça, preparo do INMET duplicado, avaliação e Streamlit ficaram de fora.
- Conferido: "Qual foi o mês mais quente de 2019?" → novembro, 30,0 °C, com o SQL (US$ 0,002); pergunta sobre a última leitura no Neon; 329 testes + 4 de integração com o Neon passando.
- A definição de pronto ganhou o item do agente; `STATUS` voltou para `EM_ANDAMENTO`.

## 2026-12-10 20:40 — fechamento da fábrica

A fábrica de projetos foi encerrada a pedido do Guilherme. O supervisor tinha parado às 17:50 com sessões cortadas pelo limite de uso; o trabalho que ficou sem commit foi conferido (testes e lint passando) e commitado na sessão de fechamento. Não há mais sessões automáticas.

- Commitado o refinamento da comparação com o ERA5: viés A312 − ERA5 calculado antes e depois de 2020 (mudança de patamar), anos suspeitos fora da média e `reanalise.json` regerado. Item do plano marcado como feito.
- Atenção: o `STATUS` ficou como "aguardando a primeira sessão" até agora porque nenhuma sessão terminou sem bater no limite; o trabalho está no histórico do git.

## 2026-12-10 07:00 — sessão 2: fechamento do núcleo e extras

**Retomada.** A sessão anterior (2026-12-09 a 2026-12-10 02:30) fez os itens 1 a 7 do núcleo e o
deploy, mas parou antes de atualizar o plano e o diário: ficaram sem commit só `docs/analise.md`
e o `.gitignore` do painel (com `.vercel`), ambos completos e commitados nesta sessão.

Resumo do que a sessão anterior entregou (ver o histórico do git): ingestão do INMET por HTTP
Range com idempotência pelo CRC-32, parser com mapeamento por nome de coluna, Parquet por ano,
regras de qualidade e cobertura (`docs/qualidade.md`), métricas no DuckDB com tendência corrigida
pela autocorrelação, coleta horária OpenWeatherMap → Neon no GitHub Actions, painel Vite + React
em <https://clima-teresina.vercel.app> com a função `/api/recentes`.

**Feito nesta sessão:**

- README completo (pergunta, resultados, arquitetura em Mermaid, como rodar, rotinas, limitações).
- Extra: `exportar-neon` grava `clima_teresina.diario`, `mensal` e `anual` no Neon com
  comentários em português para o `pergunte-aos-dados` (8.043 dias, 265 meses, 23 anos).
- Extra: `atualizar-historico.yml`, todo dia 10, refaz o histórico, exporta para o Neon e faz
  commit dos agregados só se os dados mudaram. Rodado duas vezes à mão com sucesso.
- O projeto da Vercel já estava ligado ao GitHub, mas os builds de push falhavam (raiz `.`); a
  raiz passou a ser `painel/` e cada push na `main` publica o painel. O link local `.vercel` foi
  para a raiz do repositório.
- Corrigido o arredondamento dos agregados, que variava na última casa entre o Windows e o runner
  (médias exatamente em x,xx5 com ruído de ponto flutuante) e geraria commits à toa todo mês.

## 2026-12-09 — criação

Repositório criado pela fábrica de projetos com o plano inicial. Nenhum código ainda.
