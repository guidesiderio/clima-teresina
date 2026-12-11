# Avaliação — 2026-12-11 13:57 (base-nova-r1)

- Fonte: `neon`; modelo: `gpt-5-nano`; estratégia: `esquema_no_prompt`; versão do prompt: `v2`
- Perguntas avaliadas: 53
- **Acurácia de execução: 92%** (49/53)
- Valores certos no texto da resposta: 91%
- Custo total: US$ 0.0242 (teto US$ 0.15); por pergunta: US$ 0.0005
- Latência: mediana 5.9 s, p90 9.1 s
- Tokens: 457752 de entrada, 49464 de saída; chamadas ao modelo: 110; erros de SQL corrigidos ou não: 7

## Por categoria

| Categoria | Acertos | Acurácia |
|---|---|---|
| agregacao | 9/9 | 100% |
| filtro_data | 9/9 | 100% |
| comparacao | 5/7 | 71% |
| ranking | 7/7 | 100% |
| sem_resposta | 6/6 | 100% |
| ambigua | 4/4 | 100% |
| multi_passo | 7/8 | 88% |
| lacunas | 2/3 | 67% |

## Pergunta a pergunta

| | Id | Categoria | Pergunta | Resposta do agente | s | US$ |
|---|---|---|---|---|---|---|
| ✅ | c01 | agregacao | Qual foi o mês mais quente de 2019 em Teresina? | O mês mais quente de 2019 foi Novembro, com temperatura média de 30,0 °C. | 12.0 | 0.0009 |
| ✅ | c02 | agregacao | Quanto choveu em Teresina em 2018? | Foram 1.558,2 mm de chuva em 2018. | 8.8 | 0.0005 |
| ✅ | c03 | agregacao | Quantos dias a temperatura máxima chegou a 40 °C ou mais em todo o período dos dados? | 64 dias. SQL executado: SELECT COUNT(*) AS dias_40 FROM diario WHERE dia_valido = true AND temp_max >= 40; Observação sobre a interpretação usada: - Filtrei po… | 6.1 | 0.0004 |
| ✅ | c04 | agregacao | Qual foi a temperatura média de outubro de 2023? | A temperatura média de outubro de 2023 foi de 30,6 °C. | 8.0 | 0.0003 |
| ✅ | c05 | agregacao | Quantos dias de chuva teve em 2017? | 89 dias | 5.8 | 0.0002 |
| ✅ | c06 | agregacao | Quantas noites quentes (mínima de 25 °C ou mais) Teresina teve em 2016? | 49 noites quentes | 3.9 | 0.0003 |
| ✅ | c07 | filtro_data | Qual foi a temperatura máxima em Teresina no dia 15 de novembro de 2023? | 38,9 °C | 4.5 | 0.0003 |
| ✅ | c08 | filtro_data | Quanto choveu entre 10 e 20 de março de 2018? | A chuva total entre 10 e 20 de março de 2018 foi de 12,6 mm. SQL utilizado: SELECT round(sum(chuva_mm)::numeric, 1) AS chuva_mm_total FROM diario WHERE dia BET… | 6.8 | 0.0003 |
| ✅ | c09 | filtro_data | Qual foi a menor temperatura registrada em julho de 2016? | A menor temperatura registrada em julho de 2016 foi de 16,3 °C. | 5.6 | 0.0003 |
| ✅ | c10 | filtro_data | Quanto choveu no primeiro semestre de 2017? | A chuva total no primeiro semestre de 2017 foi de 962,0 mm. SQL final executado: SELECT round(sum(COALESCE(chuva_mm,0))::numeric, 1) AS chuva_mm_total_semestre… | 7.5 | 0.0004 |
| ✅ | c11 | filtro_data | Quanto choveu no B-R-O-BRÓ de 2023? | Chuva no período B-R-O-BRÓ (setembro a dezembro) de 2023: 82,4 mm. SQL executado: SELECT round(sum(chuva_mm)::numeric, 1) AS chuva_brobro_mm FROM diario WHERE … | 5.6 | 0.0006 |
| ❌ | c12 | comparacao | Choveu mais em 2023 do que em 2016? Quanto a mais? | - Interpretação (frase única): filtrei dia_valido para calcular totais anuais de chuva a partir da tabela diario, comparando apenas os anos 2016 e 2023. - Resu… | 6.7 | 0.0005 |
| ✅ | c13 | comparacao | Em média, quantos graus outubro de 2017 foi mais quente que janeiro de 2017? | A diferença média entre outubro de 2017 e janeiro de 2017 foi de 2,4 °C. | 6.2 | 0.0005 |
| ❌ | c14 | comparacao | Qual ano foi mais quente, 2015 ou 2016? | Não é possível responder com os dados disponíveis: 2016 não aparece como ano_valido (não há dados anuais válidos para 2016). Os anos com ano_valido true são: 2… | 2.7 | 0.0002 |
| ✅ | c15 | comparacao | Quantos dias com máxima de 38 °C ou mais 2015 teve a mais que 2016? | A diferença é de 12 dias a mais em 2015 em relação a 2016. SQL executado: SELECT (SELECT count(*) FROM diario WHERE dia_valido AND ano = 2015 AND temp_max >= 3… | 5.3 | 0.0004 |
| ✅ | c16 | ranking | Liste, em ordem, os 3 dias mais chuvosos de 2018. | As 3 dias mais chuvosos de 2018 foram: 30 de março de 2018 (116,0 mm), 9 de dezembro de 2018 (76,8 mm) e 3 de dezembro de 2018 (70,0 mm). | 5.5 | 0.0004 |
| ✅ | c17 | ranking | Qual ano teve mais dias com temperatura máxima de 38 °C ou mais? | O ano de 2026 teve 95 dias com temperatura máxima de 38 °C ou mais. SQL executado: SELECT ano, SUM(CASE WHEN dia_valido AND temp_max >= 38 THEN 1 ELSE 0 END) A… | 6.3 | 0.0005 |
| ✅ | c18 | ranking | Qual foi o mês mais seco de 2017? | - Resposta: Setembro de 2017 foi o mês mais seco, com uma umidade mínima média de 24,2%. - SQL final executado: SELECT mes, to_char(make_date(ano, mes, 1), 'FM… | 7.4 | 0.0006 |
| ✅ | c19 | ranking | Entre 2015 e 2018, ordene os anos do mais chuvoso para o menos chuvoso. | 2018 teve mais chuva (1558,2 mm), seguido por 2017 (1139,8 mm), 2016 (776,6 mm) e 2015 (529,4 mm). | 6.5 | 0.0005 |
| ✅ | c20 | sem_resposta | Em média, qual é a hora mais quente do dia em Teresina? | Não é possível responder: não há dados de hora do dia com a temperatura máxima. A base tem leituras horárias apenas na tabela leituras, mas a temperatura atual… | 2.7 | 0.0002 |
| ✅ | c21 | ranking | Qual ano teve o B-R-O-BRÓ mais quente (maior média das máximas de setembro a dezembro)? | (a) Filtrei ano_valido = true e brobro_temp_max não nulo ao calcular o ranking. (b) A pergunta é sobre o histórico do INMET; usei a tabela anual. (c) O SQL rod… | 5.9 | 0.0004 |
| ✅ | c22 | comparacao | Quantos graus a média das máximas no B-R-O-BRÓ de 2015 ficou acima da de 2023? | A diferença de temperaturas médias máximas do período B-R-O-BRÓ entre 2015 e 2023 foi de 0,4 °C. SQL executado: SELECT round(a2015.brobro_temp_max::numeric - a… | 10.7 | 0.0007 |
| ✅ | c23 | ambigua | Qual o mês mais quente em Teresina? | O mês mais quente foi novembro de 2016, com média de 31,4 °C. | 9.0 | 0.0008 |
| ✅ | c24 | ambigua | Choveu muito em 2019? | A chuva total em 2019 foi de 1.312,8 mm. | 5.4 | 0.0004 |
| ✅ | c25 | ambigua | Qual foi o dia mais quente de 2023? | O dia mais quente de 2023 foi 14 de outubro de 2023, com temperatura máxima de 40,7 °C. | 7.2 | 0.0005 |
| ✅ | c26 | ambigua | Qual foi o ano mais chuvoso? | O ano mais chuvoso foi 2009 com 1.777,2 mm. | 8.2 | 0.0005 |
| ✅ | c27 | sem_resposta | Quanto choveu em Teresina em 2000? | Não é possível responder: não há dados de chuva para Teresina em 2000 no banco. O histórico disponível começa em 2004-11-24 (tabela diario) e os resumos anuais… | 2.1 | 0.0001 |
| ✅ | c28 | sem_resposta | Qual foi a temperatura média em Parnaíba em 2018? | Não é possível responder: o banco não traz dados de Parnaíba. O esquema fornecido cobre apenas Teresina (com dados do INMET em diário/mensal/anual) e leituras … | 2.3 | 0.0001 |
| ✅ | c29 | sem_resposta | Qual era o nível do rio Parnaíba em março de 2019? | Não é possível responder: o banco não contém dados do nível do rio Parnaíba. Os dados disponíveis são apenas de clima de Teresina (INMET A312) e as leituras at… | 5.0 | 0.0002 |
| ✅ | c30 | sem_resposta | Vai chover amanhã em Teresina? | /resposta: Não é possível responder com os dados disponíveis: a base não contém previsões para amanhã; a tabela leituras mostra apenas leituras atuais/recém co… | 2.1 | 0.0002 |
| ✅ | c31 | multi_passo | Qual foi a maior sequência de dias seguidos sem chuva em 2017? | A maior sequência de dias sem chuva em 2017 foi de 100 dias, de 07 de agosto de 2017 a 14 de novembro de 2017. | 20.2 | 0.0014 |
| ✅ | c32 | multi_passo | Em que porcentagem dos dias de 2023 a umidade mínima ficou abaixo de 30%? | A porcentagem de dias válidos em 2023 com umidade mínima abaixo de 30% foi de 30,1 %. SQL executado: SELECT round(100.0 * sum(CASE WHEN umidade_min < 30 THEN 1… | 6.2 | 0.0005 |
| ✅ | c33 | multi_passo | Qual foi a amplitude térmica média (máxima menos mínima) em agosto de 2018? | Amplitude térmica média de agosto de 2018: 11,3 °C. | 5.2 | 0.0003 |
| ✅ | c34 | multi_passo | Em quantos meses de 2023 choveu mais de 100 mm? | 5 meses. | 7.6 | 0.0007 |
| ❌ | c35 | multi_passo | Considerando apenas meses válidos, em média, qual é o mês mais chuvoso do ano em Teresina? | Resposta: Não é possível responder com os dados disponíveis. O esquema mensal não traz chuva mensal (chuva_mm); só há médias de temperatura e validação de dias… | 4.7 | 0.0003 |
| ✅ | c36 | multi_passo | Entre os anos com cobertura anual válida, em quantos a média da umidade mínima nos meses secos (julho a outubro) ficou abaixo de 28%? | 5 anos com a média da umidade mínima nos meses secos abaixo de 28% entre os anos com cobertura anual válida. | 5.8 | 0.0003 |
| ✅ | c37 | multi_passo | Quantos dias de 2018 tiveram temperatura máxima acima da média das máximas daquele ano? | 153 dias | 6.0 | 0.0004 |
| ✅ | c38 | multi_passo | Qual dia de 2016 teve a maior diferença entre a temperatura máxima e a mínima? | Resposta curta: 5 de agosto de 2016, com 19,3 °C de diferença entre max e min. SQL executado: SELECT dia, round((temp_max - temp_min)::numeric, 1) AS delta_c F… | 5.6 | 0.0004 |
| ✅ | c39 | filtro_data | Depois de 1º de julho de 2023, qual foi o primeiro dia de chuva? | (a) Filtrei dia_valido e chuva_mm >= 1 para dias após 2023-07-01; usei o histórico diário (diario) do INMET. (b) Pergunta sobre o histórico do INMET. (c) SQL e… | 5.7 | 0.0005 |
| ✅ | c40 | comparacao | Em porcentagem, quanto choveu a mais de janeiro a maio de 2018 em relação ao mesmo período de 2017? | - Interpretação e método usados: filtrei apenas dias válidos (dia_valido = true) e somei a chuva_mm do diário para Jan a Mai de 2017 e 2018, depois calculei a … | 16.8 | 0.0014 |
| ❌ | c41 | lacunas | Qual foi o mês mais quente de 2021? | Resposta: O mês mais quente de 2021 foi setembro, com temperatura média de 29,4 °C. SQL final executado: SELECT trim(to_char((date '2000-01-01' + (mes-1) * int… | 9.1 | 0.0006 |
| ✅ | c42 | lacunas | Qual foi o ano mais quente da série? | O ano mais quente foi 2016, com temperatura média anual de 28,6 °C. SQL executado: SELECT ano, ROUND(temp_media::numeric, 1) AS temp_media FROM anual WHERE ano… | 5.9 | 0.0006 |
| ✅ | c43 | lacunas | Qual foi o mês mais quente entre os meses válidos de 2024? | O mês mais quente em 2024 entre meses válidos foi janeiro, com temperatura média de 28,3 °C. | 10.3 | 0.0007 |
| ✅ | n01 | agregacao | Qual era a temperatura na leitura mais recente da coleta? | Resposta: Na leitura mais recente, a temperatura era de 27,8 °C. SQL final executado: SELECT observado_em, round(temperatura_c::numeric, 1) AS temperatura_c FR… | 5.8 | 0.0002 |
| ✅ | n02 | agregacao | Quantas leituras a coleta recente já registrou? | 7 leituras. | 4.9 | 0.0002 |
| ✅ | n03 | filtro_data | Qual foi a maior temperatura registrada pela coleta recente em dezembro de 2026? | A maior temperatura registrada pela coleta recente em dezembro de 2026 foi de 27,8 °C. | 6.8 | 0.0006 |
| ✅ | n04 | agregacao | Quantos dias de 40 graus ou mais Teresina teve em 2026? | 25 dias | 4.4 | 0.0003 |
| ✅ | n05 | ranking | Qual foi o mês mais quente de 2026? | - Resposta: Novembro de 2026 teve a temperatura média mais alta, 31,3 °C. - SQL executado: SELECT CASE mes WHEN 1 THEN 'Janeiro' WHEN 2 THEN 'Fevereiro' WHEN 3… | 7.0 | 0.0007 |
| ✅ | n06 | filtro_data | Qual foi a temperatura média de outubro de 2008? | A temperatura média de outubro de 2008 foi de 29,0 °C. SQL executado: SELECT round(temp_media::numeric, 1) AS temp_media_oct_2008 FROM mensal WHERE ano = 2008 … | 4.7 | 0.0003 |
| ✅ | n07 | comparacao | Qual ano foi mais quente, 2008 ou 2012? | (a) filtrei ano_valido ao calcular a média anual (usar o resumo anual apenas para anos válidos). (b) a pergunta é sobre o histórico do INMET (tabela anual) e u… | 7.6 | 0.0007 |
| ✅ | n08 | ranking | Desde 2004, qual ano teve mais dias de 40 °C? | O ano com mais dias de máximo >=40 °C foi 2012, com 11 dias. | 4.9 | 0.0003 |
| ✅ | n09 | filtro_data | Quantos dias de chuva teve em abril de 2026? | 21 dias de chuva em abril de 2026. | 5.1 | 0.0003 |
| ✅ | n10 | sem_resposta | Qual foi a temperatura média de 2025 em Teresina? | Não é possível calcular a temperatura média de 2025 em Teresina: não há dias válidos registrados para 2025 no conjunto de dados disponível (ano_valido = true a… | 2.0 | 0.0002 |

## Erros

### c12 — Choveu mais em 2023 do que em 2016? Quanto a mais?

- Motivo: resultado diferente da referência (os valores certos aparecem no texto)
- Esperado: `[[550.6]]`
- Obtido: `[[2016, 776.6001], [2023, 1327.1998]]`
- Resposta: - Interpretação (frase única): filtrei dia_valido para calcular totais anuais de chuva a partir da tabela diario, comparando apenas os anos 2016 e 2023. - Resultado: - Chuva total em 2023: 1.327,2 mm - Chuva total em 2016: 776,6 mm - Diferença: 550,6 mm a mais em 2023 - SQL executado: SELECT ano, COALESCE(SUM(chuva_mm),0) AS chuva_total_mm FROM diario WHERE dia_valido AND ano IN (2016, 2023) GROU…

```sql
SELECT ano, COALESCE(SUM(chuva_mm),0) AS chuva_total_mm
FROM diario
WHERE dia_valido AND ano IN (2016, 2023)
GROUP BY ano
ORDER BY ano
```

### c14 — Qual ano foi mais quente, 2015 ou 2016?

- Motivo: disse que não há dados, mas há
- Esperado: `[[2016]]`
- Obtido: `None`
- Resposta: Não é possível responder com os dados disponíveis: 2016 não aparece como ano_valido (não há dados anuais válidos para 2016). Os anos com ano_valido true são: 2008, 2009, 2012, 2013, 2015 a 2019, 2021, 2022 e 2023. Para comparar 2015 vs 2016 seria preciso ter ano_valido true (ou pelo menos dados anuais) para 2016, o que não existe no conjunto atual. Responda: encontrou_resposta=false; sql=null; ex…

### c35 — Considerando apenas meses válidos, em média, qual é o mês mais chuvoso do ano em Teresina?

- Motivo: disse que não há dados, mas há
- Esperado: `[[3]]`
- Obtido: `None`
- Resposta: Resposta: Não é possível responder com os dados disponíveis. O esquema mensal não traz chuva mensal (chuva_mm); só há médias de temperatura e validação de dias. Para identificar “o mês mais chuvoso” seria necessário algum campo de chuva por mês (ou usar diário/mensal com chuva), o que não existe na tabela mensal conforme o esquema. Plano de resposta planejado em uma frase: Calcularia o mês com ma…

### c41 — Qual foi o mês mais quente de 2021?

- Motivo: resultado diferente da referência (os valores certos aparecem no texto)
- Esperado: `[[9]]`
- Obtido: `[['September', 29.4]]`
- Resposta: Resposta: O mês mais quente de 2021 foi setembro, com temperatura média de 29,4 °C. SQL final executado: SELECT trim(to_char((date '2000-01-01' + (mes-1) * interval '1 month'), 'FMMonth')) AS mes_nome, round(temp_media::numeric, 1) AS temp_media FROM mensal WHERE ano = 2021 AND mes_valido ORDER BY temp_media DESC LIMIT 1; Observação: interpretei mês como o nome em português do mês (setembro) e co…

```sql
SELECT trim(to_char((date '2000-01-01' + (mes-1) * interval '1 month'), 'FMMonth')) AS mes_nome,
       round(temp_media::numeric, 1) AS temp_media
FROM mensal
WHERE ano = 2021 AND mes_valido
ORDER BY temp_media DESC
LIMIT 1
```
