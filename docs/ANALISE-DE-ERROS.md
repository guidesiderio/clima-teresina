> **Nota histórica:** Medido no projeto pergunte-aos-dados, na base antiga (A312 2015–2024 e Neon em 2026-12-11); não comparável diretamente com a base unificada.

# Análise de erros e rodada de melhoria (2026-12-10)

## Ponto de partida

Na primeira avaliação (2026-12-09, 30 perguntas, uma rodada) o `gpt-5-mini` acertou 30/30 e o
`gpt-5-nano` 27/30. Um 100% numa rodada só diz pouco: o conjunto estava fácil demais para
separar os modelos e uma rodada única é ruidosa. Antes de mexer no agente, mudei a forma de
medir:

1. **Mais 12 perguntas difíceis** (q31–q42, total 42): ilhas e lacunas (maior sequência de dias
   sem chuva), subconsultas, percentuais, agregação em dois níveis e duas **armadilhas de
   dados com lacunas** (categoria `lacunas`): em 2020 e em janeiro de 2021 quase todos os dias
   só têm as horas do dia medidas, então a média de temperatura sai inflada. Sem cuidado, 2020
   vira "o ano mais quente" e janeiro vira "o mês mais quente de 2021".
2. **Três rodadas por configuração**, com média e faixa (`avaliar --repeticoes 3`, `resumo`).
   Com 42 perguntas, cada pergunta vale 2,4 pontos percentuais.
3. **Gabarito revisado** onde ele punia respostas certas: mês pelo nome (`'novembro'` = 11) e,
   na q14 ("qual ano foi mais quente, 2015 ou 2016?"), devolver os dois anos em ordem. As
   rodadas antigas foram recorrigidas com `pergunte-aos-dados recorrigir` (hoje `clima-teresina recorrigir`) (só a q14 de uma
   rodada mudou).

## Linha de base (prompt v1): 95% no mini, 93% no nano

15 erros em 252 respostas (6 rodadas × 42 perguntas):

| Tipo de erro | Erros | Exemplo |
|---|---|---|
| Média inflada por dias parciais | 11 | q42: "ano mais quente" → 2020 (30,1 °C, só horas do dia medidas). Certo: 2016 |
| Convenção ignorada | 1 | q05 (nano): dia de chuva com `> 0` em vez de `>= 1` mm → 132 dias em vez de 90 |
| Coluna inventada | 1 | q07 (nano): `temperatura_max_celsius`; o SQL final não roda |
| Pergunta sem resposta tratada como respondida | 1 | q30 (nano): rodou SQL para "amanhã" e marcou que achou resposta |
| Filtro desnecessário | 1 | q32 (nano): filtrou dias completos para umidade e mudou a proporção |

A causa dominante é clara: **os dois modelos ignoram a observação sobre lacunas** que já
estava no dicionário. O `gpt-5-mini` errou q41 e q42 em 3 de 3 rodadas; o nano em 5 de 6. A
informação estava no prompt, mas como fato solto ("2020 só tem parte das horas"), sem dizer o
que fazer com ele.

## O que mudou na v2 (`--versao v2`)

Três mudanças, todas em `dicionario.yaml` e `agente.py`, ativadas por `--versao v2` para a
v1 continuar reproduzível:

1. **Dicionário com regras acionáveis** (`observacoes_v2`): "para média ou ranking de
   temperatura entre meses ou anos, use só dias completos (`horas_com_temperatura = 24`)";
   "máximas, chuva e contagens usam todos os dias"; convenção de dia chuvoso reforçada; usar a
   coluna `hora`; não inventar colunas; perguntas sem resposta não rodam SQL.
2. **Quatro exemplos resolvidos (few-shot)** com perguntas que **não** estão no conjunto de
   avaliação (umidade de março de 2016, mês menos quente de 2022, dias de chuva de março de
   2016, umidade às 6h).
