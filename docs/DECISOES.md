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

## 2026-12-10 — Tendência por regressão linear com correção de autocorrelação

- **Decisão:** tendência por década com mínimos quadrados e IC de 95% pela t de Student, sobre as séries anuais (só anos válidos) e sobre as anomalias mensais. Quando os resíduos têm autocorrelação de defasagem 1 positiva (r), o erro padrão é inflado pelo tamanho efetivo da amostra n(1 − r)/(1 + r) e os graus de liberdade caem junto (Santer et al., 2000). Sem SciPy/statsmodels: a fórmula é curta e está testada contra contas feitas à mão.
- **Motivo:** a revisão mediu r = 0,74 nas anomalias mensais; sem a correção, a tendência das máximas (+0,50 °C/década) parecia significativa ([+0,20; +0,80]) e o painel diria "sim" com mais certeza do que os dados permitem. Corrigido, o intervalo vai de −0,28 a +1,28. Nas séries anuais com lacunas (2010, 2011, 2014 e 2020 fora), r é calculado entre anos válidos consecutivos, uma aproximação.
- **Consequência:** com 12 a 14 anos válidos nenhuma tendência é significativa a 95%. O painel mostra a estimativa, o intervalo e diz que ainda não dá para cravar.
- **Alternativas:** Mann-Kendall com inclinação de Sen (mais robusto a outliers, mais difícil de explicar); IC ingênuo com ressalva em texto (enganaria quem lê só o número).

## 2026-12-10 — Médias anuais por anomalia e contagens escaladas pela cobertura

- **Decisão:** a média anual das máximas, mínimas e médias é a climatologia anual somada à anomalia média dos meses válidos do ano. As contagens (dias ≥ 40 °C, noites ≥ 25 °C) somam, para cada mês válido, a contagem × dias do mês ÷ dias válidos; meses inválidos entram com a contagem bruta.
- **Motivo:** um ano válido pode ter até 2 meses inválidos, quase sempre da estação chuvosa (mais fria); a média direta dos dias esquentava 2012, 2013, 2019 e 2022 em 0,2 a 0,3 °C. E um ano com 20% de dias faltando contava menos dias quentes só por falta de dados.
- **Alternativas:** exigir 12 meses válidos (sobrariam 5 anos); preencher com reanálise.

## 2026-12-10 — Coleta: commit da leitura antes da cópia do legado

- **Decisão:** a leitura da hora é gravada e confirmada antes de copiar `public.clima_atual`; a cópia roda num savepoint e, se falhar, só gera um aviso. Erros do banco e da API viram `ErroColeta` com mensagem curta, e a chave é mascarada se a API a ecoar.
- **Motivo:** apontado na revisão: uma linha com nulo no legado desfaria a leitura nova toda hora.

## 2026-12-10 — Coleta no GitHub Actions a cada hora, no minuto 17

- **Decisão:** workflow `coleta.yml` com `cron: "17 * * * *"` e `workflow_dispatch`, segredos `DATABASE_URL` e `OPENWEATHER_API_KEY`, tabela `clima_teresina.leituras` com chave `(id_cidade, observado_em)` e a resposta bruta em `jsonb`. A consulta usa latitude e longitude (forma recomendada pela API).
- **Motivo:** o início da hora é o horário mais congestionado do agendador do GitHub. A chave pelo horário da observação torna a carga idempotente: se a API ainda devolver a mesma observação, nada é duplicado. O repositório é privado, então cada execução gasta 1 minuto da cota gratuita de 2.000 por mês (cerca de 720 por mês só com a coleta).
- **Alternativas:** Vercel Cron (plano gratuito só permite execução diária); manter o Airflow no PC (o motivo da parada do projeto anterior).

## 2026-12-10 — Exportação para o Neon por COPY + upsert, com comentários em português

- **Decisão:** `exportar-neon` grava `clima_teresina.diario`, `mensal` e `anual` numa única transação: COPY para uma tabela temporária, `insert ... on conflict do update` na final e `delete` das chaves que sumiram. Toda tabela e coluna recebe `comment on` em português, com as regras de validade.
- **Motivo:** o `pergunte-aos-dados` gera SQL a partir do esquema; os comentários dizem ao modelo que só dias, meses e anos válidos entram em médias. O upsert mantém a tabela consultável durante a carga e não derruba views ou permissões que outro projeto crie em cima dela (um `drop` + `create` derrubaria). O horário (cerca de 190 mil linhas) fica de fora: o plano pede as tabelas diárias e o Neon gratuito tem 0,5 GB.
- **Alternativas:** `truncate` + insert (também atômico, mas reescreve tudo a cada carga); exportar o Parquet horário (ocuparia espaço sem uso previsto).

## 2026-12-10 — Atualização mensal do histórico pelo Actions, publicação pelo Git da Vercel

- **Decisão:** `atualizar-historico.yml` roda no dia 10 de cada mês (e sob demanda): `tudo`, `exportar-neon` e, se os agregados mudaram além da data de geração (`git diff -I`), commit com o `GITHUB_TOKEN`. O projeto da Vercel passou a ter a raiz em `painel/` e publica a cada push na `main`, então o commit do robô republica o painel sem token da Vercel no GitHub.
- **Motivo:** o INMET republica o zip do ano corrente no começo do mês; o download só pega o CSV de Teresina (cerca de 30 MB no total), então refazer tudo do zero no runner leva cerca de um minuto e dispensa cache de dados. A integração com o Git já existia, mas os builds falhavam porque a raiz era `.`.
- **Alternativas:** guardar um token da Vercel como segredo e publicar pelo CLI (mais um segredo para girar); cron anual (o ano corrente ficaria até 11 meses defasado); commit sem checar mudança (um commit vazio de sentido por mês).
