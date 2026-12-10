# Decisões técnicas

Formato: data, decisão, motivo, alternativas consideradas.

## 2026-12-09 — Baixar só o CSV de Teresina lendo o zip por HTTP Range

- **Decisão:** abrir os zips anuais do INMET remotamente (`ArquivoHttp`) e baixar apenas o diretório central e o membro da A312.
- **Motivo:** cada zip tem de 50 a 120 MB com todas as estações; o CSV de Teresina tem menos de 1 MB. O servidor aceita `Range`, então a carga completa (23 anos) baixa uns 30 MB em vez de 2 GB e roda em segundos, inclusive no GitHub Actions.
- **Alternativas:** baixar o zip inteiro e descartar (lento, gasta banda); usar a API do INMET (`apitempo.inmet.gov.br`, exige token e tem limites).

## 2026-12-09 — Idempotência pelo CRC-32 do zip

- **Decisão:** um ano só é baixado de novo quando o CRC-32 do membro no zip difere do CRC do arquivo local. O `manifesto.json` registra origem, CRC e datas.
- **Motivo:** o INMET republica o ano corrente todo mês; o CRC já vem no diretório central, então a checagem custa uma requisição pequena.
- **Alternativas:** `ETag`/`Last-Modified` do zip (mudam quando qualquer estação muda, gerando downloads à toa).

## 2026-12-09 — Parquet particionado pelo ano local, colunas reconhecidas pelo nome

- **Decisão:** um Parquet por ano em `data/processed/horario/ano=AAAA/`, com o ano no fuso `America/Fortaleza`; colunas mapeadas por palavras-chave do cabeçalho normalizado.
- **Motivo:** as análises são todas no horário local; o layout mudou em 2019 e pode mudar de novo, e o mapeamento por nome sobrevive a reordenações e pequenas mudanças de grafia.
- **Alternativas:** particionar pelo ano do arquivo (mistura as 3 primeiras horas de janeiro com o ano anterior); ler por posição (quebra em silêncio se o INMET mudar a ordem).

## 2026-12-09 — O registro horário do INMET marca o fim do intervalo

- **Decisão:** na view `horario` cada registro é atribuído à hora em que o intervalo **começa** (`data_hora_local - 1h`): o registro das 00h vai para as 23h do dia anterior. Diários, mensais e anuais usam esse dia de referência (`dia`).
- **Motivo:** chuva, radiação e as máximas e mínimas "na hora anterior" se referem à hora que termina no horário do registro. Sem o ajuste, a última hora de cada dia cairia no dia seguinte.
- **Alternativas:** usar a data local do registro (desloca uma hora de chuva e de extremos por dia); dia meteorológico 12 UTC–12 UTC da OMM (difícil de explicar num painel para o público).

## 2026-12-09 — Regras de qualidade e de cobertura

- **Decisão:** regras simples e documentadas em `docs/qualidade.md`: faixas físicas, subida de 8 °C ou mais numa hora, máxima da hora 4 °C acima das leituras instantâneas, mínima 6 °C abaixo, pluviômetro zerado. Valor reprovado vira nulo só na view; o Parquet fica intacto. Dia válido com 20 horas, incluindo madrugada e tarde; mês válido com 80% dos dias; ano válido com 80% dos dias e 10 meses válidos; contagem de dias de 40 °C exige setembro a novembro completos.
- **Motivo:** 2020 e 2024 perderam noites inteiras (a mínima ficaria alta demais sem a exigência da madrugada); quedas de 8 a 10 °C numa hora são comuns em pancadas de chuva e não podem ser marcadas; todos os dias de 40 °C da série caem entre setembro e dezembro, e quase todos em setembro a novembro.
- **Alternativas:** regra 3/5 da OMM para meses (mais rígida; derrubaria quase todos os anos antes de 2015); preencher lacunas com reanálise ERA5 (é um extra do plano, fica para depois e como comparação, não como substituição silenciosa).

## 2026-12-10 — Médias de período por climatologia mais anomalia

- **Decisão:** a média do B-R-O-BRÓ (setembro a dezembro) e da umidade mínima nos meses secos (julho a outubro) de cada ano é a climatologia do período somada à anomalia média dos meses válidos daquele ano, exigindo 3 dos 4 meses. O mês mais quente só é apontado em anos com setembro a novembro válidos.
- **Motivo:** dezembro é cerca de 1,6 °C mais frio que setembro a novembro, e julho é 12 pontos de umidade mais úmido que setembro. Com a média simples, anos sem dezembro (2008, 2009, 2021, 2026) saíam mais quentes só pela falta do mês frio. Em 2024, com 6 meses válidos, o "mês mais quente" saía janeiro.
- **Alternativas:** exigir os 4 meses (perderia 4 dos 14 anos); preencher com reanálise (fica para o extra do ERA5).

## 2026-12-10 — Tendência por regressão linear simples, com ressalva

- **Decisão:** tendência por década com mínimos quadrados e IC de 95% pela t de Student, sobre as séries anuais (só anos válidos) e sobre as anomalias mensais. Sem dependência de SciPy/statsmodels: a fórmula é curta e está testada contra contas feitas à mão.
- **Motivo:** é o que o plano pede e é fácil de explicar no painel. A série anual tem só 12 a 14 anos, então os intervalos são largos.
- **Ressalva:** as anomalias mensais são autocorrelacionadas (um mês quente puxa o seguinte), então o IC da regressão mensal é otimista; o painel e a análise tratam esse resultado como indício, não como prova.
- **Alternativas:** Mann-Kendall com inclinação de Sen (mais robusto a outliers, mas mais difícil de explicar); correção de autocorrelação por tamanho efetivo de amostra (pode entrar depois).
