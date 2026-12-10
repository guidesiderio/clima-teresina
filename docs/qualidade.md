# Qualidade dos dados da estação A312 (Teresina)

Relatório gerado por `uv run clima-teresina qualidade` em 2026-12-09. Não edite à mão: rode o comando de novo.

## Regras

Cada hora passa pelas regras abaixo. Um valor reprovado vira nulo na view `horario`; o Parquet original não muda. Quedas bruscas de temperatura não são marcadas porque pancadas de chuva derrubam a temperatura em 8 a 10 °C numa hora com frequência.

| Regra | Descrição | Horas marcadas |
|---|---|---|
| `salto_temperatura` | temperatura subiu 8 °C ou mais em uma hora | 2 |
| `maxima_inconsistente` | máxima da hora passa a maior leitura instantânea em mais de 4 °C | 3 |
| `minima_inconsistente` | mínima da hora fica abaixo da menor leitura instantânea em mais de 6 °C | 0 |
| `extremos_invertidos` | máxima da hora abaixo da leitura, ou mínima acima (tolerância de 0,5 °C) | 0 |
| `chuva_zerada` | chuva zero o ano inteiro, ou num mês de janeiro a maio quase todo medido (pluviômetro parado) | 8769 |
| `fora_faixa_temperatura_c` | `temperatura_c` fora de [10, 46] | 0 |
| `fora_faixa_temperatura_max_c` | `temperatura_max_c` fora de [10, 46] | 0 |
| `fora_faixa_temperatura_min_c` | `temperatura_min_c` fora de [10, 46] | 0 |
| `fora_faixa_orvalho_c` | `orvalho_c` fora de [-5, 35] | 0 |
| `fora_faixa_umidade_pct` | `umidade_pct` fora de [3, 100] | 0 |
| `fora_faixa_umidade_min_pct` | `umidade_min_pct` fora de [3, 100] | 0 |
| `fora_faixa_umidade_max_pct` | `umidade_max_pct` fora de [3, 100] | 0 |
| `fora_faixa_pressao_hpa` | `pressao_hpa` fora de [980, 1030] | 0 |
| `fora_faixa_precipitacao_mm` | `precipitacao_mm` fora de [0, 150] | 0 |
| `fora_faixa_vento_velocidade_ms` | `vento_velocidade_ms` fora de [0, 40] | 0 |
| `fora_faixa_vento_rajada_ms` | `vento_rajada_ms` fora de [0, 60] | 0 |
| `fora_faixa_radiacao_kj_m2` | `radiacao_kj_m2` fora de [0, 5000] | 33 |

Também foi conferido se o sensor "travou" num valor: a maior sequência de leituras horárias idênticas de temperatura tem 6 horas (começando em 2016-02-02 00:00, hora local), o que não indica defeito.

## Cobertura

- **Dia válido**: pelo menos 20 horas com temperatura, sendo ao menos 3 das 5 horas entre 03h e 07h (quando ocorre a mínima) e 3 das 5 entre 12h e 16h (a máxima). Em 2020 e 2024 a estação perdeu muitas noites inteiras; sem a exigência da madrugada, a mínima desses dias sairia alta demais.
- **Mês válido**: pelo menos 80% dos dias válidos.
- **Ano válido** (médias e extremos anuais): os 12 meses presentes, 80% dos dias válidos e pelo menos 10 meses válidos.
- **Pico do calor válido** (contagem de dias de 40 °C): setembro, outubro e novembro válidos. Todos os dias de 40 °C registrados caem entre setembro e dezembro, e quase todos em setembro a novembro.

Anos válidos: 2008, 2009, 2012, 2013, 2015, 2016, 2017, 2018, 2019, 2021, 2022, 2023 (12 anos).

Anos com o pico do calor válido: 2008, 2009, 2012, 2013, 2015, 2016, 2017, 2018, 2019, 2021, 2022, 2023, 2026 (13 anos).

