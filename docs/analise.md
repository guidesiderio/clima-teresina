# Análise: Teresina está mais quente?

Escrita em 2026-12-10 com os dados da estação automática A312 do INMET até 2026-11-30
(`painel/public/dados/metricas.json`, gerado por `uv run clima-teresina metricas`) e a reanálise
ERA5 até 2026-12-03 (`reanalise.json`). A seção da estação convencional 82578 foi acrescentada
em 2026-12-12 (`convencional.json`, gerado por `uv run clima-teresina convencional`). Os números mudam quando o INMET republica o ano corrente;
rode os comandos de novo para atualizar.

## Resposta curta

**Na escala de décadas, sim: a reanálise ERA5 mostra as máximas subindo +0,29 °C e as mínimas
+0,16 °C por década desde 1961, as duas significativas.** A estação, sozinha, ainda não permite
cravar: descontada a época do ano, a máxima diária da A312 sobe **+0,5 °C por década** desde
2005 (anomalias mensais, 180 meses válidos). Com a correção de autocorrelação, o intervalo de
95% vai de **−0,3 a +1,3 °C** e ainda inclui zero. As mínimas não mudaram (+0,0 °C por década, de −0,4 a +0,5).

O sinal mais forte é 2026: **25 dias com máxima ≥ 40 °C até novembro**, mais que o dobro do
recorde anterior (11 em 2012), e o B-R-O-BRÓ mais quente da série (máxima média de setembro a
dezembro estimada em 38,8 °C, contra 38,4 °C em 2015). Novembro de 2026 ficou 2,3 °C acima da
máxima normal do mês, o novembro mais quente dos 14 medidos. A comparação com o ERA5 pede
cautela com esse recorde: desde 2020 a estação mede máximas cerca de 1 °C acima da reanálise,
uma mudança de patamar sem causa documentada.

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

## O que a reanálise ERA5 acrescenta

Comparação com o ERA5 (ECMWF/Copernicus) pela API histórica do Open-Meteo, dados até
2026-12-03 (`painel/public/dados/reanalise.json`, gerado por `uv run clima-teresina reanalise`).

**No longo prazo, sim, Teresina esquentou.** Na célula do ERA5 que contém a estação, a média
anual das máximas diárias sobe **+0,29 °C por década desde 1961** (IC 95% de +0,17 a +0,41) e a
das mínimas **+0,16 °C por década** (+0,06 a +0,26), as duas significativas com a correção de
autocorrelação. A normal de 1991–2020 tem máximas 1,1 °C e mínimas 0,6 °C acima da de 1961–1990.
Desde 1979 (era dos satélites, quando o ERA5 é mais confiável) a tendência das máximas é parecida
(+0,25 °C por década, +0,08 a +0,42). Os anos com a maior média de máximas no ERA5 são 2012, 2016,
1941, 1958 e 2015.

**Os vinte anos da estação são curtos demais para ver isso.** Nos mesmos 12 anos válidos da A312,
o próprio ERA5 dá −0,4 °C por década nas máximas, com intervalo de −1,9 a +1,0. Ou seja, a falta
de significância na estação não é desacordo com a reanálise: é a variação natural entre anos
dominando uma série curta. Com as lacunas preenchidas pelo ERA5 (20 anos completos, 2006 a
2025), a tendência das máximas da estação fica em +0,4 °C por década (−0,2 a +1,1), ainda sem
significância.

**Validação dia a dia (A312 − ERA5, 5.861 dias válidos):**

| Variável | Viés | REQM | r diário | r das anomalias mensais |
|---|---|---|---|---|
| Máxima diária | +0,27 °C | 1,30 | 0,88 | 0,66 |
| Mínima diária | −0,98 °C | 1,65 | 0,55 | 0,29 |
| Média diária | −0,78 °C | 1,13 | 0,89 | 0,72 |
| Umidade mínima | −5,9 pontos | 9,1 | 0,89 | 0,63 |

As máximas batem bem; as mínimas, mal: a estação registra noites cerca de 1 °C mais frias que a
célula de 28 km, e a reanálise erra o desvio mensal das mínimas (r = 0,29). Por isso o
preenchimento das mínimas é a parte mais fraca da série preenchida. O ERA5-Land (0,1°) foi pior
nas máximas (viés +0,97 °C) e nas mínimas (r diário 0,34).

**O viés da estação muda de patamar.** Até 2018 a máxima da A312 e a do ERA5 coincidem em média
(viés 0,00 °C); desde 2019, a estação mede **+0,85 °C** a mais. O salto aparece de fato a partir
de 2020 (2019 ainda fica em +0,28 °C) e cresce até +1,28 °C em 2026. Coincide com o período em
que o cadastro do INMET passou a informar outras coordenadas para a A312 (ver `docs/dados.md`),
mas pode ser também troca de sensor, mudança no entorno ou crescimento da ilha de calor. Em
qualquer caso, **parte do aquecimento recente medido pela estação, incluindo o recorde de 2026,
pode ser instrumental ou local**, e não regional.

**2008 e 2018 confirmam a suspeita de sensor.** São os dois únicos anos em que a estação mede
máximas bem abaixo do ERA5 (−1,28 e −0,79 °C, contra +0,0 a +0,7 nos vizinhos); em 2018 a mínima
também inverte o sinal (+0,33 °C, contra cerca de −1,2 nos outros anos). O clima regional não
mostra nada parecido nesses anos.

## O que a estação convencional (82578) acrescenta

