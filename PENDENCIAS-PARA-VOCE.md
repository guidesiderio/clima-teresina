# Pendências para o Guilherme

Só o que depende dele, com passo a passo. Itens resolvidos saem daqui.

## (Opcional) Dados da estação convencional de Teresina (82578)

**O que falta:** a série da estação convencional, que vai até a década de 1960 e daria um
contexto muito mais longo que a automática A312 (só a partir de 2004-11-24, com 2025 inteiro
vazio).

**Por que depende de você:** os zips públicos do INMET só têm estações automáticas. Os dados
convencionais vêm do BDMEP, que pede cadastro com e-mail e manda o arquivo por e-mail.

**Passo a passo:**

1. Acesse <https://bdmep.inmet.gov.br/> e faça o cadastro (gratuito).
2. Peça os dados **diários** da estação **TERESINA (82578)**, período de 1961-01-01 até hoje,
   com temperatura máxima, temperatura mínima, temperatura média compensada, umidade relativa
   média e precipitação.
3. Quando chegar o e-mail, salve o CSV em `data/raw/bdmep/teresina_82578.csv` (a pasta
   `data/` fica fora do git) e anote em `docs/PROGRESSO.md` que o arquivo está lá. A próxima
   sessão escreve o parser e integra a série.

Sem isso o projeto segue normalmente com a A312 (e, como extra, com a reanálise ERA5).
