# Plano: Clima de Teresina — histórico do INMET mais coleta contínua

## Objetivo

Continuação do antigo projeto `pipeline_weather` (repositório apagado em 2026-12-11, depois que a coleta e as 4 leituras dele vieram para cá). Junta três partes:

1. Carga histórica dos dados horários da estação automática do INMET em Teresina (A312) e, se existir, da estação convencional, cobrindo o máximo de anos disponíveis.
2. Coleta contínua do clima atual na OpenWeatherMap rodando na nuvem (GitHub Actions agendado), e não mais no Airflow do PC, que parou em 2026-09-18 porque dependia do computador ligado.
3. Painel comparando passado e presente.

Pergunta que responde: Teresina está mais quente? Quantos dias acima de 40 °C por ano, se as noites esfriam menos (mínimas subindo), qual o mês mais quente de cada ano, como o B-R-O-BRÓ (setembro a dezembro) mudou, umidade mínima nos meses secos.

## Definição de pronto

Definida com o Guilherme em 2026-12-11. O projeto termina quando todos os itens abaixo estiverem marcados; depois disso só entra manutenção (algo que quebrou), não melhorias novas. Itens fora do escopo não são sugeridos.

**Base comum:** repositório público e sem segredos; README completo com o link do projeto no ar; projeto no ar e funcionando; CI verde. *(Repositório público desde 2026-12-12, PRO-10, depois de revisar o histórico.)*

- [x] Painel, análise, coleta horária no Neon e atualização mensal automáticas.
- [x] Cadastro no BDMEP e pedido dos dados diários da estação 82578 desde 1961. *(PRO-8, 2026-12-12: feito pelo agente a pedido do Guilherme; o BDMEP só pede e-mail, sem cadastro)*
- [x] Série da estação convencional integrada à análise e ao painel. *(PRO-9, 2026-12-12)*
- [x] Repositórios `pipeline_weather` e `pergunte-aos-dados` apagados sem deixar link quebrado. *(2026-12-11: `pipeline_weather` na PRO-25, `pergunte-aos-dados` na PRO-26)*
- [x] Agente texto → SQL (vindo do antigo `pergunte-aos-dados`, sem a fonte justiça) respondendo perguntas em português sobre a base local (DuckDB) e o Neon, com interface local e avaliação da taxa de acerto. *(PRO-21, PRO-22 e PRO-23, 2026-12-11. Em 2026-12-12, na PRO-27, trocado para o `gpt-6.1-terra` e o `gpt-6-luna`, depois que a OpenAI aposentou o `gpt-5-mini` e o `gpt-5-nano`)*

**Fora do escopo:** outras capitais do Nordeste, alerta de onda de calor.

## Fontes e contas

- Dados históricos do INMET: https://portal.inmet.gov.br/dadoshistoricos (um zip por ano com todas as estações; CSV com cabeçalho de metadados, separador `;`, decimal `,`, codificação latin-1, horário UTC). Baixe ano a ano, extraia só os arquivos de Teresina, descarte o resto.
- OpenWeatherMap: chave em `.env` como `OPENWEATHER_API_KEY` (a mesma do pipeline_weather).
- Neon: `DATABASE_URL` e `DATABASE_URL_UNPOOLED` em `.env` (o mesmo banco do pipeline_weather). Use o schema `clima_teresina`. A tabela `public.clima_atual` tem 4 leituras antigas; pode lê-la e copiar as leituras para o seu schema, mas não a altere.
- Configure `OPENWEATHER_API_KEY` e `DATABASE_URL` como segredos do GitHub Actions com `gh secret set`.

## Stack

Python 3.12 + uv, DuckDB + Parquet para o histórico, Postgres (Neon) para a coleta contínua, GitHub Actions com cron horário para a coleta, painel Vite + React + TS na Vercel lendo agregados estáticos do histórico e uma função serverless (ou JSON gerado periodicamente pelo Actions) para as leituras recentes.

## Tarefas (núcleo)

- [x] Estrutura do repositório (uv, ruff, pytest, CI), README inicial explicando a relação com o pipeline_weather.
- [x] Primeiro passo da ideia: baixar um ano do INMET, abrir o CSV de Teresina no DuckDB e documentar o formato em `docs/dados.md`.
- [x] Ingestão histórica: download idempotente de todos os anos, extração só de Teresina, parser robusto (cabeçalho, -9999 e vazios como nulos, decimal com vírgula, mudanças de layout entre anos, UTC → America/Fortaleza), Parquet particionado por ano; testes com trechos reais como fixture.
- [x] Qualidade dos dados: cobertura por ano (horas faltantes), valores impossíveis, relatório em `docs/qualidade.md`; as métricas anuais só usam anos com cobertura suficiente (limite documentado).
- [x] Métricas no DuckDB: máxima e mínima diárias, dias ≥ 40 °C por ano, noites quentes (mínima ≥ 25 °C), mês mais quente de cada ano, tendência por década (regressão simples com intervalo), umidade mínima nos meses secos; testes.
- [x] Coleta contínua: coletor OpenWeatherMap → Neon com carga idempotente (chave em cidade + horário observado), workflow do GitHub Actions a cada hora com os segredos configurados; rode o workflow uma vez manualmente (`gh workflow run`) e confirme a linha no Neon.
- [x] Painel: "Teresina está mais quente?" com a resposta direta no topo, gráficos de série histórica, dias acima de 40 °C por ano, mapa de calor ano × mês, comparação do mês atual com a média histórica, leituras recentes da coleta contínua.
- [x] Deploy na Vercel; URL no README.
- [x] README completo com diagrama Mermaid e `docs/analise.md` com os achados e as limitações (troca de sensores, falhas de cobertura, estação dentro da cidade).

## Extras

- [x] Atualização automática do histórico do INMET uma vez por ano/mês pelo Actions.
- [x] Comparar com reanálise (ERA5 via Open-Meteo Historical API, gratuita e sem chave) para preencher lacunas e validar.
- [x] Exportar as tabelas diárias para o Neon (schema `clima_teresina`) para o projeto pergunte-aos-dados (hoje usadas pela fonte `neon` do agente; o pergunte-aos-dados foi apagado na PRO-26).
- [x] Agente texto → SQL trazido para cá: `clima-teresina preparar-agente` e `clima-teresina perguntar` (2026-12-11, PRO-21).
- [x] Interface local do agente em Streamlit (2026-12-11, PRO-22).
- [x] Avaliação do agente na base unificada: 53 perguntas, `clima-teresina avaliar` (2026-12-11, PRO-23).

## Melhorias futuras

- Outras capitais do Nordeste para comparação.
- Alerta de onda de calor.
