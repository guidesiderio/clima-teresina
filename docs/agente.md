# Agente texto → SQL

O agente recebe uma pergunta em português, escreve um `SELECT` somente leitura, executa a consulta e devolve a resposta com o SQL, a tabela do resultado, o custo e a latência. A interface também mostra os passos do agente.

Ele roda só localmente e precisa de `OPENAI_API_KEY` no `.env`. Em 2026-12-12 cada pergunta custou entre US$ 0,002 e US$ 0,006 com o `gpt-6.1-terra` e menos de US$ 0,001 com o `gpt-6-luna`.

## Como usar

Monte o banco local uma vez, depois de `uv run clima-teresina tudo`:

```bash
uv run clima-teresina preparar-agente
```

Pela linha de comando:

```bash
uv run clima-teresina perguntar "Qual foi o mês mais quente de 2019?"
uv run clima-teresina perguntar --fonte neon "Qual era a temperatura na última leitura?"
```

| Opção | Efeito |
|---|---|
| `--fonte neon` | consulta o Neon em vez do banco local |
| `--modelo gpt-6-luna` | modelo mais barato; o padrão é o `gpt-6.1-terra` |
| `--json` | saída em JSON |
| `--estrategia ferramentas` | o modelo explora o esquema com ferramentas em vez de recebê-lo no prompt |
| `--versao v1` | prompt antigo, sem exemplos |

Pela interface em Streamlit, em <http://localhost:8501>:

```bash
uv run --env-file .env streamlit run streamlit_app.py
```

O `--env-file` garante que as chaves e os tetos do `.env` sejam lidos antes de a interface abrir.

## Fontes

- **`local`** (padrão): DuckDB em `data/processed/agente.duckdb`, com as tabelas `diario`, `mensal` e `anual` da A312. Se o arquivo faltar e o Parquet horário existir, a interface monta o banco sozinha.
- **`neon`**: schema `clima_teresina` no Postgres, com as mesmas tabelas e mais `leituras`, da coleta recente. Só aparece na interface quando `DATABASE_URL` está definida.

"Mês mais quente" aqui é o de maior temperatura **média**. O painel e a [análise](analise.md) usam a média das **máximas**, então as duas respostas podem ser diferentes para o mesmo ano.

## Limites da interface

- 300 caracteres por pergunta.
- `PERGUNTE_LIMITE_SESSAO`: perguntas por sessão do navegador (padrão `20`).
- `PERGUNTE_TETO_DIARIO_USD`: gasto diário em dólares, somando todas as sessões (padrão `0.50`).

## Avaliação

O conjunto de avaliação em [`avaliacao/perguntas.yaml`](../avaliacao/perguntas.yaml) tem 53 perguntas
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
fonte `neon` com o prompt v2 ([resumo completo](../avaliacao/resultados/RESUMO.md)):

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
  [`avaliacao/resultados/invalidas/`](../avaliacao/resultados/invalidas/), fora da tabela; por isso o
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
[`avaliacao/historico/`](../avaliacao/historico/) e análise de erros em
[ANALISE-DE-ERROS.md](ANALISE-DE-ERROS.md).
