# Decisões técnicas

Formato: data, decisão, motivo, alternativas consideradas.

## 2026-12-12 — `convencional.json` gerado uma vez e versionado, fora da atualização mensal

- **Decisão:** o comando `clima-teresina convencional` roda localmente e o `painel/public/dados/convencional.json` vai para o git. Ele não entra no `tudo` nem no `atualizar-historico.yml`; o CSV do BDMEP fica em `data/raw/bdmep/` (fora do git), com o passo a passo do pedido em `docs/dados.md`.
- **Motivo:** o BDMEP entrega os dados por um link enviado por e-mail, sem URL estável para o Actions baixar, e a estação foi fechada (último dado em 2024-12-07), então a série não muda mais. As comparações com a A312 e o ERA5 usam só anos até 2024, que também não mudam.
- **Alternativas:** versionar o CSV (890 KB) para o Actions recalcular tudo todo mês (recalcularia números que não mudam e põe dado bruto no git, contra a regra do projeto); automatizar o pedido pelo formulário do BDMEP (depende de ler a caixa de e-mail).

## 2026-12-12 — Regras de qualidade e cobertura da estação convencional

- **Decisão:** mesmas faixas físicas da A312 (`qualidade.FAIXAS`), máxima menor que a mínima descarta as duas, mês válido com 80 % dos dias **por variável** (a máxima acaba em 2021 e a mínima vai até 2024), ano válido com 10 meses válidos, dias de 40 °C e noites de 25 °C só com setembro a novembro válidos e contagem escalada pela cobertura do mês, médias anuais por climatologia + anomalia média. O viés contra o ERA5 é medido por década e chamado de estável se variar até 0,5 °C entre décadas com pelo menos 365 dias.
- **Motivo:** usar as regras da A312 deixa as duas estações comparáveis; a cobertura por variável aproveita as mínimas de 2022–2024 sem inventar máximas. O viés por década é o jeito mais simples de achar degraus de instrumento numa série de 60 anos sem metadados de troca.
- **Alternativas:** exigir as duas temperaturas no mesmo dia (perderia 3 anos de mínimas); corrigir os degraus das mínimas por homogeneização (fora do escopo; a análise só avisa que a tendência das mínimas não é confiável).

## 2026-12-12 — Coleta horária fica com buracos, documentados

- **Decisão (do Guilherme):** aceitar os buracos da coleta em vez de trazer um agendador externo. O `coleta.yml` continua nos minutos 17 e 47 com a guarda da hora corrente (não custa nada quando não dispara); a limitação foi para o README e o rodapé do painel deixou de prometer leitura de hora em hora.
- **Motivo:** nas ~10,5 h depois da mudança de 2026-12-11 (PRO-24), nenhuma das ~21 execuções agendadas rodou; somando desde 2026-12-10, foi 1 de ~56. O cron do GitHub é de melhor esforço e não há saída gratuita dentro do GitHub. As alternativas exigem conta nova ou guardar um token do GitHub fora daqui, e a coleta é complemento do histórico do INMET, não a base da análise.
- **Alternativas:** cron-job.org ou parecido chamando `workflow_dispatch` (conta nova e token fora daqui); cron do Cloudflare Workers ou do Google Cloud Scheduler (mesma ideia, conta ou projeto em outro provedor); cron da Vercel (no plano Hobby, no máximo uma vez por dia).

## 2026-12-12 — Agente com `gpt-6.1-terra` e `gpt-6-luna` no lugar do `gpt-5-mini` e do `gpt-5-nano`