A estação convencional do INMET funcionou no mesmo terreno da A312, com termômetros de máxima e
mínima lidos por observador. A série diária veio do BDMEP (pedido em 2026-12-12) e vai de
1961-01-01 a 2024-12-07; a estação consta como fechada. Nenhum valor caiu fora das faixas físicas
e não há máxima menor que a mínima.

**Cobertura.** Não há temperatura de 1968 a 1975 nem em 1985; a máxima para em 2021 e a mínima
segue até 2024. Entram na média anual das máximas 46 dos 64 anos (1961–2020), na das mínimas 41,
e 48 anos têm setembro a novembro completos para contar dias de 40 °C.

**Tendências por década (IC 95%, com correção de autocorrelação):**

| Série | Tendência | Mesmos anos no ERA5 |
|---|---|---|
| Média das máximas (46 anos) | **+0,16 °C** (+0,03 a +0,28) | +0,24 °C (+0,14 a +0,35) |
| Média das mínimas (41 anos) | +0,06 °C (−0,13 a +0,26) | +0,10 °C (+0,02 a +0,18) |
| Dias com máxima ≥ 40 °C (48 anos) | **+0,4 dia** (+0,07 a +0,74) | — |
| Noites com mínima ≥ 25 °C (46 anos) | **+2,7 noites** (+0,25 a +5,15) | — |

Pela primeira vez a subida das máximas aparece numa medição direta e com significância: menor
que a do ERA5 nos mesmos anos, mas do mesmo sinal. Os dias de 40 °C eram raros (0 a 2 por ano até
2004) e ficaram mais frequentes depois: 4 em 2005, 6 em 2012 e o recorde da série, 12 em 2015.

**Comparação com a A312 (convencional − A312, dias válidos em comum):** máximas +0,21 °C (REQM
1,06 °C, r = 0,92, 4.159 dias) e mínimas −0,24 °C (REQM 1,11, r = 0,77). Por ano, a diferença fica
entre −0,6 e +0,6 °C, com três exceções que confirmam o que a reanálise já apontava:

- **2008 e 2018:** a convencional mede máximas 1,35 °C acima e mínimas 1,47 °C abaixo da A312.
  É o problema de sensor da A312 nesses dois anos (máxima baixa e mínima alta), agora visto por
  um termômetro no mesmo terreno.
- **2020 e 2021:** a diferença nas máximas vira −0,41 e −0,33 °C, depois de ficar positiva de 2014
  a 2019. É o degrau da A312 em 2019–2020 visto de outro jeito: a automática passou a medir mais
  quente também em relação à convencional, não só em relação ao ERA5.

**Viés contra o ERA5 por década.** Nas máximas ele fica entre +0,12 e +0,57 °C (amplitude de
0,45 °C, abaixo do limite de 0,5 °C adotado para chamar de estável). Nas mínimas varia de −1,62
(anos 1980) a −0,30 °C (anos 2020), uma amplitude de 1,32 °C: a série de mínimas da convencional
tem degraus instrumentais ou de leitura, e a tendência dela não deve ser levada ao pé da letra.

**Dados estranhos que passaram nos filtros.** Mínimas de 11,1 °C em 2007-09-01 e 2007-09-02 e de
11,9 °C em 1981-06-11 parecem erro de digitação de 10 °C (21,1 e 21,9 °C); em 2000-11-18 a média
compensada (27,0 °C) passa da máxima (26,9 °C). São poucos dias e não mexem nas médias.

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

- **Problema de sensor em 2018 (confirmado pela reanálise, ver acima).** É o ano com a média das máximas mais baixa entre
  os recentes (32,9 °C), a média das mínimas mais alta (24,2 °C), 124 noites ≥ 25 °C (os outros
  anos ficam entre 1 e 60) e umidade alta nos meses secos. Máxima baixa, mínima alta e umidade
  alta juntas lembram abrigo do sensor sujo ou sensor degradado, não clima. O ano passa nos
  testes de cobertura e de faixa, então entra nas médias; a tendência das noites quentes fica
  inutilizável por causa dele. 2008 tem um desenho parecido, mais fraco.
- **Trocas de sensor e manutenção** não estão documentadas nos arquivos públicos do INMET.
  Saltos de nível podem ser instrumentais.
- **Mudança de patamar desde 2019–2020.** A estação passou a medir máximas cerca de 0,9 °C
  acima do ERA5. A causa não está documentada; os anos recentes, incluindo 2026, devem ser lidos
  com isso em mente.
- **A reanálise não substitui a estação.** O ERA5 tem grade de 28 km e suaviza os extremos: não
  serve para contar dias de 40 °C nem noites ≥ 25 °C, e acompanha mal as mínimas mensais.
- **Estação dentro da cidade.** A A312 fica em área urbana; parte de qualquer aquecimento pode
  ser da cidade crescendo em volta (ilha de calor), não do clima regional.
- **Série curta para clima.** O normal climatológico usa 30 anos. A estação convencional de
  Teresina (82578) cobre 1961–2024, mas com 8 anos seguidos sem dado (1968–1975), a máxima parando
  em 2021 e mínimas com degraus contra o ERA5 (ver acima).
- **Coleta contínua é outra fonte.** A OpenWeatherMap mistura modelo e estações próprias para o
  centro da cidade; serve para mostrar o presente, não para emendar na série do INMET.

## Próximos passos que melhorariam a resposta

- Repetir a análise a cada ano: com 3 a 5 anos a mais, o intervalo das máximas deve estreitar o
  bastante para uma conclusão.
