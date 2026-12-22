# Dados do INMET: formato dos arquivos de Teresina

Levantamento feito em 2026-12-09 com os arquivos baixados do portal. O código que lê esse
formato está em `src/clima_teresina/parser.py`.

## Origem

- Página: <https://portal.inmet.gov.br/dadoshistoricos>.
- Um zip por ano em `https://portal.inmet.gov.br/uploads/dadoshistoricos/<ANO>.zip`, de 2000 a
  2026. Cada zip traz todas as estações **automáticas** do país (de 6 arquivos em 2000 a 630 em
  2026) e pesa até 120 MB.
- O servidor aceita `Range: bytes=...`. Por isso o download abre o zip remotamente e busca só o
  diretório central (no fim do arquivo) e o CSV de Teresina: cerca de 1,5 MB por ano em vez de
  100 MB (`src/clima_teresina/remoto.py`).
- O ano corrente é republicado periodicamente (o zip de 2026 tinha `Last-Modified` de
  2026-12-04 e ia até 2026-11-30). O download compara o CRC-32 guardado no zip com o do arquivo
  local e só baixa de novo quando mudou.

## Estações de Teresina

Só existe a automática **A312 (TERESINA)**, fundada em 2004-11-24. Ela aparece nos zips de 2004
a 2026. Não há estação de Teresina nos zips de 2000 a 2003.