| Ano | Horas no arquivo | Horas com temperatura | % das horas do ano | Dias válidos | Meses válidos | Ano válido | Pico do calor válido |
|---|---|---|---|---|---|---|---|
| 2004 | 916 | 0 | 0,0 | 0 | 0 | não | não |
| 2005 | 8760 | 4278 | 48,8 | 175 | 4 | não | não |
| 2006 | 8760 | 4688 | 53,5 | 188 | 6 | não | não |
| 2007 | 8760 | 2452 | 28,0 | 85 | 1 | não | não |
| 2008 | 8784 | 8364 | 95,2 | 337 | 10 | sim | sim |
| 2009 | 8760 | 8284 | 94,6 | 329 | 10 | sim | sim |
| 2010 | 8760 | 8221 | 93,8 | 302 | 9 | não | não |
| 2011 | 8760 | 5130 | 58,6 | 151 | 4 | não | não |
| 2012 | 8784 | 8437 | 96,0 | 333 | 10 | sim | sim |
| 2013 | 8760 | 7824 | 89,3 | 324 | 10 | sim | sim |
| 2014 | 8760 | 7547 | 86,2 | 301 | 9 | não | não |
| 2015 | 8760 | 8712 | 99,5 | 362 | 12 | sim | sim |
| 2016 | 8784 | 8783 | 100,0 | 366 | 12 | sim | sim |
| 2017 | 8760 | 8760 | 100,0 | 365 | 12 | sim | sim |
| 2018 | 8760 | 8759 | 100,0 | 365 | 12 | sim | sim |
| 2019 | 8760 | 8280 | 94,5 | 323 | 10 | sim | sim |
| 2020 | 8784 | 4783 | 54,5 | 89 | 3 | não | não |
| 2021 | 8760 | 8019 | 91,5 | 316 | 10 | sim | sim |
| 2022 | 8760 | 7927 | 90,5 | 324 | 10 | sim | sim |
| 2023 | 8760 | 8759 | 100,0 | 365 | 12 | sim | sim |
| 2024 | 8784 | 5683 | 64,7 | 195 | 6 | não | não |
| 2025 | 8760 | 0 | 0,0 | 0 | 0 | não | não |
| 2026 | 8012 | 6384 | 72,9 | 266 | 8 | não | sim |

### Dias válidos por mês (%)

| Ano | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2004 | – | – | – | – | – | – | – | – | – | – | 0 | 0 |
| 2005 | 0 | 0 | 0 | 0 | 58 | 93 | 45 | 65 | 90 | 94 | 27 | 100 |
| 2006 | 100 | 86 | 94 | 83 | 48 | 100 | 100 | 10 | 0 | 0 | 0 | 0 |
| 2007 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 10 | 67 | 61 | 80 | 61 |
| 2008 | 71 | 97 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 94 | 83 | 61 |
| 2009 | 58 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 90 | 80 | 55 |
| 2010 | 58 | 82 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 47 | 6 |
| 2011 | 0 | 0 | 0 | 53 | 100 | 100 | 100 | 10 | 0 | 0 | 30 | 100 |
| 2012 | 100 | 100 | 42 | 50 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 2013 | 45 | 21 | 94 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 2014 | 100 | 86 | 100 | 100 | 81 | 100 | 77 | 84 | 100 | 32 | 30 | 100 |
| 2015 | 100 | 100 | 100 | 100 | 100 | 100 | 90 | 100 | 100 | 100 | 100 | 100 |
| 2016 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 2017 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 2018 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 2019 | 100 | 100 | 100 | 100 | 65 | 0 | 97 | 100 | 100 | 100 | 100 | 100 |
| 2020 | 100 | 100 | 94 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2021 | 0 | 96 | 100 | 100 | 100 | 100 | 100 | 84 | 100 | 100 | 100 | 61 |
| 2022 | 32 | 29 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 2023 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 |
| 2024 | 100 | 100 | 100 | 100 | 100 | 97 | 42 | 3 | 0 | 0 | 0 | 0 |
| 2025 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026 | 0 | 0 | 71 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 100 | – |

## Horas com temperatura reprovada

A temperatura anterior é a leitura da hora imediatamente anterior, quando existe.

| Hora local | Temp. anterior | Temp. | Máx. da hora | Mín. da hora | Regras |
|---|---|---|---|---|---|
| 2007-08-07 16:00 | 35,6 | 43,9 | – | – | salto |
| 2007-08-08 07:00 | 19,6 | 32,0 | 32,0 | 19,6 | salto |
| 2009-05-19 14:00 | 25,4 | 25,7 | 29,8 | 24,4 | máxima |
| 2010-03-19 17:00 | 37,0 | 33,2 | 41,7 | 33,1 | máxima |
| 2010-12-22 17:00 | 27,7 | 27,9 | 32,4 | 27,7 | máxima |
