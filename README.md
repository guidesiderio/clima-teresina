# Clima de Teresina

Histórico horário da estação automática do INMET em Teresina (A312, desde 2004-11-24),
comparado com a estação convencional do mesmo terreno (82578, série diária de 1961 a 2024), com a
reanálise ERA5 desde 1940 e somado a uma coleta contínua do clima atual pela OpenWeatherMap,
para responder uma pergunta simples:
**Teresina está mais quente?**

**Painel publicado:** <https://clima-teresina.vercel.app>

## A pergunta

Teresina está mais quente? Em detalhe:

- Quantos dias por ano a máxima passa de 40 °C?
- As noites esfriam menos (mínimas subindo, noites com mínima ≥ 25 °C)?
- Qual o mês mais quente de cada ano?
- Como o B-R-O-BRÓ (setembro a dezembro) mudou?
- Como está a umidade mínima nos meses secos (julho a outubro)?

## Resultados principais

Resumo de [`docs/analise.md`](docs/analise.md), com dados até 2026-11-30:

- **Na escala de décadas, sim.** Na reanálise ERA5 a média das máximas sobe **+0,29 °C por
  década desde 1961** (IC 95% de +0,17 a +0,41) e a das mínimas +0,16 °C (+0,06 a +0,26). A
  normal de 1991–2020 tem máximas 1,1 °C acima da de 1961–1990.
- **Medido no termômetro, também sim nas máximas.** A estação convencional 82578, no mesmo
  terreno da A312, mostra as máximas subindo **+0,16 °C por década** em 46 anos válidos entre
  1961 e 2020 (IC 95% de +0,03 a +0,28) e os dias ≥ 40 °C subindo +0,4 por década (recorde de 12
  dias em 2015). As mínimas dela não mostram tendência clara (+0,06 °C, de −0,13 a +0,26), e o
  viés dela contra o ERA5 nas mínimas muda até 1,3 °C entre décadas.
- **A estação sozinha ainda não permite cravar.** Descontada a
  época do ano, a máxima diária sobe **+0,5 °C por década** desde 2005, com intervalo de 95% de
  −0,3 a +1,3 °C (corrigido pela autocorrelação). As mínimas não mudaram (+0,0 °C por década).
- **2026 é o ano mais quente da série:** 25 dias com máxima ≥ 40 °C até novembro, mais que o
  dobro do recorde anterior (11 em 2012), e o B-R-O-BRÓ mais quente medido (máxima média de
  38,8 °C).
- **Outubro é o mês mais quente** em 10 dos 13 anos com o segundo semestre completo.
- **Desde 2020 a estação mede máximas cerca de 1 °C acima do ERA5**, uma mudança de patamar sem
  causa documentada; parte do recorde recente pode ser instrumental ou local. A comparação também
  confirma o problema de sensor de 2008 e 2018.
- **Só 12 dos 23 anos** têm cobertura suficiente para entrar nas médias anuais; 2025 não tem
  nenhum dado publicado. É o principal limite da análise.

## Relação com o `pipeline_weather`

Nota histórica: este repositório continua o antigo `pipeline_weather` (repositório apagado em
2026-12-11), que coletava o clima atual de Teresina na OpenWeatherMap com Airflow rodando no PC e gravava no
Neon. A coleta parou em 2026-09-18 porque dependia do computador ligado. Aqui a coleta roda no
GitHub Actions, e o histórico do INMET dá o contexto de duas décadas que faltava. As 4 leituras
antigas de `public.clima_atual` são copiadas para o schema deste projeto (a tabela original não
é alterada).

## Arquitetura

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

- **Ingestão** (`src/clima_teresina/inmet.py`, `remoto.py`): abre cada zip anual do INMET pela
  rede e baixa só o diretório central e o CSV de Teresina (cerca de 1,5 MB por ano em vez de
  100 MB). Um ano só é baixado de novo quando o CRC-32 do arquivo muda.
- **Parser** (`parser.py`, `processar.py`): reconhece as colunas pelo nome (o layout mudou em
  2019), trata `-9999` e vazios como nulos, converte o decimal com vírgula e o horário UTC para
  `America/Fortaleza`, e grava um Parquet por ano.
- **Qualidade** (`qualidade.py`): faixas físicas, saltos impossíveis e pluviômetro parado viram
  nulos na view; a cobertura define dias, meses e anos válidos. Relatório em
  [`docs/qualidade.md`](docs/qualidade.md).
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

As decisões técnicas, com motivo e alternativas, estão em [`docs/DECISOES.md`](docs/DECISOES.md);
o formato dos arquivos do INMET em [`docs/dados.md`](docs/dados.md).

