> **Nota histórica:** Medido no projeto pergunte-aos-dados, na base antiga (A312 2015–2024 e Neon em 2026-12-11); não comparável diretamente com a base unificada.

# Estratégias: esquema no prompt × ferramentas (prompt v2, 2026-12-10)

Cada linha junta as rodadas de uma configuração (modelo · estratégia · versão do prompt) sobre o mesmo conjunto de perguntas. Acurácia = média das rodadas (mínimo–máximo).

| Configuração | Perguntas | Rodadas | Acurácia | Custo por rodada (US$) | Latência mediana (s) |
|---|---|---|---|---|---|
| gpt-5-mini · esquema_no_prompt · v2 | 42 | 3 | **99%** (98%–100%) | 0.0634 | 8.4 |
| gpt-5-mini · ferramentas · v2 | 42 | 3 | **99%** (98%–100%) | 0.0725 | 11.2 |
| gpt-5-nano · esquema_no_prompt · v2 | 42 | 3 | **96%** (93%–98%) | 0.0188 | 4.9 |
| gpt-5-nano · ferramentas · v2 | 42 | 3 | **94%** (90%–98%) | 0.0206 | 5.7 |

## Acurácia por categoria (todas as rodadas)

| Categoria | gpt-5-mini · esquema_no_prompt · v2 | gpt-5-mini · ferramentas · v2 | gpt-5-nano · esquema_no_prompt · v2 | gpt-5-nano · ferramentas · v2 |
|---|---|---|---|---|
| agregacao | 100% | 100% | 100% | 100% |
| ambigua | 92% | 100% | 92% | 92% |
| comparacao | 100% | 100% | 87% | 93% |
| filtro_data | 100% | 94% | 100% | 94% |
| horario | 100% | 100% | 92% | 92% |
| lacunas | 100% | 100% | 100% | 100% |
| multi_passo | 100% | 100% | 95% | 90% |
| ranking | 100% | 100% | 100% | 100% |
| sem_resposta | 100% | 100% | 100% | 92% |

## Perguntas com algum erro (acertos / rodadas)

| Pergunta | gpt-5-mini · esquema_no_prompt · v2 | gpt-5-mini · ferramentas · v2 | gpt-5-nano · esquema_no_prompt · v2 | gpt-5-nano · ferramentas · v2 |
|---|---|---|---|---|
| q09 | 3/3 | 2/3 ⚠️ | 3/3 | 3/3 |
| q12 | 3/3 | 3/3 | 1/3 ⚠️ | 2/3 ⚠️ |
| q20 | 3/3 | 3/3 | 2/3 ⚠️ | 2/3 ⚠️ |
| q23 | 2/3 ⚠️ | 3/3 | 2/3 ⚠️ | 2/3 ⚠️ |
| q27 | 3/3 | 3/3 | 3/3 | 2/3 ⚠️ |
| q32 | 3/3 | 3/3 | 3/3 | 2/3 ⚠️ |
| q35 | 3/3 | 3/3 | 3/3 | 2/3 ⚠️ |
| q37 | 3/3 | 3/3 | 2/3 ⚠️ | 3/3 |
| q39 | 3/3 | 3/3 | 3/3 | 2/3 ⚠️ |
