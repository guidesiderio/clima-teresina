# Base unificada: fonte neon, prompt v2 (2026-12-11)

Cada linha junta as rodadas de uma configuração (fonte · modelo · estratégia · versão do prompt) sobre o mesmo conjunto de perguntas. Acurácia = média das rodadas (mínimo–máximo).

| Configuração | Perguntas | Rodadas | Acurácia | Custo por rodada (US$) | Latência mediana (s) |
|---|---|---|---|---|---|
| neon · gpt-5-mini · esquema_no_prompt · v2 | 53 | 2 | **99%** (98%–100%) | 0.0816 | 6.6 |
| neon · gpt-5-nano · esquema_no_prompt · v2 | 53 | 3 | **92%** (89%–94%) | 0.0239 | 6.0 |

## Acurácia por categoria (todas as rodadas)

| Categoria | neon · gpt-5-mini · esquema_no_prompt · v2 | neon · gpt-5-nano · esquema_no_prompt · v2 |
|---|---|---|
| agregacao | 100% | 96% |
| ambigua | 88% | 92% |
| comparacao | 100% | 90% |
| filtro_data | 100% | 100% |
| lacunas | 100% | 56% |
| multi_passo | 100% | 88% |
| ranking | 100% | 95% |
| sem_resposta | 100% | 94% |

## Perguntas com algum erro (acertos / rodadas)

| Pergunta | neon · gpt-5-mini · esquema_no_prompt · v2 | neon · gpt-5-nano · esquema_no_prompt · v2 |
|---|---|---|
| c03 | 2/2 | 2/3 ⚠️ |
| c12 | 2/2 | 2/3 ⚠️ |
| c14 | 2/2 | 2/3 ⚠️ |
| c18 | 2/2 | 2/3 ⚠️ |
| c20 | 2/2 | 2/3 ⚠️ |
| c23 | 2/2 | 2/3 ⚠️ |
| c26 | 1/2 ⚠️ | 3/3 |
| c35 | 2/2 | 0/3 ⚠️ |
| c41 | 2/2 | 2/3 ⚠️ |
| c42 | 2/2 | 1/3 ⚠️ |
| c43 | 2/2 | 2/3 ⚠️ |
