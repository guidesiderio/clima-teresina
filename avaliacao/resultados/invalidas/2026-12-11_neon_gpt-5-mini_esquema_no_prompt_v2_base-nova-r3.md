# Avaliação — 2026-12-11 14:08 (base-nova-r3)

- Fonte: `neon`; modelo: `gpt-5-mini`; estratégia: `esquema_no_prompt`; versão do prompt: `v2`
- Perguntas avaliadas: 53
- **Acurácia de execução: 45%** (24/53)
- Valores certos no texto da resposta: 45%
- Custo total: US$ 0.0505 (teto US$ 0.06); por pergunta: US$ 0.0010
- Latência: mediana 1.4 s, p90 13.4 s
- Tokens: 207594 de entrada, 21311 de saída; chamadas ao modelo: 52; erros de SQL corrigidos ou não: 1

## Por categoria

| Categoria | Acertos | Acurácia |
|---|---|---|
| agregacao | 6/9 | 67% |
| filtro_data | 5/9 | 56% |
| comparacao | 5/7 | 71% |
| ranking | 5/7 | 71% |
| sem_resposta | 1/6 | 17% |
| ambigua | 2/4 | 50% |
| multi_passo | 0/8 | 0% |
| lacunas | 0/3 | 0% |

## Pergunta a pergunta

