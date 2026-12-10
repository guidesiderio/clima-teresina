# Análise: Teresina está mais quente?

Escrita em 2026-12-10 com os dados da estação automática A312 do INMET até 2026-11-30
(`painel/public/dados/metricas.json`, gerado por `uv run clima-teresina metricas`). Os números
mudam quando o INMET republica o ano corrente; rode o comando de novo para atualizar.

## Resposta curta

**Há sinais de tardes mais quentes, mas a série ainda não permite cravar.** Descontada a época do
ano, a máxima diária sobe **+0,5 °C por década** desde 2005 (anomalias mensais, 180 meses
válidos). Com a correção de autocorrelação, o intervalo de 95% vai de **−0,3 a +1,3 °C** e ainda
inclui zero. As mínimas não mudaram (+0,0 °C por década, de −0,4 a +0,5).

O sinal mais forte é 2026: **25 dias com máxima ≥ 40 °C até novembro**, mais que o dobro do
recorde anterior (11 em 2012), e o B-R-O-BRÓ mais quente da série (máxima média de setembro a
dezembro estimada em 38,8 °C, contra 38,4 °C em 2015). Novembro de 2026 ficou 2,3 °C acima da
máxima normal do mês, o novembro mais quente dos 14 medidos.

## Achados por pergunta

| Pergunta | Resultado | Tendência por década (IC 95%) |
|---|---|---|
| Dias com máxima ≥ 40 °C por ano | 0 a 11 por ano até 2023; 25 em 2026 | +5,4 dias (−5,2 a +16,1) |
| As noites esfriam menos? | Média das mínimas estável em torno de 22,3 a 24,2 °C | −0,2 °C (−1,1 a +0,7) |
| Média das máximas diárias | De 32,4 °C (2008) a 35,5 °C (2012) | +0,4 °C (−1,6 a +2,5) |
| Mês mais quente de cada ano | Outubro em 10 dos 13 anos; setembro em 2009 e 2021, novembro em 2008 | — |
| B-R-O-BRÓ (máxima média de set. a dez.) | De 34,2 °C (2008) a 38,8 °C (2026) | +0,7 °C (−0,9 a +2,2) |
| Umidade mínima diária de jul. a out. | De 24 a 42%; 26% em 2026 | −3,3 pontos (−17 a +11) |

A climatologia da estação (média dos meses válidos) mostra o desenho do ano: máximas de 32 a
33 °C de fevereiro a junho, subida em agosto e pico em outubro (37,7 °C); mínimas mais baixas em
agosto (21,1 °C), quando o ar está mais seco, e mais altas em novembro e dezembro (24 °C).

## Por que "ainda não dá para cravar"

- **Poucos anos completos.** De 2004 a 2026 só 12 anos passam no critério de cobertura (2008,
  2009, 2012, 2013, 2015 a 2019, 2021 a 2023). 2025 não tem nenhum dado, 2020 e 2024 perderam
  noites inteiras. Uma reta com 12 pontos e variação natural de ±1 °C entre anos tem intervalo
  largo.
- **Autocorrelação.** Meses seguidos se parecem (r = 0,74 nos resíduos das anomalias), então os
  180 meses valem por uns 30 pontos independentes. Sem essa correção o resultado das máximas
  pareceria significativo; com ela, não é. Detalhes em `docs/DECISOES.md`.
- **2026 é um ano só.** Um recorde forte no fim da série puxa a reta, mas pode ser um ano de El
  Niño (o fenômeno costuma esquentar e secar o Nordeste no segundo semestre). Precisa de mais anos
  para separar tendência de variação.

## Limitações

- **Suspeita de problema de sensor em 2018.** É o ano com a média das máximas mais baixa entre
  os recentes (32,9 °C), a média das mínimas mais alta (24,2 °C), 124 noites ≥ 25 °C (os outros
  anos ficam entre 1 e 60) e umidade alta nos meses secos. Máxima baixa, mínima alta e umidade
  alta juntas lembram abrigo do sensor sujo ou sensor degradado, não clima. O ano passa nos
  testes de cobertura e de faixa, então entra nas médias; a tendência das noites quentes fica
  inutilizável por causa dele. 2008 tem um desenho parecido, mais fraco.
- **Trocas de sensor e manutenção** não estão documentadas nos arquivos públicos do INMET.
  Saltos de nível podem ser instrumentais.
- **Estação dentro da cidade.** A A312 fica em área urbana; parte de qualquer aquecimento pode
  ser da cidade crescendo em volta (ilha de calor), não do clima regional.
- **Série curta para clima.** O normal climatológico usa 30 anos. A estação convencional de
  Teresina (82578) tem dados desde os anos 1960, mas só no BDMEP, com cadastro (ver
  `PENDENCIAS-PARA-VOCE.md`).
- **Coleta contínua é outra fonte.** A OpenWeatherMap mistura modelo e estações próprias para o
  centro da cidade; serve para mostrar o presente, não para emendar na série do INMET.

## Próximos passos que melhorariam a resposta

- Comparar com a reanálise ERA5 (Open-Meteo) para preencher as lacunas e testar se 2018 é
  instrumental (extra do plano).
- Integrar a série da estação convencional, se o Guilherme pedir os dados ao BDMEP.
- Repetir a análise a cada ano: com 3 a 5 anos a mais, o intervalo das máximas deve estreitar o
  bastante para uma conclusão.
