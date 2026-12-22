# Arquitetura

```mermaid
flowchart LR
    subgraph Histórico
        INMET["Portal do INMET<br/>zips anuais (todas as estações)"]
        INMET -- "HTTP Range:<br/>só o CSV da A312" --> CSV["data/raw/inmet<br/>CSV por ano"]
        CSV -- "parser<br/>(layouts, -9999, UTC → local)" --> PQ["data/processed/horario<br/>Parquet por ano"]
        PQ --> DUCK["DuckDB<br/>qualidade + métricas"]
        DUCK --> QUAL["docs/qualidade.md"]
        DUCK --> JSON["painel/public/dados<br/>metricas.json"]
        DUCK -- "exportar-neon<br/>(mensal pelo Actions)" --> NEON
        OM["Open-Meteo<br/>ERA5 e ERA5-Land desde 1940"] -- "blocos de 10 anos" --> ERA["data/processed/era5<br/>Parquet diário"]
        ERA --> DUCK
        DUCK --> RJSON["painel/public/dados<br/>reanalise.json"]
        BDMEP["BDMEP (pedido por e-mail)<br/>estação convencional 82578"] --> BCSV["data/raw/bdmep<br/>CSV diário 1961–2025"]
        BCSV -- "convencional<br/>(uma vez, local)" --> DUCK
        DUCK --> CJSON["painel/public/dados<br/>convencional.json"]
    end

    subgraph "Coleta contínua"
        GHA["GitHub Actions<br/>cron 2× por hora (muitas puladas)"] --> OWM["OpenWeatherMap<br/>clima atual"]
        GHA -- "insert idempotente<br/>(cidade + horário observado)" --> NEON[("Neon Postgres<br/>schema clima_teresina")]
    end

    subgraph "Painel (Vercel)"
        SPA["Vite + React + TS"]
        API["Função /api/recentes"]
    end

    JSON --> SPA
    RJSON --> SPA
    CJSON --> SPA
    NEON --> API --> SPA

    subgraph "Agente texto → SQL (local)"
        AG["Agente texto → SQL<br/>(gpt-6.1-terra / gpt-6-luna)"]
        ADB["data/processed/agente.duckdb<br/>diario, mensal, anual"]
        CLI["CLI: clima-teresina perguntar"]
        UI["Interface local (Streamlit)<br/>streamlit_app.py"]
    end

    DUCK -- "preparar-agente" --> ADB
    ADB -- "SELECT somente leitura" --> AG
    NEON -- "SELECT somente leitura<br/>(fonte neon)" --> AG
    AG --> CLI
    AG --> UI
```

## Etapas

- **Ingestão** (`src/clima_teresina/inmet.py`, `remoto.py`): abre cada zip anual do INMET pela
  rede e baixa só o diretório central e o CSV de Teresina (cerca de 1,5 MB por ano em vez de
  100 MB). Um ano só é baixado de novo quando o CRC-32 do arquivo muda.
- **Parser** (`parser.py`, `processar.py`): reconhece as colunas pelo nome (o layout mudou em
  2019), trata `-9999` e vazios como nulos, converte o decimal com vírgula e o horário UTC para
  `America/Fortaleza`, e grava um Parquet por ano.
- **Qualidade** (`qualidade.py`): faixas físicas, saltos impossíveis e pluviômetro parado viram
  nulos na view; a cobertura define dias, meses e anos válidos. Relatório em
  [`docs/qualidade.md`](qualidade.md).
- **Métricas** (`metricas.py`): máximas e mínimas diárias, dias ≥ 40 °C, noites ≥ 25 °C, mês
  mais quente, B-R-O-BRÓ, umidade nos meses secos e tendência por década com intervalo de 95%,
  tudo em SQL no DuckDB. Exporta os agregados (cerca de 100 KB) que o painel lê.
- **Reanálise** (`reanalise.py`): baixa o ERA5 e o ERA5-Land diários do Open-Meteo (gratuito,
  sem chave), compara dia a dia com a A312 (viés, REQM, correlação diária e das anomalias
  mensais), mede o viés de cada ano, preenche os meses inválidos da estação com ERA5 corrigido
  pelo viés daquele mês e calcula as tendências desde 1961 e 1979.
- **Estação convencional** (`convencional.py`): lê o CSV diário do BDMEP da estação 82578
  (colunas pelo nome, `null` como nulo), aplica as faixas físicas e descarta máxima menor que a
  mínima, avalia a cobertura mês a mês por variável, calcula médias anuais, dias ≥ 40 °C e noites
  ≥ 25 °C com as mesmas regras da A312, compara dia a dia com a A312 e por década com o ERA5 e
  estima as tendências. Como a estação foi fechada e o CSV não vem de download automático, o
  `convencional.json` é gerado uma vez, localmente, e versionado.
