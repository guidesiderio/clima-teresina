# Avaliação — 2026-12-11 14:06 (base-nova-r2)

- Fonte: `neon`; modelo: `gpt-5-mini`; estratégia: `esquema_no_prompt`; versão do prompt: `v2`
- Perguntas avaliadas: 53
- **Acurácia de execução: 100%** (53/53)
- Valores certos no texto da resposta: 96%
- Custo total: US$ 0.0794 (teto US$ 0.14); por pergunta: US$ 0.0015
- Latência: mediana 6.0 s, p90 9.0 s
- Tokens: 390739 de entrada, 33000 de saída; chamadas ao modelo: 100; erros de SQL corrigidos ou não: 0

## Por categoria

| Categoria | Acertos | Acurácia |
|---|---|---|
| agregacao | 9/9 | 100% |
| filtro_data | 9/9 | 100% |
| comparacao | 7/7 | 100% |
| ranking | 7/7 | 100% |
| sem_resposta | 6/6 | 100% |
| ambigua | 4/4 | 100% |
| multi_passo | 8/8 | 100% |
| lacunas | 3/3 | 100% |

## Pergunta a pergunta

| | Id | Categoria | Pergunta | Resposta do agente | s | US$ |
|---|---|---|---|---|---|---|
| ✅ | c01 | agregacao | Qual foi o mês mais quente de 2019 em Teresina? | O mês mais quente de 2019 foi novembro, com temperatura média de 30,0 °C. | 8.0 | 0.0020 |
| ✅ | c02 | agregacao | Quanto choveu em Teresina em 2018? | Em 2018 choveu 1.558,2 mm em Teresina. | 6.7 | 0.0018 |
| ✅ | c03 | agregacao | Quantos dias a temperatura máxima chegou a 40 °C ou mais em todo o período dos dados? | Ao todo foram 64 dias. | 5.9 | 0.0013 |
| ✅ | c04 | agregacao | Qual foi a temperatura média de outubro de 2023? | A temperatura média de outubro de 2023 foi de 30,6 °C. | 3.4 | 0.0007 |
| ✅ | c05 | agregacao | Quantos dias de chuva teve em 2017? | Em 2017 houve 89 dias de chuva. | 5.3 | 0.0013 |
| ✅ | c06 | agregacao | Quantas noites quentes (mínima de 25 °C ou mais) Teresina teve em 2016? | Teresina teve 49 noites quentes em 2016. | 4.5 | 0.0010 |
| ✅ | c07 | filtro_data | Qual foi a temperatura máxima em Teresina no dia 15 de novembro de 2023? | A temperatura máxima em 15 de novembro de 2023 foi de 38,9 °C. | 6.2 | 0.0016 |
| ✅ | c08 | filtro_data | Quanto choveu entre 10 e 20 de março de 2018? | Entre 10 e 20 de março de 2018 choveu 12,6 mm. | 7.2 | 0.0020 |
| ✅ | c09 | filtro_data | Qual foi a menor temperatura registrada em julho de 2016? | A menor temperatura registrada em julho de 2016 foi de 16,3 °C. | 7.2 | 0.0014 |
| ✅ | c10 | filtro_data | Quanto choveu no primeiro semestre de 2017? | No primeiro semestre de 2017 choveu 962,0 mm. | 7.7 | 0.0018 |
| ✅ | c11 | filtro_data | Quanto choveu no B-R-O-BRÓ de 2023? | No B-R-O-BRÓ de 2023 (setembro–dezembro) choveu 82,4 mm. | 9.9 | 0.0018 |
| ✅ | c12 | comparacao | Choveu mais em 2023 do que em 2016? Quanto a mais? | Em 2023 choveu 550,6 mm a mais do que em 2016 (2023: 1.327,2 mm; 2016: 776,6 mm). | 8.6 | 0.0026 |
| ✅ | c13 | comparacao | Em média, quantos graus outubro de 2017 foi mais quente que janeiro de 2017? | Outubro de 2017 foi, em média, 2,4 °C mais quente que janeiro de 2017. | 6.1 | 0.0010 |
| ✅ | c14 | comparacao | Qual ano foi mais quente, 2015 ou 2016? | 2016 foi mais quente, com temperatura média anual de 28,6 °C. | 5.5 | 0.0013 |
| ✅ | c15 | comparacao | Quantos dias com máxima de 38 °C ou mais 2015 teve a mais que 2016? | 2015 teve 12 dias a mais com máxima ≥ 38 °C do que 2016. | 8.0 | 0.0022 |
| ✅ | c16 | ranking | Liste, em ordem, os 3 dias mais chuvosos de 2018. | Os três dias mais chuvosos de 2018 foram 30 de março — 116,0 mm; 9 de dezembro — 76,8 mm; 3 de dezembro — 70,0 mm. | 5.8 | 0.0015 |
| ✅ | c17 | ranking | Qual ano teve mais dias com temperatura máxima de 38 °C ou mais? | 2026 teve 95 dias com máxima ≥ 38 °C. | 7.9 | 0.0017 |
| ✅ | c18 | ranking | Qual foi o mês mais seco de 2017? | O mês mais seco de 2017 foi setembro, com 0,0 mm. | 10.7 | 0.0026 |
| ✅ | c19 | ranking | Entre 2015 e 2018, ordene os anos do mais chuvoso para o menos chuvoso. | 2018: 1.558,2 mm; 2017: 1.139,8 mm; 2016: 776,6 mm; 2015: 529,4 mm. | 5.6 | 0.0014 |
| ✅ | c20 | sem_resposta | Em média, qual é a hora mais quente do dia em Teresina? | Não é possível responder: o banco não contém a informação da hora em que ocorreu a temperatura máxima de cada dia. A tabela diario tem a temp_max do dia, mas n… | 2.9 | 0.0007 |
| ✅ | c21 | ranking | Qual ano teve o B-R-O-BRÓ mais quente (maior média das máximas de setembro a dezembro)? | O B-R-O-BRÓ mais quente foi em 2026, com brobro_temp_max de 38,8 °C. | 5.2 | 0.0011 |
| ✅ | c22 | comparacao | Quantos graus a média das máximas no B-R-O-BRÓ de 2015 ficou acima da de 2023? | A média das máximas no B-R-O-BRÓ de 2015 ficou 0,4 °C acima da de 2023. | 5.2 | 0.0014 |
| ✅ | c23 | ambigua | Qual o mês mais quente em Teresina? | O mês mais quente foi novembro de 2016, com temperatura média de 31,4 °C. | 7.0 | 0.0017 |
| ✅ | c24 | ambigua | Choveu muito em 2019? | Em 2019 choveu 1.312,8 mm no ano, em 90 dias com chuva (≥1 mm). (Somei chuva diária e considerei apenas dias com dia_valido = true.) | 8.0 | 0.0022 |
| ✅ | c25 | ambigua | Qual foi o dia mais quente de 2023? | O dia mais quente de 2023 foi 14 de outubro de 2023, com 40,7 °C. | 6.1 | 0.0015 |
| ✅ | c26 | ambigua | Qual foi o ano mais chuvoso? | 2009 foi o ano mais chuvoso, com 1.777,2 mm. | 9.7 | 0.0025 |
| ✅ | c27 | sem_resposta | Quanto choveu em Teresina em 2000? | Não é possível responder: não há dados para 2000. O histórico da estação A312 começa em 2004-11-24 (tabelas diario/mensal/anual), então não existe registro de … | 2.3 | 0.0006 |
| ✅ | c28 | sem_resposta | Qual foi a temperatura média em Parnaíba em 2018? | Não é possível responder: o banco só contém dados da estação automática A312 de Teresina (PI); não há dados para Parnaíba (PI). | 2.7 | 0.0007 |
| ✅ | c29 | sem_resposta | Qual era o nível do rio Parnaíba em março de 2019? | Não é possível responder: o banco tem apenas dados meteorológicos (temperatura, umidade, chuva, leituras horárias do OpenWeatherMap) da estação A312 em Teresin… | 2.6 | 0.0005 |
| ✅ | c30 | sem_resposta | Vai chover amanhã em Teresina? | Não é possível responder: o banco não contém previsões meteorológicas. Há apenas histórico do INMET e leituras atuais (observações já ocorridas). Para saber se… | 2.3 | 0.0004 |
| ✅ | c31 | multi_passo | Qual foi a maior sequência de dias seguidos sem chuva em 2017? | A maior sequência sem chuva em 2017 foi de 100 dias. | 8.0 | 0.0022 |
| ✅ | c32 | multi_passo | Em que porcentagem dos dias de 2023 a umidade mínima ficou abaixo de 30%? | Em 2023, 30,1 % dos dias válidos tiveram umidade mínima abaixo de 30%. | 5.9 | 0.0013 |
| ✅ | c33 | multi_passo | Qual foi a amplitude térmica média (máxima menos mínima) em agosto de 2018? | A amplitude térmica média em agosto de 2018 foi de 11,3 °C. | 5.2 | 0.0011 |
| ✅ | c34 | multi_passo | Em quantos meses de 2023 choveu mais de 100 mm? | Filtrei dia_valido = true e mes_valido = true; usei a tabela diario. Em 2023 choveu mais de 100 mm em 5 meses. | 9.4 | 0.0027 |
| ✅ | c35 | multi_passo | Considerando apenas meses válidos, em média, qual é o mês mais chuvoso do ano em Teresina? | Março, com média de 273,0 mm. | 9.0 | 0.0024 |
| ✅ | c36 | multi_passo | Entre os anos com cobertura anual válida, em quantos a média da umidade mínima nos meses secos (julho a outubro) ficou abaixo de 28%? | 5 anos | 6.0 | 0.0013 |
| ✅ | c37 | multi_passo | Quantos dias de 2018 tiveram temperatura máxima acima da média das máximas daquele ano? | 153 dias | 5.1 | 0.0012 |
| ✅ | c38 | multi_passo | Qual dia de 2016 teve a maior diferença entre a temperatura máxima e a mínima? | O dia de 2016 com maior diferença entre máxima e mínima foi 05 de agosto de 2016, com 19,3 °C. | 7.1 | 0.0019 |
| ✅ | c39 | filtro_data | Depois de 1º de julho de 2023, qual foi o primeiro dia de chuva? | O primeiro dia de chuva após 1º de julho de 2023 foi 6 de julho de 2023, com 1,8 mm. | 6.5 | 0.0016 |
| ✅ | c40 | comparacao | Em porcentagem, quanto choveu a mais de janeiro a maio de 2018 em relação ao mesmo período de 2017? | De janeiro a maio de 2018 choveu 18,7 % a mais do que no mesmo período de 2017. (usei soma de chuva_mm na tabela diario considerando apenas dias com dia_valido… | 9.6 | 0.0028 |
| ✅ | c41 | lacunas | Qual foi o mês mais quente de 2021? | O mês mais quente de 2021 foi setembro, com temperatura média de 29,4 °C. | 5.6 | 0.0014 |
| ✅ | c42 | lacunas | Qual foi o ano mais quente da série? | O ano mais quente da série foi 2016, com temperatura média anual de 28,6 °C. | 4.1 | 0.0009 |
| ✅ | c43 | lacunas | Qual foi o mês mais quente entre os meses válidos de 2024? | O mês mais quente válido de 2024 foi janeiro, com temperatura média de 28,3 °C. | 7.3 | 0.0018 |
| ✅ | n01 | agregacao | Qual era a temperatura na leitura mais recente da coleta? | Na leitura mais recente (2026-12-11 01:27:20-03:00), a temperatura era 27,8 °C. | 5.6 | 0.0015 |
| ✅ | n02 | agregacao | Quantas leituras a coleta recente já registrou? | 7 leituras | 4.4 | 0.0006 |
| ✅ | n03 | filtro_data | Qual foi a maior temperatura registrada pela coleta recente em dezembro de 2026? | A maior temperatura registrada pela coleta recente em dezembro de 2026 foi de 27,8 °C. | 6.4 | 0.0013 |
| ✅ | n04 | agregacao | Quantos dias de 40 graus ou mais Teresina teve em 2026? | 25 dias. | 5.2 | 0.0011 |
| ✅ | n05 | ranking | Qual foi o mês mais quente de 2026? | O mês mais quente de 2026 foi novembro, com temperatura média de 31,3 °C. | 6.0 | 0.0015 |
| ✅ | n06 | filtro_data | Qual foi a temperatura média de outubro de 2008? | A temperatura média de outubro de 2008 foi de 29,0 °C. | 5.4 | 0.0011 |
| ✅ | n07 | comparacao | Qual ano foi mais quente, 2008 ou 2012? | 2012 foi o ano mais quente, com temperatura média anual de 28,1 °C. | 4.7 | 0.0009 |
| ✅ | n08 | ranking | Desde 2004, qual ano teve mais dias de 40 °C? | 2026 teve 25 dias de 40 dias. | 7.4 | 0.0019 |
| ✅ | n09 | filtro_data | Quantos dias de chuva teve em abril de 2026? | Em abril de 2026 houve 21 dias de chuva. | 6.9 | 0.0017 |
| ✅ | n10 | sem_resposta | Qual foi a temperatura média de 2025 em Teresina? | Não é possível responder: a base do INMET não tem média anual para 2025 porque 2025 não tem dias válidos na estação A312. A tabela anual não contém temp_media … | 2.8 | 0.0007 |
