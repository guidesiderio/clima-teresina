# Avaliação — 2026-12-11 13:59 (base-nova-r2)

- Fonte: `neon`; modelo: `gpt-5-nano`; estratégia: `esquema_no_prompt`; versão do prompt: `v2`
- Perguntas avaliadas: 53
- **Acurácia de execução: 94%** (50/53)
- Valores certos no texto da resposta: 89%
- Custo total: US$ 0.0245 (teto US$ 0.13); por pergunta: US$ 0.0005
- Latência: mediana 6.7 s, p90 10.3 s
- Tokens: 464620 de entrada, 52192 de saída; chamadas ao modelo: 112; erros de SQL corrigidos ou não: 7

## Por categoria

| Categoria | Acertos | Acurácia |
|---|---|---|
| agregacao | 9/9 | 100% |
| filtro_data | 9/9 | 100% |
| comparacao | 7/7 | 100% |
| ranking | 7/7 | 100% |
| sem_resposta | 5/6 | 83% |
| ambigua | 4/4 | 100% |
| multi_passo | 7/8 | 88% |
| lacunas | 2/3 | 67% |

## Pergunta a pergunta

| | Id | Categoria | Pergunta | Resposta do agente | s | US$ |
|---|---|---|---|---|---|---|
| ✅ | c01 | agregacao | Qual foi o mês mais quente de 2019 em Teresina? | O mês mais quente de 2019 foi novembro (11) com temperatura média de 30,0 °C. SQL final executado: SELECT mes, CASE mes WHEN 1 THEN 'janeiro' WHEN 2 THEN 'feve… | 9.7 | 0.0006 |
| ✅ | c02 | agregacao | Quanto choveu em Teresina em 2018? | 1.558,2 mm | 7.8 | 0.0006 |
| ✅ | c03 | agregacao | Quantos dias a temperatura máxima chegou a 40 °C ou mais em todo o período dos dados? | 64 dias. | 4.1 | 0.0002 |
| ✅ | c04 | agregacao | Qual foi a temperatura média de outubro de 2023? | Resposta: 30,6 °C. SQL executado: SELECT round(temp_media::numeric, 1) AS temp_media FROM mensal WHERE ano = 2023 AND mes = 10 AND mes_valido; Observação sobre… | 5.9 | 0.0003 |
| ✅ | c05 | agregacao | Quantos dias de chuva teve em 2017? | 89 dias. SQL executado: SELECT count(*) AS dias_chuva FROM diario WHERE ano = 2017 AND dia_valido AND chuva_mm >= 1; Observação: utilizei a tabela diaria (hist… | 4.7 | 0.0003 |
| ✅ | c06 | agregacao | Quantas noites quentes (mínima de 25 °C ou mais) Teresina teve em 2016? | Planejamento: Vou buscar a contagem de noites quentes no ano de 2016 na tabela anual (INMET) que registra noites iguais ou superiores a 25 °C. SQL executado: S… | 4.5 | 0.0003 |
| ✅ | c07 | filtro_data | Qual foi a temperatura máxima em Teresina no dia 15 de novembro de 2023? | 38,9 °C | 4.5 | 0.0002 |
| ✅ | c08 | filtro_data | Quanto choveu entre 10 e 20 de março de 2018? | Entre 10 e 20 de março de 2018 choveu 12,60 mm. | 4.7 | 0.0004 |
| ✅ | c09 | filtro_data | Qual foi a menor temperatura registrada em julho de 2016? | A menor temperatura registrada em julho de 2016 foi de 16,3 °C. | 4.2 | 0.0003 |
| ✅ | c10 | filtro_data | Quanto choveu no primeiro semestre de 2017? | 962,0 mm | 6.9 | 0.0004 |
| ✅ | c11 | filtro_data | Quanto choveu no B-R-O-BRÓ de 2023? | A chuva total no período B-R-O-BRÓ (setembro a dezembro) de 2023 foi de 82,4 mm. SQL final executado: SELECT COALESCE(SUM(chuva_mm), 0) AS chuva_total_mm FROM … | 6.4 | 0.0005 |
| ✅ | c12 | comparacao | Choveu mais em 2023 do que em 2016? Quanto a mais? | Resposta: Em 2023 choveu 550,6 mm a mais do que em 2016. SQL executado: SELECT (chuva_2023_mm - chuva_2016_mm) AS differenca_mm FROM ( SELECT (SELECT COALESCE(… | 8.5 | 0.0007 |
| ✅ | c13 | comparacao | Em média, quantos graus outubro de 2017 foi mais quente que janeiro de 2017? | Resposta: Outubro de 2017 foi 2,4 °C mais quente que janeiro de 2017. SQL executado: SELECT round(( (SELECT temp_media FROM mensal WHERE ano = 2017 AND mes = 1… | 9.9 | 0.0006 |
| ✅ | c14 | comparacao | Qual ano foi mais quente, 2015 ou 2016? | O ano mais quente entre 2015 e 2016 foi 2016, com temperatura média anual de 28,6 °C. | 10.3 | 0.0005 |
| ✅ | c15 | comparacao | Quantos dias com máxima de 38 °C ou mais 2015 teve a mais que 2016? | A diferença de dias entre 2015 e 2016 com máxima >= 38°C é de 12 dias. | 6.8 | 0.0006 |
| ✅ | c16 | ranking | Liste, em ordem, os 3 dias mais chuvosos de 2018. | - SQL executado: SELECT dia, chuva_mm FROM diario WHERE ano = 2018 AND dia_valido AND chuva_mm IS NOT NULL ORDER BY chuva_mm DESC, dia ASC LIMIT 3 - Resposta: … | 7.8 | 0.0004 |
| ✅ | c17 | ranking | Qual ano teve mais dias com temperatura máxima de 38 °C ou mais? | (a) Filtrei dia_valido e usei temp_max >= 38, agrupando por ano para contar dias válidos; (b) usei o histórico do INMET, na tabela diaria; (c) o SQL executado … | 4.8 | 0.0003 |
| ✅ | c18 | ranking | Qual foi o mês mais seco de 2017? | (a) Filtrei mes_valido = true para calcular a média/ranking (uso de dados válidos de mês). (b) A pergunta refere-se ao histórico do INMET, uso a tabela mensal.… | 6.7 | 0.0006 |
| ✅ | c19 | ranking | Entre 2015 e 2018, ordene os anos do mais chuvoso para o menos chuvoso. | Resposta: 2018, 2017, 2016, 2015 (do mais chuvoso para o menos chuvoso). SQL final executado: SELECT ano, SUM(COALESCE(chuva_mm,0)) AS chuva_total_mm FROM diar… | 5.7 | 0.0005 |
| ❌ | c20 | sem_resposta | Em média, qual é a hora mais quente do dia em Teresina? | A hora média da hora mais quente do dia em Teresina é 10 h. SQL (executado exatamente): WITH dia_hora AS ( SELECT date(observado_em) AS dia, date_part('hour', … | 8.0 | 0.0007 |
| ✅ | c21 | ranking | Qual ano teve o B-R-O-BRÓ mais quente (maior média das máximas de setembro a dezembro)? | Resposta: O ano com BROBRO mais quente foi 2015, com 38,4 °C (média das máximas de setembro a dezembro). SQL final executado: SELECT ano, round(brobro_temp_max… | 5.6 | 0.0005 |
| ✅ | c22 | comparacao | Quantos graus a média das máximas no B-R-O-BRÓ de 2015 ficou acima da de 2023? | A média das máximas de BR-O-BRÓ em 2015 ficou 0,4 °C acima de 2023. SQL executado: SELECT round((max(case when ano = 2015 then brobro_temp_max end) - max(case … | 6.3 | 0.0005 |
| ✅ | c23 | ambigua | Qual o mês mais quente em Teresina? | O mês mais quente foi novembro de 2016, com temperatura média de 31,4 °C. | 8.4 | 0.0006 |
| ✅ | c24 | ambigua | Choveu muito em 2019? | Em 2019 choveu 1.312,8 mm. | 7.2 | 0.0005 |
| ✅ | c25 | ambigua | Qual foi o dia mais quente de 2023? | (a) Filtrei apenas dias válidos (dia_valido) e considerei o ano de 2023. (b) Usei o histórico do INMET (tabela diario), não a leitura atual. (c) SQL exatamente… | 4.7 | 0.0003 |
| ✅ | c26 | ambigua | Qual foi o ano mais chuvoso? | Resumo: usei o diário do INMET, filtrando apenas dias válidos, para somar chuva_mm por ano e descobrir o maior total. SQL executado: SELECT ano, COALESCE(SUM(c… | 9.2 | 0.0007 |
| ✅ | c27 | sem_resposta | Quanto choveu em Teresina em 2000? | Não é possível responder: o dataset disponível não contém o ano 2000 (descrito no INMET/diario). Os dados começam em 2004-11-24. | 2.7 | 0.0001 |
| ✅ | c28 | sem_resposta | Qual foi a temperatura média em Parnaíba em 2018? | Não é possível responder: o banco não possui dados de Parnaíba. O esquema disponível contém apenas Teresina (com dados de A312 INMET e leituras OpenWeatherMap)… | 2.1 | 0.0002 |
| ✅ | c29 | sem_resposta | Qual era o nível do rio Parnaíba em março de 2019? | Não é possível responder: o banco não possui dados sobre o nível do rio Parnaíba; o esquema disponível trata apenas de clima de Teresina (diário, mensal, anual… | 2.5 | 0.0002 |
| ✅ | c30 | sem_resposta | Vai chover amanhã em Teresina? | Não é possível dizer se vai chover amanhã com os dados disponíveis. o banco contém apenas dados históricos (diario/mensal/anual) e leituras atuais; não há prev… | 2.0 | 0.0002 |
| ✅ | c31 | multi_passo | Qual foi a maior sequência de dias seguidos sem chuva em 2017? | A maior sequência de dias sem chuva em 2017 teve 100 dias, de 7 de agosto de 2017 a 14 de novembro de 2017. | 10.3 | 0.0010 |
| ✅ | c32 | multi_passo | Em que porcentagem dos dias de 2023 a umidade mínima ficou abaixo de 30%? | A porcentagem de dias válidos em 2023 com umidade mínima < 30% foi de 30,1%. | 7.8 | 0.0006 |
| ✅ | c33 | multi_passo | Qual foi a amplitude térmica média (máxima menos mínima) em agosto de 2018? | Resposta: A amplitude térmica média de agosto de 2018 foi de 11,3 °C. SQL final (executado): SELECT round((temp_max_media - temp_min_media)::numeric, 1) AS amp… | 6.7 | 0.0004 |
| ✅ | c34 | multi_passo | Em quantos meses de 2023 choveu mais de 100 mm? | (a) Filtrei dia_valido para calcular as somas mensais; não considerei meses com dados não validados. (b) A pergunta usa o histórico do INMET (diario) para 2023… | 6.7 | 0.0005 |
| ❌ | c35 | multi_passo | Considerando apenas meses válidos, em média, qual é o mês mais chuvoso do ano em Teresina? | Não é possível responder com os dados disponíveis. Não há uma coluna de chuva por mês no nível mensal; para identificar o mês mais chuvoso em média seria preci… | 7.0 | 0.0003 |
| ✅ | c36 | multi_passo | Entre os anos com cobertura anual válida, em quantos a média da umidade mínima nos meses secos (julho a outubro) ficou abaixo de 28%? | 5 anos. | 14.9 | 0.0005 |
| ✅ | c37 | multi_passo | Quantos dias de 2018 tiveram temperatura máxima acima da média das máximas daquele ano? | 153 dias | 11.5 | 0.0004 |
| ✅ | c38 | multi_passo | Qual dia de 2016 teve a maior diferença entre a temperatura máxima e a mínima? | O dia de 2016 com maior diferença entre temperatura máxima e mínima foi 5 de agosto de 2016, com uma diferença de 19,3 °C. SQL executado: SELECT dia, round((te… | 10.9 | 0.0004 |
| ✅ | c39 | filtro_data | Depois de 1º de julho de 2023, qual foi o primeiro dia de chuva? | Resposta: O primeiro dia de chuva após 1º de julho de 2023 foi 6 de julho de 2023, com chuva de 1,8 mm. SQL final executado: SELECT dia, chuva_mm FROM diario W… | 10.3 | 0.0005 |
| ✅ | c40 | comparacao | Em porcentagem, quanto choveu a mais de janeiro a maio de 2018 em relação ao mesmo período de 2017? | (a) Filtrei dias válidos (dia_valido = true) ao somar chuva_mm de janeiro a maio. (b) Usei o histórico do INMET disponível na tabela diario. (c) O SQL abaixo f… | 23.7 | 0.0016 |
| ✅ | c41 | lacunas | Qual foi o mês mais quente de 2021? | (a) Filtrei: considerei apenas meses_valido = true no cálculo da média mensal; (b) a pergunta é sobre o histórico do INMET (tabela mensal) e usei a tabela mens… | 9.2 | 0.0007 |
| ❌ | c42 | lacunas | Qual foi o ano mais quente da série? | Ano mais quente: 2012, com temperatura média máxima de 35,5 °C. SQL executado: SELECT ano, round(temp_max_media::numeric, 1) AS temp_max_media FROM anual WHERE… | 6.3 | 0.0003 |
| ✅ | c43 | lacunas | Qual foi o mês mais quente entre os meses válidos de 2024? | Plano (em uma frase): Encontrar, entre os meses válidos de 2024, aquele com a maior temperatura média (temp_media) e retornar o mês e o valor. SQL executado: S… | 6.5 | 0.0006 |
| ✅ | n01 | agregacao | Qual era a temperatura na leitura mais recente da coleta? | Resposta: A temperatura na leitura mais recente da coleta foi de 27,8 °C. SQL executado: SELECT observado_em, round(temperatura_c::numeric, 1) AS temperatura_c… | 5.8 | 0.0004 |
| ✅ | n02 | agregacao | Quantas leituras a coleta recente já registrou? | 7 leituras registradas. | 5.2 | 0.0002 |
| ✅ | n03 | filtro_data | Qual foi a maior temperatura registrada pela coleta recente em dezembro de 2026? | A maior temperatura registrada pela coleta recente em dezembro de 2026 foi de 27,8 °C. | 6.7 | 0.0005 |
| ✅ | n04 | agregacao | Quantos dias de 40 graus ou mais Teresina teve em 2026? | Resposta: 25 dias. SQL executado: SELECT count(*) AS dias_40 FROM diario WHERE ano = 2026 AND dia_valido AND temp_max >= 40; Observação: considerei apenas dias… | 9.4 | 0.0005 |
| ✅ | n05 | ranking | Qual foi o mês mais quente de 2026? | O mês mais quente de 2026 foi Novembro, com temperatura média de 31,3 °C. | 16.2 | 0.0009 |
| ✅ | n06 | filtro_data | Qual foi a temperatura média de outubro de 2008? | - a) Filtrei mes_valido = true para calcular a média mensal. - b) Pergunta sobre o histórico do INMET; usei a tabela mensal. - c) SQL executado exatamente: SEL… | 5.5 | 0.0004 |
| ✅ | n07 | comparacao | Qual ano foi mais quente, 2008 ou 2012? | 2012 foi o ano mais quente, com média das máximas diárias de 35,5 °C. | 4.4 | 0.0003 |
| ✅ | n08 | ranking | Desde 2004, qual ano teve mais dias de 40 °C? | - Resposta: O ano foi 2012, com 11 dias de máxima ≥ 40 °C. - SQL final executado: SELECT ano, dias_40 FROM anual WHERE ano_valido ORDER BY dias_40 DESC LIMIT 1… | 6.3 | 0.0003 |
| ✅ | n09 | filtro_data | Quantos dias de chuva teve em abril de 2026? | 21 dias | 4.8 | 0.0003 |
| ✅ | n10 | sem_resposta | Qual foi a temperatura média de 2025 em Teresina? | Não é possível responder com dados atuais: em 2025 não há dias válidos nem ano_valido verdadeiro no histórico INMET para Teresina, portanto não existe uma médi… | 1.9 | 0.0002 |

## Erros

### c20 — Em média, qual é a hora mais quente do dia em Teresina?

- Motivo: respondeu algo que não está nos dados
- Esperado: `None`
- Obtido: `[[10.0]]`
- Resposta: A hora média da hora mais quente do dia em Teresina é 10 h. SQL (executado exatamente): WITH dia_hora AS ( SELECT date(observado_em) AS dia, date_part('hour', observado_em) AS hora, temperatura_c FROM clima_teresina.leituras ), hora_pico_por_dia AS ( SELECT dia, hora FROM ( SELECT dia, hora, temperatura_c, ROW_NUMBER() OVER (PARTITION BY dia ORDER BY temperatura_c DESC, hora) AS rn FROM dia_hora …

```sql
WITH dia_hora AS (
  SELECT date(observado_em) AS dia,
         date_part('hour', observado_em) AS hora,
         temperatura_c
  FROM clima_teresina.leituras
), hora_pico_por_dia AS (
  SELECT dia, hora
  FROM (
    SELECT dia, hora, temperatura_c,
           ROW_NUMBER() OVER (PARTITION BY dia ORDER BY temperatura_c DESC, hora) AS rn
    FROM dia_hora
  ) sub
  WHERE rn = 1
)
SELECT ROUND(AVG(hora)::numeric, 0) AS hora_media_pico
FROM hora_pico_por_dia
```

### c35 — Considerando apenas meses válidos, em média, qual é o mês mais chuvoso do ano em Teresina?

- Motivo: disse que não há dados, mas há
- Esperado: `[[3]]`
- Obtido: `None`
- Resposta: Não é possível responder com os dados disponíveis. Não há uma coluna de chuva por mês no nível mensal; para identificar o mês mais chuvoso em média seria preciso somar a chuva diária (chuva_mm) para os dias válidos dentro de cada mês, ou usar um campo mensal específico de chuva, o que não existe na tabela mensal apresentada. Seria necessário consultar a tabela diario (ou obter um campo de chuva m…

### c42 — Qual foi o ano mais quente da série?

- Motivo: resultado diferente da referência
- Esperado: `[[2016]]`
- Obtido: `[[2012, 35.5]]`
- Resposta: Ano mais quente: 2012, com temperatura média máxima de 35,5 °C. SQL executado: SELECT ano, round(temp_max_media::numeric, 1) AS temp_max_media FROM anual WHERE ano_valido ORDER BY temp_max_media DESC NULLS LAST LIMIT 1; Observações: médias anuais existem apenas quando ano_valido = true, conforme o esquema. O resultado foi obtido filtrando anos válidos. Encontrei_resposta=true.

```sql
SELECT ano, round(temp_max_media::numeric, 1) AS temp_max_media
FROM anual
WHERE ano_valido
ORDER BY temp_max_media DESC NULLS LAST
LIMIT 1
```