- **Decisão:** os modelos permitidos passam a ser `gpt-6.1-terra` (padrão, "mais preciso") e `gpt-6-luna` ("mais barato"), com `reasoning.effort` `low` como antes. O custo passa a contar a escrita em cache (`usage.input_tokens_details.cache_write_tokens`). A reserva por pergunta da interface deixou de ser um número fixo e é calculada da tabela de preços: 8 chamadas com 15 000 tokens de entrada cobrados como escrita em cache e 2 500 de saída no modelo mais caro (US$ 0,25).
- **Motivo:** a OpenAI aposentou o `gpt-5-mini` e o `gpt-5-nano` em 2026-12-11 (404). A página de descontinuações indica o `gpt-6.1-terra` e o `gpt-6-luna` como substitutos. Os dois não aparecem em `GET /v1/models` desta chave, mas respondem pela Responses API com function calling (conferido em 2026-12-12). Preços por milhão de tokens (entrada / leitura de cache / escrita de cache / saída): terra 1,00 / 0,05 / 1,25 / 5,00; luna 0,10 / 0,01 / 0,125 / 0,50. A partir do GPT-5.6 a OpenAI cobra a escrita em cache de 30 minutos (1,25× a entrada), que fica ligada por padrão; sem esse termo o custo registrado ficaria abaixo do cobrado.
- **Alternativas:** `gpt-5.4-mini` (0,75 / 4,50) e `gpt-5.4-nano` (0,20 / 1,25), sugeridos na tarefa por aparecerem na lista da chave: o nano já está marcado como descontinuado (desligamento em 2027-04-01) e custa o dobro do luna. `gpt-5.6-luna` (0,20 / 1,20): também na lista, mas não é o substituto indicado e custa mais. A avaliação não foi refeita nos modelos novos (decisão do Guilherme em 2026-12-11); os números de `docs/agente.md` são dos modelos antigos.

## 2026-12-11 — Coleta com duas tentativas por hora e guarda da hora corrente

- **Decisão:** o `coleta.yml` roda nos minutos 17 e 47. Antes de chamar a API, `coletar` confere se já há leitura com `extraido_em` na hora corrente; se houver, sai sem chamar a OpenWeatherMap e sem gravar. `clima-teresina coletar --forcar` ignora a guarda.
- **Motivo:** em 2026-12-11, cerca de 36 horas depois de o workflow entrar no ar, só 1 das ~35 execuções agendadas tinha rodado (2026-12-11 04:27 UTC), e o `atualizar-historico.yml` do dia 10 às 11:41 UTC rodou com 17 horas de atraso. A tabela `leituras` tinha 3 leituras desde 2026-12-10. O GitHub descarta ou atrasa crons de repositórios com pouca atividade; uma segunda tentativa por hora cobre parte das perdas. A guarda mantém uma leitura por hora (o `observado_em` da OpenWeatherMap muda a cada ~10 minutos, então a chave da tabela não bastaria para absorver as duplicatas) e não gasta chamadas da API.
- **Custo:** cada execução conta como 1 minuto de Actions (arredondado para cima). Com o repositório privado, 2 por hora dão cerca de 1.440 dos 2.000 minutos gratuitos do mês, e o `ci.yml` (dois jobs por push) soma algumas centenas: num mês de muitos pushes a cota privada pode estourar. Quando o repositório ficar público (definição de pronto), os minutos deixam de contar. Por isso não foram 3 ou 4 tentativas por hora.
- **Alternativas:** agendador externo gratuito chamando `workflow_dispatch` (cron-job.org e parecidos exigem conta nova e um token do GitHub guardado fora daqui; fica para o Guilherme decidir se a medição dos próximos dias não chegar a 20 leituras por dia); cron da Vercel (no plano Hobby roda no máximo uma vez por dia); `pg_cron` com extensão HTTP no Neon (põe a chave da API dentro do banco).

## 2026-12-09 a 2026-12-11 — Decisões do agente texto → SQL herdadas do antigo `pergunte-aos-dados`

O agente veio desse projeto (PRO-21), apagado em 2026-12-11 (PRO-26). As decisões abaixo continuam valendo no código daqui; as que só serviam lá (recorte A312 2015–2024, fonte justiça, publicação no Streamlit Community Cloud) ficaram de fora.