A estação **convencional** de Teresina (código OMM 82578), que tem séries desde a década de
1960, não está nesses zips: os dados convencionais ficam no BDMEP
(<https://bdmep.inmet.gov.br/>), que pede só um e-mail e manda por ele o link de confirmação e
depois o zip. O CSV diário (UTF-8, `;`, decimal com ponto, `null` nos faltantes, `;` sobrando no
fim da linha, cabeçalho `Chave: valor` antes da linha `Data Medicao;...`) é lido por
`convencional.py`.

### Como pedir a série da estação convencional

1. Em <https://bdmep.inmet.gov.br/>, peça os dados **diários** da estação **TERESINA (82578)**
   desde 1961-01-01, com ponto como separador decimal. Basta um e-mail, sem cadastro.
2. Salve o CSV recebido em `data/raw/bdmep/teresina_82578.csv`.
3. Depois de `processar` e `reanalise`, rode `uv run clima-teresina convencional`, que grava
   `painel/public/dados/convencional.json`.

### Arquivos da A312

Nome do arquivo dentro do zip: `INMET_NE_PI_A312_TERESINA_<DD-MM-AAAA>_A_<DD-MM-AAAA>.CSV`.
De 2004 a 2019 e em 2025 o arquivo fica numa pasta com o ano (`2019/INMET_...`); em 2020-2024 e
2026, na raiz do zip. O download procura pelo trecho `_A312_` no nome, em qualquer pasta.

## Estrutura do CSV

- Codificação latin-1, separador `;`, decimal com vírgula e às vezes sem o zero à esquerda
  (`,6` = 0,6), um `;` sobrando no fim de cada linha.
- 8 linhas de metadados (`CHAVE:;valor`): região, UF, estação, código, latitude, longitude,
  altitude e data de fundação. Depois, uma linha de cabeçalho e uma linha por hora.
- Horário em **UTC**. Teresina usa UTC-3 o ano todo (fuso `America/Fortaleza`), então
  `00:00 UTC` de 1º de janeiro ainda é 31 de dezembro às 21h no horário local.
- Um arquivo completo tem 8760 linhas (8784 em ano bissexto): o INMET lista todas as horas,
  mesmo as sem medição.

### Os dois layouts

| | 2004 a 2018 | 2019 em diante |
|---|---|---|
| Cabeçalho de data e hora | `DATA (YYYY-MM-DD);HORA (UTC)` | `Data;Hora UTC` |
| Exemplo de linha | `2005-05-13;20:00;0;999,6;...` | `2023/01/01;0000 UTC;0;1002,9;...` |
| Valor faltante | `-9999` | campo vazio |
| Metadado de fundação | `DATA DE FUNDAÇÃO (YYYY-MM-DD):;2004-11-24` | `DATA DE FUNDACAO:;24/11/04` |
| Radiação | `RADIACAO GLOBAL (KJ/m²)` | `RADIACAO GLOBAL (Kj/m²)` |

O parser não depende da posição das colunas: normaliza o nome (maiúsculas, sem acento) e
reconhece cada coluna por palavras-chave, então pequenas variações de grafia não quebram a
leitura. Colunas desconhecidas são ignoradas com aviso; faltar data, hora ou temperatura é erro.

### Colunas

| Cabeçalho no INMET | Coluna no Parquet | Unidade |
|---|---|---|
| PRECIPITAÇÃO TOTAL, HORÁRIO | `precipitacao_mm` | mm na hora |
| PRESSAO ATMOSFERICA AO NIVEL DA ESTACAO, HORARIA | `pressao_hpa` | hPa (mB) |
| PRESSÃO ATMOSFERICA MAX./MIN. NA HORA ANT. | `pressao_max_hpa`, `pressao_min_hpa` | hPa |
| RADIACAO GLOBAL | `radiacao_kj_m2` | kJ/m² na hora (vazio à noite) |
| TEMPERATURA DO AR - BULBO SECO, HORARIA | `temperatura_c` | °C, leitura no fim da hora |
| TEMPERATURA MÁXIMA/MÍNIMA NA HORA ANT. | `temperatura_max_c`, `temperatura_min_c` | °C, extremos da hora anterior |
| TEMPERATURA DO PONTO DE ORVALHO | `orvalho_c` | °C |
| TEMPERATURA ORVALHO MAX./MIN. NA HORA ANT. | `orvalho_max_c`, `orvalho_min_c` | °C |
| UMIDADE RELATIVA DO AR, HORARIA | `umidade_pct` | % |
| UMIDADE REL. MAX./MIN. NA HORA ANT. | `umidade_max_pct`, `umidade_min_pct` | % |
| VENTO, DIREÇÃO HORARIA | `vento_direcao_graus` | graus |
| VENTO, RAJADA MAXIMA | `vento_rajada_ms` | m/s |
| VENTO, VELOCIDADE HORARIA | `vento_velocidade_ms` | m/s |

Além delas o Parquet tem `estacao`, `data_hora_utc` (timestamp com fuso UTC),
`data_hora_local` e `data_local` (America/Fortaleza). A partição `ano=AAAA` é o ano **local**.

## Primeiro contato no DuckDB

O CSV bruto abre direto no DuckDB pulando as 9 primeiras linhas:

```sql
select column00 as data, column01 as hora, column07 as temp_c, column15 as umidade
from read_csv('data/raw/inmet/2023.csv', skip = 9, header = false, delim = ';',
              all_varchar = true, encoding = 'latin-1')
limit 3;
-- 2023/01/01 | 0000 UTC | 23,8 | 89
```

Depois do `clima-teresina processar`, a série inteira:

```sql
select ano, count(*) as horas, count(temperatura_c) as horas_com_temperatura
from read_parquet('data/processed/horario/*/*.parquet', hive_partitioning = true)
group by ano order by ano;
```

## Surpresas encontradas

- **2025 está vazio.** O arquivo existe, com as 8760 horas, mas todas as medições estão em
  branco. A estação ficou sem dados publicados o ano inteiro.
- **Coordenadas mudam em 2019.** Até 2018 o arquivo informa -5,0739 / -42,8069 e altitude
  74,36 m; de 2019 em diante, -5,0347 / -42,8014 e 75,23 m (cerca de 4,4 km ao norte). Pode ser
  mudança física da estação ou só correção do cadastro; o INMET não explica. Ver
  `docs/analise.md`.
- Anos com grandes lacunas: 2005 a 2007, 2011, 2020 e 2024 (detalhes em `docs/qualidade.md`).
- 2004 só tem as últimas semanas do ano, todas sem medição.
- Em algumas horas a umidade existe e a temperatura não (2026), então a cobertura é medida por
  variável.