3. **Verificação do resultado** no código:
   - avisos devolvidos ao modelo junto com o resultado do SQL: resultado vazio, só nulos, ou
     média de `temperatura_media_c` em `clima_diario` sem filtrar dias completos;
   - se o modelo chama `responder` com um SQL que não roda, a resposta é recusada uma vez e o
     erro volta para ele corrigir;
   - um passo de checagem no fim das instruções (convenções, lacunas, SQL citado = SQL
     executado).

## Resultado: 95% → 99% no mini, 93% → 96% no nano

| Configuração | Acurácia (3 rodadas) | Custo por rodada | Latência mediana |
|---|---|---|---|
| gpt-5-mini · v1 | 95% (95%–95%) | US$ 0,058 | 7,7 s |
| gpt-5-mini · v2 | **99%** (98%–100%) | US$ 0,063 | 8,4 s |
| gpt-5-nano · v1 | 93% (88%–98%) | US$ 0,016 | 4,5 s |
| gpt-5-nano · v2 | **96%** (93%–98%) | US$ 0,019 | 4,9 s |

A categoria `lacunas` foi de 0% (mini) e 17% (nano) para 100% nos dois. O custo subiu cerca de
10% (prompt maior e alguns passos a mais por causa dos avisos). Tabela completa, por categoria
e por pergunta: [`avaliacao/historico/RESUMO.md`](../avaliacao/historico/RESUMO.md).

### Efeitos colaterais (o que a v2 piorou)

A regra de dias completos resolveu a armadilha, mas o nano passou a aplicá-la onde não devia:

- **q37** (nano, 1 de 3): filtrou dias completos também na contagem de máximas (152 em vez de
  153), contrariando a regra "máximas usam todos os dias".
- **q20** (nano, 1 de 3): para "hora mais quente do dia" montou uma consulta de dias completos
  e devolveu a hora média do pico (14,8 h) em vez da hora com maior média (15h).
- **q23** (mini 1 de 3, nano 1 de 3): "qual o mês mais quente em Teresina?" virou "novembro de
  2016", o mês-ano mais quente entre os dias completos. É uma leitura possível, mas o gabarito
  pede o mês do calendário (outubro); o exemplo few-shot "qual mês de 2022…" parece ter puxado
  o modelo para agrupar por ano e mês. Mantive como erro: mudar o gabarito depois de ver o
  resultado seria trapaça.
- **q12** (nano, 2 de 3): devolveu as duas somas e fez a subtração no texto (que está certa),
  contrariando a instrução de que o SQL já traga a resposta final.

Ou seja, no nano a v2 trocou erros de lacunas por erros de regra aplicada demais. No mini, o
ganho é quase limpo.

## Cuidados na leitura

- **Risco de sobreajuste.** As regras da v2 foram escritas depois de olhar os erros deste mesmo
  conjunto. Os exemplos few-shot não repetem perguntas da avaliação, mas a regra de dias
  completos foi motivada pelas q41 e q42. O ganho em `lacunas` mede se o agente segue a regra,
  não se ele descobriria sozinho a armadilha numa base nova. O certo seria um conjunto de
  validação separado, escrito antes da melhoria; fica como próximo passo.
- **Ruído.** Três rodadas de 42 perguntas: no nano, a faixa das rodadas v1 (88%–98%) se
  sobrepõe à da v2 (93%–98%). Só a melhora em `lacunas` é clara para os dois modelos; o resto
  da diferença no nano está dentro da variação.
- **Gabarito por execução.** Conta como certo quando os valores de referência aparecem no
  resultado do SQL. Isso pune um SQL que devolve as partes e deixa a conta para o texto (q12),
  mesmo com a resposta escrita certa. A métrica auxiliar "valores no texto" mostra esses casos.

## Custo desta análise

Rodadas de 2026-12-10 (6 da v1 + 6 da v2, 42 perguntas cada): **cerca de US$ 0,48** no total
(mini v1 US$ 0,17; nano v1 US$ 0,05; mini v2 US$ 0,19; nano v2 US$ 0,06; mais cerca de
US$ 0,01 de uma rodada do nano interrompida por um erro no corretor, já corrigido).