- **SDK da OpenAI direto (Responses API), sem LangChain.** Laço próprio de function calling sobre `client.responses.create`, com `previous_response_id` encadeando os passos e o modelo atrás de um `Protocol` para os testes. São poucas ferramentas e um laço curto; assim o teto de passos, os tokens e o custo ficam sob controle. LangChain/LangGraph esconderia o uso de tokens.
- **Segurança do SQL em camadas.** No DuckDB, `extract_statements` precisa devolver exatamente um `SELECT`; a conexão é `read_only`, com `enable_external_access=false`, sem autoinstalar extensões e com `lock_configuration=true`; resultado cortado em 200 linhas e `interrupt()` após 10 s. Filtro por expressão regular é frágil (comentários, CTEs). Efeito aceito: `PIVOT` é classificado como `MULTI` e fica bloqueado. No Postgres (Neon), o validador tira strings, dollar quoting e comentários numa varredura só e recusa `U&"..."`: com substituições em sequência, `SELECT '--' || pg_sleep(5)` passava, e `U&"\0070g_sleep"(1)` vira `pg_sleep`.
- **Acurácia de execução com "contém os valores".** A pergunta conta como certa quando cada linha da referência tem seus valores na linha correspondente do resultado (colunas a mais aceitas; tolerância de 0,05 ou 0,1%). Comparar o texto do SQL não serve e exigir a tabela idêntica pune contexto útil; juiz com LLM é mais caro e menos reprodutível.
- **Esquema completo no prompt como estratégia padrão.** O dicionário vai nas instruções e as ferramentas são só `executar_sql` e `responder`; a estratégia `ferramentas` (descobrir o esquema com `listar_tabelas`/`descrever_tabela`) fica para comparação. Economiza passos e latência.
- **Convenções no dicionário.** "Mês mais quente" = maior `temp_media`; "dia de chuva" = `chuva_mm >= 1`. Entraram depois de ver os dois modelos errarem as mesmas perguntas por falta da regra, não por SQL errado; a tabela antes × depois registra as duas rodadas. Aceitar `> 0` como gabarito alternativo de chuva mudaria a trave depois do resultado.
- **Funções proibidas mesmo em transação somente leitura.** A transação `READ ONLY` do Postgres não impede `pg_terminate_backend` nem `pg_sleep`; por isso o validador procura chamadas de função perigosas além de travar a transação.
- **Três rodadas por configuração.** Uma rodada só é ruidosa (o `gpt-5-nano` variou de 88% a 98% entre rodadas iguais); reporta-se média e faixa.
- **Prompt v2 como versão opcional.** As regras novas, os exemplos e a verificação ficam atrás de `versao="v2"`, e a v1 continua reproduzível, para a comparação antes × depois usar o mesmo gabarito.
- **Comparação de estratégias com o prompt v2 nas duas**, para que a única variável seja onde o esquema aparece.
- **Ajustes no gabarito reaplicados às rodadas antigas** (`recorrigir`), sem chamar o modelo, e sem mudar o gabarito para aceitar respostas que só apareceram depois de ver o resultado.
- **Dois limites de uso na interface.** Perguntas por sessão e teto de gasto diário somado entre sessões, em memória do processo. Recarregar a página zera a sessão; o teto global protege a chave mesmo assim. O contador zera se o processo reiniciar. (As variáveis `PERGUNTE_*` da interface mantêm o prefixo antigo.)
- **Argumentos inválidos devolvidos ao modelo.** Chamada de ferramenta com JSON cortado ou inválido recebe um erro como resposta e o modelo tenta de novo, em vez de levantar exceção (que perdia a contagem de tokens já cobrados).

## 2026-12-11 — Avaliação com um conjunto único de perguntas e gabarito ao vivo no Neon