## Como rodar do zero

Requisitos: Python 3.12, [uv](https://docs.astral.sh/uv/) e Node 24 (para o painel).

```bash
uv sync
uv run clima-teresina tudo        # baixar + processar + qualidade + metricas
```

Ou passo a passo:

```bash
uv run clima-teresina baixar      # baixa só o CSV de Teresina de cada zip anual do INMET
uv run clima-teresina processar   # gera data/processed/horario/ano=AAAA/dados.parquet
uv run clima-teresina qualidade   # cobertura e valores suspeitos em docs/qualidade.md
uv run clima-teresina metricas    # agregados do painel em painel/public/dados/metricas.json
uv run clima-teresina reanalise   # ERA5 desde 1940 (~5 min) e painel/public/dados/reanalise.json
```

`reanalise --sem-baixar` refaz só a comparação com o Parquet do ERA5 já baixado.

A estação convencional não tem download automático: peça em <https://bdmep.inmet.gov.br/> (só
e-mail, sem cadastro) os dados **diários** da estação **TERESINA (82578)** desde 1961-01-01, com
separador decimal ponto, salve o CSV em `data/raw/bdmep/teresina_82578.csv` e rode, depois de
`processar` e `reanalise`:

```bash
uv run clima-teresina convencional   # painel/public/dados/convencional.json
```

Os dados ficam em `data/` (fora do git) e são recriados pelos comandos acima.

Coleta contínua (precisa de `.env` com `DATABASE_URL` e `OPENWEATHER_API_KEY`; veja
`.env.exemplo`):

```bash
uv run clima-teresina coletar     # grava a leitura atual em clima_teresina.leituras
```

Tabelas diária, mensal e anual do histórico no Neon (schema `clima_teresina`, usadas pela fonte
`neon` do agente; cada tabela e coluna tem comentário em português):

```bash
uv run clima-teresina exportar-neon   # diario, mensal e anual; idempotente
```

No GitHub Actions os mesmos valores ficam como segredos do repositório
(`gh secret set DATABASE_URL` e `gh secret set OPENWEATHER_API_KEY`).

Painel:

```bash
cd painel
npm install
npm run dev                       # http://localhost:5173
npm test && npm run lint && npm run build
```

O projeto da Vercel está ligado a este repositório com a raiz em `painel/`: cada push na
`main` publica o painel em produção. A `DATABASE_URL` da função fica nas variáveis da Vercel
(`vercel env add`). Para publicar à mão, rode `vercel deploy --prod` na raiz do repositório.

### Rotinas automáticas (GitHub Actions)

| Workflow | Quando | O que faz |
|---|---|---|
| `ci.yml` | todo push e pull request | lint e testes do Python e do painel |
| `coleta.yml` | duas vezes por hora (minutos 17 e 47) | grava a leitura atual da OpenWeatherMap no Neon |
| `atualizar-historico.yml` | dia 10 de cada mês | baixa o INMET de novo, recalcula as métricas, refaz a comparação com o ERA5, exporta as tabelas para o Neon e, se os dados mudaram, faz commit dos agregados (o push republica o painel) |

Testes e lint do Python:

