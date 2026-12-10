# Clima de Teresina

Histórico horário da estação automática do INMET em Teresina (A312, desde 2004-11-24) somado a
uma coleta contínua do clima atual pela OpenWeatherMap, para responder uma pergunta simples:
**Teresina está mais quente?**

Projeto em construção. O plano está em [`docs/PLANO.md`](docs/PLANO.md) e o diário em
[`docs/PROGRESSO.md`](docs/PROGRESSO.md).

## Relação com o `pipeline_weather`

Este repositório continua o [`pipeline_weather`](https://github.com/guidesiderio/pipeline_weather),
que coletava o clima atual de Teresina na OpenWeatherMap com Airflow rodando no PC e gravava no
Neon. A coleta parou em 2026-09-18 porque dependia do computador ligado. Aqui a coleta passa a
rodar no GitHub Actions, e o histórico do INMET dá o contexto de duas décadas que faltava.

## Como rodar

Requisitos: Python 3.12 e [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run clima-teresina baixar      # baixa só o CSV de Teresina de cada zip anual do INMET
uv run clima-teresina processar   # gera data/processed/horario/ano=AAAA/dados.parquet
uv run clima-teresina qualidade   # cobertura e valores suspeitos em docs/qualidade.md
uv run clima-teresina metricas    # agregados do painel em data/processed/metricas.json
uv run clima-teresina tudo        # os quatro passos acima em sequência
uv run pytest                     # testes
uv run ruff check . && uv run ruff format --check .
```

Os dados ficam em `data/` (fora do git) e são recriados pelos comandos acima.