- **Decisão:** um só `avaliacao/perguntas.yaml`, com o campo opcional `fonte: neon` nas perguntas sobre `leituras`; `avaliar` usa a fonte `neon` por padrão e recalcula o gabarito antes de cada rodada. Os SQLs de referência rodam nos dois bancos (`::numeric`, `NULLS LAST` explícito, aliases em subconsultas). Quando o modelo segue uma convenção do dicionário que o gabarito não seguia (anos válidos), as duas leituras são aceitas em `sql_alternativos`.
- **Motivo:** só o Neon tem as quatro tabelas; o histórico é o mesmo nas duas fontes, então uma pergunta serve para ambas. No Postgres os nulos vêm primeiro em `ORDER BY ... DESC` e no DuckDB por último; sem `NULLS LAST` o gabarito mudava de banco para banco.
- **Alternativas:** dois arquivos de perguntas como no pergunte-aos-dados (duplicava o histórico); avaliar só no DuckDB local (deixaria a coleta recente sem avaliação).

## 2026-12-11 — Interface do agente em Streamlit, só local, com seletor local/Neon

- **Decisão:** `streamlit_app.py` na raiz com a lógica testável em `agente/interface.py`; `streamlit` e `pandas` entram nas dependências principais. O seletor de base escolhe entre `local` (padrão) e `neon`, que só aparece quando `DATABASE_URL` está no ambiente. Os tetos `PERGUNTE_LIMITE_SESSAO` e `PERGUNTE_TETO_DIARIO_USD` vieram do pergunte-aos-dados.
- **Motivo:** a interface não vai para a Vercel (a chave da OpenAI ficaria exposta a qualquer um com o link), então basta o `uv run --env-file .env streamlit run streamlit_app.py`. As perguntas sobre a coleta recente só têm resposta no Neon.
- **Alternativas:** grupo de dependências opcional (o comando do critério de aceite teria de mudar); publicar no Streamlit Community Cloud (fora do escopo e expõe a chave).

## 2026-12-11 — Agente lê um DuckDB materializado com as mesmas tabelas do Neon

- **Decisão:** `preparar-agente` grava `data/processed/agente.duckdb` com `diario`, `mensal` e `anual` gerados pelos SELECTs de `exportar_neon.TABELAS`; o agente abre esse arquivo em modo somente leitura. Um único `dicionario.yaml` descreve as duas fontes, com `leituras` marcada como só do Neon e as dicas de SQL separadas por banco.
- **Motivo:** o executor seguro do agente bloqueia leitura de arquivos externos (`read_parquet`, `read_csv`), então não pode montar as views sobre o Parquet na hora. Com as mesmas tabelas nas duas fontes, o dicionário e a avaliação servem para ambas.
- **Alternativas:** views sobre o Parquet (exigiria liberar acesso a arquivos no executor); manter o banco antigo do pergunte-aos-dados com `clima_horario` e `clima_diario` (duplicava o download e o tratamento do INMET).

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
- **Motivo:** o agente texto → SQL (na época o `pergunte-aos-dados`, hoje a fonte `neon` de `agente/`) gera SQL a partir do esquema; os comentários dizem ao modelo que só dias, meses e anos válidos entram em médias. O upsert mantém a tabela consultável durante a carga e não derruba views ou permissões que outro projeto crie em cima dela (um `drop` + `create` derrubaria). O horário (cerca de 190 mil linhas) fica de fora: o plano pede as tabelas diárias e o Neon gratuito tem 0,5 GB.
- **Alternativas:** `truncate` + insert (também atômico, mas reescreve tudo a cada carga); exportar o Parquet horário (ocuparia espaço sem uso previsto).

## 2026-12-10 — Atualização mensal do histórico pelo Actions, publicação pelo Git da Vercel

- **Decisão:** `atualizar-historico.yml` roda no dia 10 de cada mês (e sob demanda): `tudo`, `exportar-neon` e, se os agregados mudaram além da data de geração (`git diff -I`), commit com o `GITHUB_TOKEN`. O projeto da Vercel passou a ter a raiz em `painel/` e publica a cada push na `main`, então o commit do robô republica o painel sem token da Vercel no GitHub.
- **Motivo:** o INMET republica o zip do ano corrente no começo do mês; o download só pega o CSV de Teresina (cerca de 30 MB no total), então refazer tudo do zero no runner leva cerca de um minuto e dispensa cache de dados. A integração com o Git já existia, mas os builds falhavam porque a raiz era `.`.
- **Alternativas:** guardar um token da Vercel como segredo e publicar pelo CLI (mais um segredo para girar); cron anual (o ano corrente ficaria até 11 meses defasado); commit sem checar mudança (um commit vazio de sentido por mês).