```bash
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

## Perguntar aos dados

O projeto inclui um agente texto → SQL que recebe perguntas em português sobre o clima de
Teresina, escreve um `SELECT` somente leitura, executa a consulta e devolve a resposta com o SQL
usado, a tabela do resultado, os passos do agente, o custo e a latência. **Roda só localmente**
(não vai para a Vercel) e precisa de `OPENAI_API_KEY` no `.env` (em 2026-12-12 cada pergunta custou
entre US$ 0,002 e US$ 0,006 com o `gpt-6.1-terra` e menos de US$ 0,001 com o `gpt-6-luna`).

Prepare o banco DuckDB local (uma vez, a partir dos Parquets gerados por `processar`) e abra a
interface em Streamlit, que inicia em <http://localhost:8501>:

```bash
uv run clima-teresina preparar-agente
uv run --env-file .env streamlit run streamlit_app.py
```

Também é possível consultar pela linha de comando:

```bash
uv run clima-teresina perguntar "Qual foi o mês mais quente de 2019?"
uv run clima-teresina perguntar --fonte neon "Qual era a temperatura na última leitura?"
```

Opções da CLI: `--modelo gpt-6-luna` (mais barato; o padrão é o `gpt-6.1-terra`), `--json`, `--estrategia ferramentas` (o modelo explora o
esquema com ferramentas em vez de recebê-lo no prompt) e `--versao v1` (prompt sem exemplos).

**Duas fontes disponíveis:**

- **Histórico (local)** (`local`, padrão): DuckDB em `data/processed/agente.duckdb` com as tabelas
  `diario`, `mensal` e `anual` (série 2004–2026 do INMET). Se o arquivo faltar mas o Parquet
  horário já estiver em `data/processed/horario`, a interface monta o banco automaticamente.
- **Neon: histórico + coleta recente** (`neon`): schema `clima_teresina` no Postgres do Neon, com
  as mesmas tabelas do histórico mais `leituras` (coleta horária recente da OpenWeatherMap). Só
  aparece no seletor da interface quando `DATABASE_URL` está definida no ambiente.

**Limites e tetos de gasto (interface):**

- Modelos permitidos: `gpt-6.1-terra` (mais preciso) e `gpt-6-luna` (mais barato), sempre com
  prompt `v2`. São os substitutos que a OpenAI indicou para o `gpt-5-mini` e o `gpt-5-nano`,
  aposentados em 2026-12-11.
- Limite de 300 caracteres por pergunta.
- `PERGUNTE_LIMITE_SESSAO`: máximo de perguntas por sessão do navegador (padrão `20`).
- `PERGUNTE_TETO_DIARIO_USD`: teto diário em dólares somando todas as sessões (padrão `0.50`).

Rodar com `uv run --env-file .env streamlit run streamlit_app.py` garante que `OPENAI_API_KEY`,
`DATABASE_URL` e eventuais ajustes de teto no `.env` sejam carregados antes da abertura do app.

## Avaliação do agente

O conjunto de avaliação em [`avaliacao/perguntas.yaml`](avaliacao/perguntas.yaml) tem 53 perguntas
em oito categorias (`agregacao`, `filtro_data`, `comparacao`, `ranking`, `ambigua`, `sem_resposta`,
`multi_passo` e `lacunas`): 50 valem para as duas fontes (`local` e `neon`) e 3 (`fonte: neon`)
dependem da tabela `leituras` da coleta contínua.

- **Acurácia de execução:** compara os valores devolvidos pelo `SELECT` final do agente com o
  resultado do SQL de referência (ou alternativas aceitas em perguntas ambíguas), aceitando colunas
  extras e tolerância numérica de 0,05. Nas perguntas `sem_resposta`, acerta quando o agente indica
  que não há dados (`encontrou_resposta=false`).
- **Gabarito:** as respostas da base histórica são calculadas pelo próprio banco local; na fonte
  `neon` (ao vivo, porque `leituras` muda a cada hora), o gabarito é recalculado antes de cada
  rodada e o valor esperado daquele momento fica salvo junto do resultado.
- **Teto de gasto:** `--teto` limita o gasto total em dólares somando todas as repetições (padrão
  `US$ 0.15`); ao atingir o limite, novas perguntas são puladas e o relatório é gravado com o que
  foi avaliado.

Comandos:

```bash
uv run clima-teresina referencias --fonte local --verificar            # confere o gabarito local
uv run clima-teresina avaliar --modelo gpt-6.1-terra --repeticoes 3 --teto 0.15
uv run clima-teresina avaliar --fonte local --modelo gpt-6-luna --teto 0.10
uv run clima-teresina resumo --saida avaliacao/resultados/RESUMO.md    # agrupa rodadas em Markdown
```

Resultados na base unificada (A312 2004–2026 + coleta recente no Neon), medidos em 2026-12-11 na
fonte `neon` com o prompt v2 ([resumo completo](avaliacao/resultados/RESUMO.md)):

| Modelo | Rodadas | Acurácia (mín.–máx.) | Custo por rodada | Latência mediana |
|---|---|---|---|---|
| `gpt-5-mini` | 2 | **99%** (98%–100%) | US$ 0,082 | 6,6 s |
| `gpt-5-nano` | 3 | **92%** (89%–94%) | US$ 0,024 | 6,0 s |

Acurácia por categoria (todas as rodadas):

| Categoria | `gpt-5-mini` | `gpt-5-nano` |
|---|---|---|
| agregacao | 100% | 96% |
| ambigua | 88% | 92% |
| comparacao | 100% | 90% |
| filtro_data | 100% | 100% |
| lacunas | 100% | 56% |
| multi_passo | 100% | 88% |
| ranking | 100% | 95% |
| sem_resposta | 100% | 94% |

- **Custo real:** US$ 0,2855 de um teto de US$ 0,30 (nano US$ 0,0717 em 3 rodadas; mini
  US$ 0,2138, incluindo a rodada perdida).
- **Os dois modelos foram aposentados durante a medição.** No meio da 3ª rodada do mini, a OpenAI
  passou a responder 404 ("deprecated") para o `gpt-5-mini` e o `gpt-5-nano`. Essa rodada ficou em
  [`avaliacao/resultados/invalidas/`](avaliacao/resultados/invalidas/), fora da tabela; por isso o
  mini tem 2 rodadas. Desde 2026-12-12 o agente usa os substitutos (`gpt-6.1-terra` e
  `gpt-6-luna`); os números acima continuam sendo os medidos nos modelos antigos e a avaliação
  nos novos ainda não foi refeita.
- **Erros que sobraram:** o nano cai na armadilha de lacunas (c42: ordena o ano pela média das
  máximas em vez da média, 1/3; c41 e c43, 2/3), às vezes não chega a um SQL final (c35, 0/3) e
  erra comparações e agregações isoladas. O mini errou uma vez (c26, terminou sem SQL).
- **Gabarito revisado depois da primeira correção:** em c21 e n08 a referência contava anos
  incompletos (2026) e os modelos, seguindo a convenção do dicionário, filtravam `ano_valido`. Em
  c23 ("qual o mês mais quente?") "o mês mais quente já registrado" passou a ser aceito como
  interpretação. As duas leituras agora valem. Antes dessa revisão, as mesmas rodadas davam 97%
  (mini) e 87% (nano). Na fonte `neon`, o SQL de referência precisou de `NULLS LAST`: o Postgres põe
  os nulos primeiro em `ORDER BY ... DESC` (2005, sem chuva medida, virava o ano mais chuvoso).

Histórico de avaliações na base antiga (medido no antigo projeto `pergunte-aos-dados`, apagado
em 2026-12-11, A312 2015–2024 e Neon em 2026-12-11; não comparável diretamente com a base
unificada): resumos em
[`avaliacao/historico/`](avaliacao/historico/) e análise de erros em
[`docs/ANALISE-DE-ERROS.md`](docs/ANALISE-DE-ERROS.md).

## Limitações

- **Série curta e com buracos.** A A312 começa no fim de 2004 e só 12 anos passam no critério de
  cobertura; 2025 não tem dados, 2020 e 2024 perderam noites inteiras. Com tão poucos anos o
  intervalo das tendências é largo.
- **Possível problema de sensor em 2018** (máximas baixas, mínimas e umidade altas ao mesmo
  tempo). O ano entra nas médias, mas deixa a tendência das noites quentes inutilizável.
- **Trocas de sensor e manutenção** não estão documentadas nos arquivos públicos; saltos de
  nível podem ser instrumentais.
- **Mudança de patamar desde 2019–2020:** a estação passou a medir máximas cerca de 0,9 °C acima
  do ERA5, sem causa documentada.
- **A reanálise não substitui a estação:** grade de 28 km, extremos suavizados (não serve para
  contar dias de 40 °C) e mínimas mensais mal acompanhadas (r = 0,29 nas anomalias).
- **Estação dentro da cidade:** parte de qualquer aquecimento pode ser ilha de calor urbana.
- **A coleta horária tem buracos grandes.** O agendamento do GitHub Actions é de melhor esforço e,
  neste repositório, quase não dispara: de 2026-12-10 05h UTC a 2026-12-12 04h UTC só 1 de cerca
  de 56 execuções agendadas rodou (nenhuma das ~21 depois que o workflow passou a tentar duas vezes
  por hora), e a tabela `leituras` recebeu 2 leituras por dia, a maioria de execuções manuais. A
  base recente serve para mostrar a última leitura e a faixa de valores, não uma série horária
  contínua. Um agendador externo chamando `workflow_dispatch` resolveria, mas exige conta nova e
  ficou de fora (decisão em [`docs/DECISOES.md`](docs/DECISOES.md)).
- **A coleta contínua é outra fonte.** A OpenWeatherMap mistura modelo e estações; serve para
  mostrar o presente, não para emendar na série do INMET.
- **A estação convencional (82578) tem lacunas longas e foi fechada.** Não há temperatura de
  1968 a 1975 nem em 1985, a máxima para em 2021 e o último registro útil é de 2024-12-07; só 46
  dos 64 anos entram na média das máximas. O viés dela contra o ERA5 nas mínimas muda até 1,3 °C
  entre décadas, então a tendência das mínimas dela não é confiável. Algumas mínimas parecem
  erro de digitação de 10 °C (11,1 °C em 2007-09-01 e 2007-09-02) e passam nas faixas físicas.

Detalhes e números em [`docs/analise.md`](docs/analise.md).
