> **Nota histórica:** Medido no projeto pergunte-aos-dados, na base antiga (A312 2015–2024 e Neon em 2026-12-11); não comparável diretamente com a base unificada.

# Antes × depois da rodada de melhoria (2026-12-10)

Cada linha junta as rodadas de uma configuração (modelo · estratégia · versão do prompt) sobre o mesmo conjunto de perguntas. Acurácia = média das rodadas (mínimo–máximo).

| Configuração | Perguntas | Rodadas | Acurácia | Custo por rodada (US$) | Latência mediana (s) |
|---|---|---|---|---|---|
| gpt-5-mini · esquema_no_prompt · v1 | 42 | 3 | **95%** (95%–95%) | 0.0575 | 7.7 |
| gpt-5-mini · esquema_no_prompt · v2 | 42 | 3 | **99%** (98%–100%) | 0.0634 | 8.4 |
| gpt-5-nano · esquema_no_prompt · v1 | 42 | 3 | **93%** (88%–98%) | 0.0160 | 4.5 |
| gpt-5-nano · esquema_no_prompt · v2 | 42 | 3 | **96%** (93%–98%) | 0.0188 | 4.9 |

## Acurácia por categoria (todas as rodadas)

| Categoria | gpt-5-mini · esquema_no_prompt · v1 | gpt-5-mini · esquema_no_prompt · v2 | gpt-5-nano · esquema_no_prompt · v1 | gpt-5-nano · esquema_no_prompt · v2 |
|---|---|---|---|---|
| agregacao | 100% | 100% | 94% | 100% |
| ambigua | 100% | 92% | 100% | 92% |
| comparacao | 100% | 100% | 100% | 87% |
| filtro_data | 100% | 100% | 94% | 100% |
| horario | 100% | 100% | 100% | 92% |
| lacunas | 0% | 100% | 17% | 100% |
| multi_passo | 100% | 100% | 95% | 95% |
| ranking | 100% | 100% | 100% | 100% |
| sem_resposta | 100% | 100% | 92% | 100% |

## Perguntas com algum erro (acertos / rodadas)

| Pergunta | gpt-5-mini · esquema_no_prompt · v1 | gpt-5-mini · esquema_no_prompt · v2 | gpt-5-nano · esquema_no_prompt · v1 | gpt-5-nano · esquema_no_prompt · v2 |
|---|---|---|---|---|
| q05 | 3/3 | 3/3 | 2/3 ⚠️ | 3/3 |
| q07 | 3/3 | 3/3 | 2/3 ⚠️ | 3/3 |
| q12 | 3/3 | 3/3 | 3/3 | 1/3 ⚠️ |
| q20 | 3/3 | 3/3 | 3/3 | 2/3 ⚠️ |
| q23 | 3/3 | 2/3 ⚠️ | 3/3 | 2/3 ⚠️ |
| q30 | 3/3 | 3/3 | 2/3 ⚠️ | 3/3 |
| q32 | 3/3 | 3/3 | 2/3 ⚠️ | 3/3 |
| q37 | 3/3 | 3/3 | 3/3 | 2/3 ⚠️ |
| q41 | 0/3 ⚠️ | 3/3 | 1/3 ⚠️ | 3/3 |
| q42 | 0/3 ⚠️ | 3/3 | 0/3 ⚠️ | 3/3 |