- **Coleta** (`coleta.py`, `.github/workflows/coleta.yml`): uma leitura por hora da
  OpenWeatherMap gravada no Neon, com a resposta bruta em `jsonb`. O workflow tenta duas vezes
  por hora; a segunda tentativa sai sem chamar a API se a hora já tiver leitura.
- **Agente texto → SQL** (`src/clima_teresina/agente/`, `streamlit_app.py`): recebe uma pergunta em
  português, lê o dicionário de dados (`dicionario.yaml`, com as convenções: dia de chuva é ≥ 1 mm,
  "mês mais quente" usa a temperatura média, só dias/meses/anos válidos), escreve um SELECT e
  responde citando o SQL. Consulta o banco DuckDB local (`diario`, `mensal`, `anual`, as mesmas
  tabelas exportadas para o Neon) ou o Neon (que tem também `leituras`). O executor aceita só
  um SELECT, abre o banco em modo somente leitura e bloqueia acesso a arquivos e funções de
  sistema. Usa só `gpt-6.1-terra` ou `gpt-6-luna`, com teto de tokens, de passos e de gasto na
  interface local em Streamlit.
- **Painel** (`painel/`): página estática com os agregados do histórico e uma função serverless
  que lê as últimas 72 horas da coleta no Neon (a URL do banco fica só no servidor).

As decisões, com motivo e alternativas, estão em [DECISOES.md](DECISOES.md); o formato dos arquivos do INMET, em [dados.md](dados.md).

## Rodar cada etapa

```bash
uv run clima-teresina baixar         # só o CSV de Teresina de cada zip anual do INMET
uv run clima-teresina processar      # data/processed/horario/ano=AAAA/dados.parquet
uv run clima-teresina qualidade      # docs/qualidade.md
uv run clima-teresina metricas       # painel/public/dados/metricas.json
uv run clima-teresina reanalise      # ERA5 e painel/public/dados/reanalise.json
uv run clima-teresina convencional   # painel/public/dados/convencional.json
```

- `tudo` roda as quatro primeiras em sequência.
- `reanalise --sem-baixar` refaz só a comparação com o Parquet do ERA5 já baixado.
- `convencional` vem depois de `processar` e `reanalise` e precisa do CSV [pedido ao INMET](dados.md#como-pedir-a-série-da-estação-convencional).
- Os dados brutos e intermediários ficam em `data/`, fora do git.

Os comandos que usam o Neon leem o `.env` (modelo em `.env.exemplo`):

```bash
uv run clima-teresina coletar        # clima_teresina.leituras; precisa de DATABASE_URL e OPENWEATHER_API_KEY
uv run clima-teresina exportar-neon  # diario, mensal e anual; idempotente; precisa de DATABASE_URL
```

## Rotinas automáticas

| Workflow | Quando | O que faz |
|---|---|---|
| `ci.yml` | push na `main` e pull requests | lint e testes do Python e do painel |
| `coleta.yml` | duas vezes por hora (minutos 17 e 47) | grava a leitura atual da OpenWeatherMap no Neon |
| `atualizar-historico.yml` | dia 10 de cada mês | baixa o INMET de novo, recalcula as métricas, refaz a comparação com o ERA5, exporta as tabelas para o Neon e, se os dados mudaram, faz commit dos agregados (o push republica o painel) |

`DATABASE_URL` e `OPENWEATHER_API_KEY` ficam como segredos do repositório no GitHub (`gh secret set NOME`).

### Buracos na coleta

O agendamento do GitHub Actions é de melhor esforço. De 2026-12-10 05h UTC a 2026-12-12 04h UTC, só 1 de cerca de 56 execuções agendadas rodou, e nenhuma das cerca de 21 depois que o workflow passou a tentar duas vezes por hora. Nesses dias a tabela `leituras` recebeu 2 leituras por dia, a maioria de execuções manuais.

A base recente serve para mostrar a última leitura e a faixa de valores, não uma série horária contínua. Um agendador externo que chamasse `workflow_dispatch` resolveria, mas exige conta nova e ficou de fora ([decisão](DECISOES.md)).

## Publicação do painel

O projeto da Vercel está ligado ao repositório com a raiz em `painel/`: cada push na `main` publica em produção. A `DATABASE_URL` da função `/api/recentes` fica nas variáveis da Vercel (`vercel env add`). Para publicar à mão, rode `vercel deploy --prod` na raiz do repositório.

## Origem do projeto

Este repositório continua o antigo `pipeline_weather` (apagado em 2026-12-11), que coletava o clima atual com Airflow num computador pessoal e gravava no Neon. A coleta parou em 2026-09-18 porque dependia da máquina ligada. As 4 leituras antigas de `public.clima_atual` são copiadas para o schema deste projeto, sem alterar a tabela original.
