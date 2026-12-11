> **Nota histórica:** Medido no projeto pergunte-aos-dados, na base antiga (A312 2015–2024 e Neon em 2026-12-11); não comparável diretamente com a base unificada.

# Fonte neon: clima de Teresina no Postgres do Neon (prompt v2 com as convenções, 2026-12-11)

Cada linha junta as rodadas de uma configuração (modelo · estratégia · versão do prompt) sobre o mesmo conjunto de perguntas. Acurácia = média das rodadas (mínimo–máximo).

| Configuração | Perguntas | Rodadas | Acurácia | Custo por rodada (US$) | Latência mediana (s) |
|---|---|---|---|---|---|
| neon · gpt-5-mini · esquema_no_prompt · v2 | 12 | 3 | **100%** (100%–100%) | 0.0144 | 5.8 |
| neon · gpt-5-nano · esquema_no_prompt · v2 | 12 | 3 | **81%** (75%–92%) | 0.0038 | 5.2 |

## Acurácia por categoria (todas as rodadas)

| Categoria | neon · gpt-5-mini · esquema_no_prompt · v2 | neon · gpt-5-nano · esquema_no_prompt · v2 |
|---|---|---|
| agregacao | 100% | 100% |
| comparacao | 100% | 100% |
| filtro_data | 100% | 67% |
| ranking | 100% | 33% |
| sem_resposta | 100% | 100% |

## Perguntas com algum erro (acertos / rodadas)

| Pergunta | neon · gpt-5-mini · esquema_no_prompt · v2 | neon · gpt-5-nano · esquema_no_prompt · v2 |
|---|---|---|
| n03 | 3/3 | 1/3 ⚠️ |
| n05 | 3/3 | 2/3 ⚠️ |
| n08 | 3/3 | 0/3 ⚠️ |
| n09 | 3/3 | 2/3 ⚠️ |