## 2026-12-10 — Reanálise ERA5 pela API histórica do Open-Meteo, em blocos de 10 anos

- **Decisão:** baixar a série diária do ERA5 e do ERA5-Land desde 1940 para o ponto da A312 pela
  API histórica do Open-Meteo, com as variáveis já agregadas no fuso de Teresina, em blocos de 10
  anos civis com 30 s de pausa entre eles e novas tentativas com espera dobrando em 429 e 5xx. O
  resultado fica num Parquet único (`data/processed/era5/diario.parquet`, fora do git).
- **Motivo:** é gratuita e sem chave; o plano gratuito conta cada 14 dias × 10 variáveis como uma
  chamada, e a série inteira (~2.300 chamadas) cabe nos limites por minuto e por dia em uns 5
  minutos. Pedir os dois modelos juntos custa o mesmo que um.
- **Alternativas:** o CDS do Copernicus (exige conta e fila, e entrega a grade em NetCDF);
  NASA POWER (gratuita, mas é MERRA-2, com grade de 0,5°).

## 2026-12-10 — ERA5 como modelo principal; ERA5-Land só na validação

- **Decisão:** o ERA5 (0,25°) é o usado no preenchimento e nas tendências longas; o ERA5-Land
  (0,1°) aparece só na tabela de validação.
- **Motivo:** contra a A312 o ERA5 erra menos nas máximas (viés +0,27 °C e REQM 1,30, contra
  +0,97 e 1,83 do ERA5-Land) e acompanha melhor as mínimas (r diário 0,55 contra 0,34). A grade
  mais fina do ERA5-Land não ajudou neste ponto.
- **Alternativas:** a média dos dois (mistura dois vieses diferentes sem ganho claro).

## 2026-12-10 — Preenchimento de meses inválidos com ERA5 + viés mensal do mesmo período

- **Decisão:** na série `mensal_preenchido`, o mês válido da A312 fica como está; o mês inválido
  vira a média mensal do ERA5 somada ao viés médio (estação − ERA5) daquele mês do ano, calculado
  separadamente antes e depois de 2019-01-01. A origem de cada mês (`inmet` ou `era5`) fica
  marcada. Dias de 40 °C e noites ≥ 25 °C **não** são preenchidos.
- **Motivo:** o viés varia com a estação do ano (a reanálise suaviza mais os extremos no período
  seco) e muda de patamar no fim da década de 2010, quando o cadastro da A312 passou a informar
  outras coordenadas. Corrigir por um viés único deslocaria os meses preenchidos. Contagens de
  extremos não são preenchíveis porque o ERA5 achata as máximas: quase nunca passa de 40 °C.
- **Alternativas:** regressão linear estação × ERA5 por mês (mais parâmetros para o mesmo
  ganho, com 10 a 20 pares por mês); preencher dia a dia (o erro diário do ERA5 nas mínimas é
  grande, r = 0,55).

## 2026-12-10 — Correlação das anomalias mensais como métrica de validação

- **Decisão:** além de viés, REQM e correlação diária, a validação mede a correlação entre as
  anomalias mensais (mês menos a média daquele mês do ano) da estação e do ERA5, só com meses
  válidos.
- **Motivo:** a correlação diária é inflada pelo ciclo anual, que os dois lados acertam
  trivialmente. Para preencher lacunas o que importa é a reanálise acertar quando um mês foi
  mais quente ou mais frio que o normal.
- **Alternativas:** só a correlação diária (enganosamente alta).
