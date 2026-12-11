# Avaliação — 2026-12-11 14:04 (base-nova-r1)

- Fonte: `neon`; modelo: `gpt-5-mini`; estratégia: `esquema_no_prompt`; versão do prompt: `v2`
- Perguntas avaliadas: 53
- **Acurácia de execução: 98%** (52/53)
- Valores certos no texto da resposta: 96%
- Custo total: US$ 0.0839 (teto US$ 0.23); por pergunta: US$ 0.0016
- Latência: mediana 7.2 s, p90 8.9 s
- Tokens: 391444 de entrada, 35035 de saída; chamadas ao modelo: 100; erros de SQL corrigidos ou não: 1

## Por categoria

| Categoria | Acertos | Acurácia |
|---|---|---|
| agregacao | 9/9 | 100% |
| filtro_data | 9/9 | 100% |
| comparacao | 7/7 | 100% |
| ranking | 7/7 | 100% |
| sem_resposta | 6/6 | 100% |
| ambigua | 3/4 | 75% |
| multi_passo | 8/8 | 100% |
| lacunas | 3/3 | 100% |

## Pergunta a pergunta

| | Id | Categoria | Pergunta | Resposta do agente | s | US$ |
|---|---|---|---|---|---|---|
| ✅ | c01 | agregacao | Qual foi o mês mais quente de 2019 em Teresina? | O mês mais quente de 2019 foi novembro, com temperatura média de 30,0 °C. | 8.1 | 0.0013 |
| ✅ | c02 | agregacao | Quanto choveu em Teresina em 2018? | Em 2018 choveu 1.558,2 mm em Teresina (soma dos dias válidos). | 7.9 | 0.0014 |
| ✅ | c03 | agregacao | Quantos dias a temperatura máxima chegou a 40 °C ou mais em todo o período dos dados? | 64 dias | 7.2 | 0.0011 |
| ✅ | c04 | agregacao | Qual foi a temperatura média de outubro de 2023? | A temperatura média de outubro de 2023 foi de 30,6 °C. | 6.5 | 0.0009 |
| ✅ | c05 | agregacao | Quantos dias de chuva teve em 2017? | Em 2017 houve 89 dias de chuva. | 3.9 | 0.0008 |
| ✅ | c06 | agregacao | Quantas noites quentes (mínima de 25 °C ou mais) Teresina teve em 2016? | Em 2016 Teresina teve 49 noites com mínima ≥ 25 °C. | 6.6 | 0.0017 |
| ✅ | c07 | filtro_data | Qual foi a temperatura máxima em Teresina no dia 15 de novembro de 2023? | A temperatura máxima em 15 de novembro de 2023 foi de 38,9 °C. | 5.7 | 0.0016 |
| ✅ | c08 | filtro_data | Quanto choveu entre 10 e 20 de março de 2018? | Entre 10 e 20 de março de 2018 choveu 12,6 mm. | 7.4 | 0.0022 |
| ✅ | c09 | filtro_data | Qual foi a menor temperatura registrada em julho de 2016? | Filtro: usei todas as linhas com temp_min não nula (não filtrei dia_valido); fonte: diario (histórico INMET). A menor temperatura registrada em julho de 2016 f… | 7.2 | 0.0020 |
| ✅ | c10 | filtro_data | Quanto choveu no primeiro semestre de 2017? | No primeiro semestre de 2017 choveu 962,0 mm. Usei só dias com dia_valido = true e a tabela diario (histórico do INMET). | 8.3 | 0.0023 |
| ✅ | c11 | filtro_data | Quanto choveu no B-R-O-BRÓ de 2023? | No B-R-O-BRÓ de 2023 choveu 82,4 mm. | 7.4 | 0.0019 |
| ✅ | c12 | comparacao | Choveu mais em 2023 do que em 2016? Quanto a mais? | Sim — em 2023 choveu 550,6 mm a mais do que em 2016. | 9.3 | 0.0024 |
| ✅ | c13 | comparacao | Em média, quantos graus outubro de 2017 foi mais quente que janeiro de 2017? | Outubro de 2017 foi, em média, 2,4 °C mais quente que janeiro de 2017. | 6.6 | 0.0012 |
| ✅ | c14 | comparacao | Qual ano foi mais quente, 2015 ou 2016? | 2016 foi mais quente: 28,6 °C (2016) contra 28,2 °C (2015). | 8.1 | 0.0015 |
| ✅ | c15 | comparacao | Quantos dias com máxima de 38 °C ou mais 2015 teve a mais que 2016? | 2015 teve 12 dias a mais com máxima ≥ 38 °C. | 9.1 | 0.0023 |
| ✅ | c16 | ranking | Liste, em ordem, os 3 dias mais chuvosos de 2018. | Os 3 dias mais chuvosos de 2018 foram: 30 de março de 2018 — 116,0 mm; 9 de dezembro de 2018 — 76,8 mm; 3 de dezembro de 2018 — 70,0 mm. | 6.7 | 0.0014 |
| ✅ | c17 | ranking | Qual ano teve mais dias com temperatura máxima de 38 °C ou mais? | O ano com mais dias com máxima ≥ 38 °C foi 2026, com 95 dias. | 8.7 | 0.0019 |
| ✅ | c18 | ranking | Qual foi o mês mais seco de 2017? | O mês mais seco de 2017 foi setembro, com 0,0 mm de chuva. | 9.6 | 0.0026 |
| ✅ | c19 | ranking | Entre 2015 e 2018, ordene os anos do mais chuvoso para o menos chuvoso. | Usei apenas dias com dia_valido = true da tabela diario. Entre 2015 e 2018 os totais anuais de chuva foram: 2018 = 1.558,2 mm; 2017 = 1.139,8 mm; 2016 = 776,6 … | 8.3 | 0.0023 |
| ✅ | c20 | sem_resposta | Em média, qual é a hora mais quente do dia em Teresina? | encontrou_resposta=false Não é possível responder com os dados do banco: as tabelas disponíveis (anual, mensal, diario e leituras) não contêm a hora do dia em … | 2.3 | 0.0005 |
| ✅ | c21 | ranking | Qual ano teve o B-R-O-BRÓ mais quente (maior média das máximas de setembro a dezembro)? | O B-R-O-BRÓ mais quente foi em 2026, com 38,8 °C. Confirmei: (a) filtrei linhas com brobro_temp_max não nulo; (b) usei o histórico do INMET (tabela anual); (c)… | 7.3 | 0.0020 |
| ✅ | c22 | comparacao | Quantos graus a média das máximas no B-R-O-BRÓ de 2015 ficou acima da de 2023? | A média das máximas no B-R-O-BRÓ de 2015 ficou 0,4 °C acima da de 2023. | 7.8 | 0.0023 |
| ✅ | c23 | ambigua | Qual o mês mais quente em Teresina? | Cheque: usei apenas linhas com mes_valido = true e a tabela mensal (histórico INMET); o SQL abaixo é o que rodei. O mês mais quente foi novembro de 2016, com t… | 8.4 | 0.0022 |
| ✅ | c24 | ambigua | Choveu muito em 2019? | Em 2019 a soma da chuva nos dias válidos foi de 1.312,8 mm; 90 dias de chuva (≥1 mm); média diária nos dias válidos 4,1 mm. (Interpretei “choveu muito” como to… | 8.0 | 0.0021 |
| ✅ | c25 | ambigua | Qual foi o dia mais quente de 2023? | O dia mais quente de 2023 foi 14 de outubro de 2023, com 40,7 °C. | 7.7 | 0.0024 |
| ❌ | c26 | ambigua | Qual foi o ano mais chuvoso? | Não é possível responder: a tabela anual não registra chuva total anual. O banco não tem uma coluna de precipitação anual pronta. Se quiser, posso calcular o a… | 2.5 | 0.0007 |
| ✅ | c27 | sem_resposta | Quanto choveu em Teresina em 2000? | Não é possível responder: o banco tem dados a partir de 2004 (diário desde 2004-11-24 e resumos mensais/anuais desde 2004). Não há nenhuma linha para o ano 200… | 5.1 | 0.0007 |
| ✅ | c28 | sem_resposta | Qual foi a temperatura média em Parnaíba em 2018? | Não é possível responder: o banco contém apenas dados da estação automática A312 de Teresina (PI). Não há dados de Parnaíba — preciso de uma tabela ou registro… | 2.8 | 0.0006 |
| ✅ | c29 | sem_resposta | Qual era o nível do rio Parnaíba em março de 2019? | Não há dados de nível do rio neste banco. O esquema contém apenas observações climáticas (tabelas diario, mensal, anual e leituras) — não há tabela de vazão/ní… | 2.3 | 0.0007 |
| ✅ | c30 | sem_resposta | Vai chover amanhã em Teresina? | Não é possível responder: o banco não contém previsões. Ele tem só observações horárias recentes (tabela leituras) e histórico de clima até a data das séries d… | 2.0 | 0.0006 |
| ✅ | c31 | multi_passo | Qual foi a maior sequência de dias seguidos sem chuva em 2017? | A maior sequência de dias seguidos sem chuva em 2017 foi de 100 dias. | 8.3 | 0.0031 |
| ✅ | c32 | multi_passo | Em que porcentagem dos dias de 2023 a umidade mínima ficou abaixo de 30%? | Em 2023, 30,1 % dos dias tiveram umidade mínima abaixo de 30%. | 6.5 | 0.0015 |
| ✅ | c33 | multi_passo | Qual foi a amplitude térmica média (máxima menos mínima) em agosto de 2018? | A amplitude térmica média de agosto de 2018 foi de 11,3 °C. (Usei temp_max_media - temp_min_media da tabela mensal, filtrando mes_valido = true.) | 7.9 | 0.0015 |
| ✅ | c34 | multi_passo | Em quantos meses de 2023 choveu mais de 100 mm? | Em 5 meses de 2023 choveu mais de 100 mm. | 8.6 | 0.0026 |
| ✅ | c35 | multi_passo | Considerando apenas meses válidos, em média, qual é o mês mais chuvoso do ano em Teresina? | Março é o mês mais chuvoso em média, com 274,3 mm. | 10.2 | 0.0031 |
| ✅ | c36 | multi_passo | Entre os anos com cobertura anual válida, em quantos a média da umidade mínima nos meses secos (julho a outubro) ficou abaixo de 28%? | 5 anos | 5.4 | 0.0008 |
| ✅ | c37 | multi_passo | Quantos dias de 2018 tiveram temperatura máxima acima da média das máximas daquele ano? | Em 2018, 153 dias. | 6.4 | 0.0017 |
| ✅ | c38 | multi_passo | Qual dia de 2016 teve a maior diferença entre a temperatura máxima e a mínima? | O dia de 2016 com maior diferença entre máxima e mínima foi 5 de agosto de 2016, diferença de 19,3 °C. | 7.1 | 0.0018 |
| ✅ | c39 | filtro_data | Depois de 1º de julho de 2023, qual foi o primeiro dia de chuva? | O primeiro dia de chuva depois de 1º de julho de 2023 foi 6 de julho de 2023, com 1,8 mm. | 5.6 | 0.0014 |
| ✅ | c40 | comparacao | Em porcentagem, quanto choveu a mais de janeiro a maio de 2018 em relação ao mesmo período de 2017? | De janeiro a maio de 2018 choveu 18,7% a mais do que no mesmo período de 2017. | 8.0 | 0.0021 |
| ✅ | c41 | lacunas | Qual foi o mês mais quente de 2021? | O mês mais quente de 2021 foi setembro, com temperatura média de 29,4 °C. | 7.4 | 0.0019 |
| ✅ | c42 | lacunas | Qual foi o ano mais quente da série? | O ano mais quente foi 2016, com temperatura média anual de 28,6 °C. | 3.7 | 0.0008 |
| ✅ | c43 | lacunas | Qual foi o mês mais quente entre os meses válidos de 2024? | O mês mais quente entre os meses válidos de 2024 foi janeiro, com temperatura média de 28,3 °C. (Filtrei mes_valido = true e usei a tabela mensal.) | 5.9 | 0.0016 |
| ✅ | n01 | agregacao | Qual era a temperatura na leitura mais recente da coleta? | Na leitura mais recente (2026-12-11 01:27:20-03:00), a temperatura era de 27,8 °C. | 4.4 | 0.0009 |
| ✅ | n02 | agregacao | Quantas leituras a coleta recente já registrou? | 7 leituras | 4.0 | 0.0006 |
| ✅ | n03 | filtro_data | Qual foi a maior temperatura registrada pela coleta recente em dezembro de 2026? | A maior temperatura registrada pela coleta recente em dezembro de 2026 foi 27,8 °C (em 11 de dezembro de 2026 às 01:27:20-03:00). | 7.2 | 0.0017 |
| ✅ | n04 | agregacao | Quantos dias de 40 graus ou mais Teresina teve em 2026? | Em 2026 Teresina teve 25 dias com máxima ≥ 40 °C. | 5.9 | 0.0013 |
| ✅ | n05 | ranking | Qual foi o mês mais quente de 2026? | O mês mais quente de 2026 foi novembro, com temperatura média de 31,3 °C. | 7.3 | 0.0019 |
| ✅ | n06 | filtro_data | Qual foi a temperatura média de outubro de 2008? | A temperatura média de outubro de 2008 foi de 29,0 °C. | 5.0 | 0.0007 |
| ✅ | n07 | comparacao | Qual ano foi mais quente, 2008 ou 2012? | O ano mais quente entre 2008 e 2012 foi 2012, com temperatura média anual de 28,1 °C. | 6.1 | 0.0012 |
| ✅ | n08 | ranking | Desde 2004, qual ano teve mais dias de 40 °C? | 2026 teve 25 dias de 40 °C. | 10.8 | 0.0021 |
| ✅ | n09 | filtro_data | Quantos dias de chuva teve em abril de 2026? | Abril de 2026 teve 21 dias de chuva. | 8.9 | 0.0016 |
| ✅ | n10 | sem_resposta | Qual foi a temperatura média de 2025 em Teresina? | Não é possível responder: 2025 não tem dias válidos na base INMET, portanto não existe temperatura média anual para 2025 (médias anuais existem só quando anual… | 2.2 | 0.0006 |

## Erros

### c26 — Qual foi o ano mais chuvoso?

- Motivo: disse que não há dados, mas há
- Esperado: `[[2009]]`
- Obtido: `None`
- Resposta: Não é possível responder: a tabela anual não registra chuva total anual. O banco não tem uma coluna de precipitação anual pronta. Se quiser, posso calcular o ano mais chuvoso somando chuva_mm por ano na tabela diario (filtrando dias válidos e ignorando dias com chuva_mm nula) — quer que eu rode essa consulta?