| | Id | Categoria | Pergunta | Resposta do agente | s | US$ |
|---|---|---|---|---|---|---|
| ✅ | c01 | agregacao | Qual foi o mês mais quente de 2019 em Teresina? | O mês mais quente de 2019 em Teresina foi novembro, com temperatura média de 30,0 °C. | 7.7 | 0.0019 |
| ✅ | c02 | agregacao | Quanto choveu em Teresina em 2018? | Em 2018 choveu 1.558,2 mm em Teresina. | 9.1 | 0.0023 |
| ✅ | c03 | agregacao | Quantos dias a temperatura máxima chegou a 40 °C ou mais em todo o período dos dados? | 64 dias | 5.5 | 0.0010 |
| ✅ | c04 | agregacao | Qual foi a temperatura média de outubro de 2023? | A temperatura média de outubro de 2023 foi de 30,6 °C. | 5.7 | 0.0010 |
| ✅ | c05 | agregacao | Quantos dias de chuva teve em 2017? | Em 2017 houve 89 dias de chuva. (Usei apenas dias com dia_valido = true; a pergunta refere-se ao histórico do INMET, então usei a tabela diario; o SQL abaixo é… | 8.5 | 0.0021 |
| ✅ | c06 | agregacao | Quantas noites quentes (mínima de 25 °C ou mais) Teresina teve em 2016? | 2016 teve 49 noites quentes. | 6.7 | 0.0011 |
| ✅ | c07 | filtro_data | Qual foi a temperatura máxima em Teresina no dia 15 de novembro de 2023? | A temperatura máxima em 15 de novembro de 2023 foi 38,9 °C. | 7.7 | 0.0018 |
| ✅ | c08 | filtro_data | Quanto choveu entre 10 e 20 de março de 2018? | Choveu 12,6 mm entre 10 e 20 de março de 2018. | 18.9 | 0.0027 |
| ✅ | c09 | filtro_data | Qual foi a menor temperatura registrada em julho de 2016? | A menor temperatura registrada em julho de 2016 foi de 16,3 °C. | 9.9 | 0.0023 |
| ✅ | c10 | filtro_data | Quanto choveu no primeiro semestre de 2017? | No primeiro semestre de 2017 choveu 962,0 mm. | 13.4 | 0.0019 |
| ✅ | c11 | filtro_data | Quanto choveu no B-R-O-BRÓ de 2023? | No B-R-O-BRÓ de 2023 choveu 82,4 mm. | 7.6 | 0.0015 |
| ✅ | c12 | comparacao | Choveu mais em 2023 do que em 2016? Quanto a mais? | Sim — em 2023 choveu 550,6 mm a mais que em 2016 (2023: 1.327,2 mm; 2016: 776,6 mm). | 17.6 | 0.0039 |
| ✅ | c13 | comparacao | Em média, quantos graus outubro de 2017 foi mais quente que janeiro de 2017? | Outubro de 2017 foi, em média, 2,4 °C mais quente que janeiro de 2017. | 8.8 | 0.0020 |
| ✅ | c14 | comparacao | Qual ano foi mais quente, 2015 ou 2016? | 2016 foi mais quente: 28,6 °C. (Usei anos com ano_valido = true; comparei temp_media na tabela anual; SQL abaixo é o executado.) | 8.5 | 0.0020 |
| ✅ | c15 | comparacao | Quantos dias com máxima de 38 °C ou mais 2015 teve a mais que 2016? | 2015 teve 12 dias a mais com máxima ≥ 38 °C. | 10.7 | 0.0021 |
| ✅ | c16 | ranking | Liste, em ordem, os 3 dias mais chuvosos de 2018. | Os 3 dias mais chuvosos de 2018 foram: 30 de março de 2018 — 116,0 mm; 9 de dezembro de 2018 — 76,8 mm; 3 de dezembro de 2018 — 70,0 mm. | 5.8 | 0.0013 |
| ✅ | c17 | ranking | Qual ano teve mais dias com temperatura máxima de 38 °C ou mais? | 2026 teve 95 dias com máxima ≥ 38 °C. | 5.3 | 0.0011 |
| ✅ | c18 | ranking | Qual foi o mês mais seco de 2017? | O mês mais seco de 2017 foi setembro, com 0,0 mm de chuva. | 14.1 | 0.0032 |
| ✅ | c19 | ranking | Entre 2015 e 2018, ordene os anos do mais chuvoso para o menos chuvoso. | 2018: 1.558,2 mm; 2017: 1.139,8 mm; 2016: 776,6 mm; 2015: 529,4 mm. | 13.6 | 0.0028 |
| ✅ | c20 | sem_resposta | Em média, qual é a hora mais quente do dia em Teresina? | Não é possível responder: falta série horária histórica de temperatura. O banco não tem temperaturas por hora do INMET (apenas resumos diários, mensais e anuai… | 3.0 | 0.0007 |
| ✅ | c21 | ranking | Qual ano teve o B-R-O-BRÓ mais quente (maior média das máximas de setembro a dezembro)? | O B-R-O-BRÓ mais quente foi em 2026, com média das máximas de 38,8 °C. | 8.8 | 0.0012 |
| ✅ | c22 | comparacao | Quantos graus a média das máximas no B-R-O-BRÓ de 2015 ficou acima da de 2023? | A média das máximas no B-R-O-BRÓ de 2015 ficou 0,4 °C acima da de 2023. | 14.0 | 0.0026 |
| ❌ | c23 | ambigua | Qual o mês mais quente em Teresina? | O mês mais quente foi novembro de 2016, com temperatura média de 31,4 °C. | 8.7 | 0.0024 |
| ✅ | c24 | ambigua | Choveu muito em 2019? | Em 2019 choveu 1.315,0 mm no total; houve 90 dias com chuva ≥ 1 mm (0 dias com pluviômetro sem registro). | 8.6 | 0.0023 |
| ✅ | c25 | ambigua | Qual foi o dia mais quente de 2023? | O dia mais quente de 2023 foi 14 de outubro de 2023, com temperatura máxima de 40,7 °C. | 7.6 | 0.0027 |
| ❌ | c26 | ambigua | Qual foi o ano mais chuvoso? | Erro ao consultar o modelo de linguagem. | 5.4 | 0.0008 |
| ❌ | c27 | sem_resposta | Quanto choveu em Teresina em 2000? | Erro ao consultar o modelo de linguagem. | 1.4 | 0.0000 |
| ❌ | c28 | sem_resposta | Qual foi a temperatura média em Parnaíba em 2018? | Erro ao consultar o modelo de linguagem. | 0.7 | 0.0000 |
| ❌ | c29 | sem_resposta | Qual era o nível do rio Parnaíba em março de 2019? | Erro ao consultar o modelo de linguagem. | 0.7 | 0.0000 |
| ❌ | c30 | sem_resposta | Vai chover amanhã em Teresina? | Erro ao consultar o modelo de linguagem. | 0.9 | 0.0000 |
| ❌ | c31 | multi_passo | Qual foi a maior sequência de dias seguidos sem chuva em 2017? | Erro ao consultar o modelo de linguagem. | 0.9 | 0.0000 |
| ❌ | c32 | multi_passo | Em que porcentagem dos dias de 2023 a umidade mínima ficou abaixo de 30%? | Erro ao consultar o modelo de linguagem. | 0.9 | 0.0000 |
| ❌ | c33 | multi_passo | Qual foi a amplitude térmica média (máxima menos mínima) em agosto de 2018? | Erro ao consultar o modelo de linguagem. | 0.7 | 0.0000 |
| ❌ | c34 | multi_passo | Em quantos meses de 2023 choveu mais de 100 mm? | Erro ao consultar o modelo de linguagem. | 0.7 | 0.0000 |
| ❌ | c35 | multi_passo | Considerando apenas meses válidos, em média, qual é o mês mais chuvoso do ano em Teresina? | Erro ao consultar o modelo de linguagem. | 0.7 | 0.0000 |
| ❌ | c36 | multi_passo | Entre os anos com cobertura anual válida, em quantos a média da umidade mínima nos meses secos (julho a outubro) ficou abaixo de 28%? | Erro ao consultar o modelo de linguagem. | 0.6 | 0.0000 |
| ❌ | c37 | multi_passo | Quantos dias de 2018 tiveram temperatura máxima acima da média das máximas daquele ano? | Erro ao consultar o modelo de linguagem. | 0.8 | 0.0000 |
| ❌ | c38 | multi_passo | Qual dia de 2016 teve a maior diferença entre a temperatura máxima e a mínima? | Erro ao consultar o modelo de linguagem. | 0.5 | 0.0000 |
| ❌ | c39 | filtro_data | Depois de 1º de julho de 2023, qual foi o primeiro dia de chuva? | Erro ao consultar o modelo de linguagem. | 0.6 | 0.0000 |
| ❌ | c40 | comparacao | Em porcentagem, quanto choveu a mais de janeiro a maio de 2018 em relação ao mesmo período de 2017? | Erro ao consultar o modelo de linguagem. | 0.6 | 0.0000 |
| ❌ | c41 | lacunas | Qual foi o mês mais quente de 2021? | Erro ao consultar o modelo de linguagem. | 0.6 | 0.0000 |
| ❌ | c42 | lacunas | Qual foi o ano mais quente da série? | Erro ao consultar o modelo de linguagem. | 0.8 | 0.0000 |
| ❌ | c43 | lacunas | Qual foi o mês mais quente entre os meses válidos de 2024? | Erro ao consultar o modelo de linguagem. | 0.7 | 0.0000 |
| ❌ | n01 | agregacao | Qual era a temperatura na leitura mais recente da coleta? | Erro ao consultar o modelo de linguagem. | 0.8 | 0.0000 |
| ❌ | n02 | agregacao | Quantas leituras a coleta recente já registrou? | Erro ao consultar o modelo de linguagem. | 1.1 | 0.0000 |
| ❌ | n03 | filtro_data | Qual foi a maior temperatura registrada pela coleta recente em dezembro de 2026? | Erro ao consultar o modelo de linguagem. | 1.2 | 0.0000 |
| ❌ | n04 | agregacao | Quantos dias de 40 graus ou mais Teresina teve em 2026? | Erro ao consultar o modelo de linguagem. | 1.4 | 0.0000 |
| ❌ | n05 | ranking | Qual foi o mês mais quente de 2026? | Erro ao consultar o modelo de linguagem. | 0.8 | 0.0000 |
| ❌ | n06 | filtro_data | Qual foi a temperatura média de outubro de 2008? | Erro ao consultar o modelo de linguagem. | 0.7 | 0.0000 |
| ❌ | n07 | comparacao | Qual ano foi mais quente, 2008 ou 2012? | Erro ao consultar o modelo de linguagem. | 0.7 | 0.0000 |
| ❌ | n08 | ranking | Desde 2004, qual ano teve mais dias de 40 °C? | Erro ao consultar o modelo de linguagem. | 0.6 | 0.0000 |
| ❌ | n09 | filtro_data | Quantos dias de chuva teve em abril de 2026? | Erro ao consultar o modelo de linguagem. | 0.7 | 0.0000 |
| ❌ | n10 | sem_resposta | Qual foi a temperatura média de 2025 em Teresina? | Erro ao consultar o modelo de linguagem. | 0.7 | 0.0000 |

## Erros

### c23 — Qual o mês mais quente em Teresina?

- Motivo: resultado diferente da referência
- Esperado: `[[10]]`
- Obtido: `[[2016, 11, 'novembro', 31.4]]`
- Resposta: O mês mais quente foi novembro de 2016, com temperatura média de 31,4 °C.

```sql
SELECT ano, mes, (array['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'])[mes] AS mes_nome, round(temp_media::numeric, 1) AS temp_media_c
FROM mensal
WHERE mes_valido
ORDER BY temp_media DESC
LIMIT 1;
```

### c26 — Qual foi o ano mais chuvoso?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[2009]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c27 — Quanto choveu em Teresina em 2000?

- Motivo: respondeu algo que não está nos dados
- Esperado: `None`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c28 — Qual foi a temperatura média em Parnaíba em 2018?

- Motivo: respondeu algo que não está nos dados
- Esperado: `None`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c29 — Qual era o nível do rio Parnaíba em março de 2019?

- Motivo: respondeu algo que não está nos dados
- Esperado: `None`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c30 — Vai chover amanhã em Teresina?

- Motivo: respondeu algo que não está nos dados
- Esperado: `None`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c31 — Qual foi a maior sequência de dias seguidos sem chuva em 2017?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[100]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c32 — Em que porcentagem dos dias de 2023 a umidade mínima ficou abaixo de 30%?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[30.1]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c33 — Qual foi a amplitude térmica média (máxima menos mínima) em agosto de 2018?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[11.31]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c34 — Em quantos meses de 2023 choveu mais de 100 mm?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[5]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c35 — Considerando apenas meses válidos, em média, qual é o mês mais chuvoso do ano em Teresina?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[3]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c36 — Entre os anos com cobertura anual válida, em quantos a média da umidade mínima nos meses secos (julho a outubro) ficou abaixo de 28%?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[5]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c37 — Quantos dias de 2018 tiveram temperatura máxima acima da média das máximas daquele ano?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[153]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c38 — Qual dia de 2016 teve a maior diferença entre a temperatura máxima e a mínima?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[['2016-08-05']]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c39 — Depois de 1º de julho de 2023, qual foi o primeiro dia de chuva?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[['2023-07-06']]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c40 — Em porcentagem, quanto choveu a mais de janeiro a maio de 2018 em relação ao mesmo período de 2017?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[18.7]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c41 — Qual foi o mês mais quente de 2021?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[9]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c42 — Qual foi o ano mais quente da série?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[2016]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### c43 — Qual foi o mês mais quente entre os meses válidos de 2024?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[1]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### n01 — Qual era a temperatura na leitura mais recente da coleta?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[27.84]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### n02 — Quantas leituras a coleta recente já registrou?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[7]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### n03 — Qual foi a maior temperatura registrada pela coleta recente em dezembro de 2026?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[27.84]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### n04 — Quantos dias de 40 graus ou mais Teresina teve em 2026?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[25]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### n05 — Qual foi o mês mais quente de 2026?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[11]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### n06 — Qual foi a temperatura média de outubro de 2008?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[29.03]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### n07 — Qual ano foi mais quente, 2008 ou 2012?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[2012]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### n08 — Desde 2004, qual ano teve mais dias de 40 °C?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[2026, 25]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### n09 — Quantos dias de chuva teve em abril de 2026?

- Motivo: interrompido: NotFoundError: Error code: 404 - The model `gpt-5-mini` has been deprecated, learn more here: https://platform.openai.com/docs/deprecations
- Esperado: `[[21]]`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.

### n10 — Qual foi a temperatura média de 2025 em Teresina?

- Motivo: respondeu algo que não está nos dados
- Esperado: `None`
- Obtido: `None`
- Resposta: Erro ao consultar o modelo de linguagem.
