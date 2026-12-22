# Clima de Teresina

Teresina está mais quente? Este projeto responde com o histórico horário da estação automática do INMET na cidade (A312, desde 2004) e três fontes de apoio: a estação convencional do mesmo terreno (82578, de 1961 a 2024), a reanálise ERA5 (desde 1940) e a coleta do clima atual pela OpenWeatherMap.

É para quem quer ver a resposta num painel e para quem quer conferir os dados, o método e o código.

**Painel:** <https://clima-teresina.vercel.app>

## Resultados principais

Dados do INMET até 2026-11-30. Tendências por década, com intervalo de confiança de 95% entre parênteses:

| Série | Máximas | Mínimas |
|---|---|---|
| ERA5, desde 1961 | +0,29 °C (+0,17 a +0,41) | +0,16 °C (+0,06 a +0,26) |
| Estação convencional, 46 anos (máximas) e 41 anos (mínimas) válidos desde 1961 | +0,16 °C (+0,03 a +0,28) | +0,06 °C (−0,13 a +0,26) |
| Estação automática A312, desde 2005 | +0,5 °C (−0,3 a +1,3) | +0,0 °C (−0,4 a +0,5) |

- **Na escala de décadas, as máximas subiram**, tanto na reanálise quanto no termômetro da estação convencional. A série da A312 ainda é curta demais para confirmar isso sozinha.
- **2026 teve 25 dias com máxima de 40 °C ou mais** até novembro. O recorde anterior da A312 era de 11, em 2012.
- **Outubro foi o mês de máximas mais altas** em 10 dos 13 anos com setembro a novembro bem medidos.

A análise completa, com as noites quentes, o B-R-O-BRÓ e a umidade dos meses secos, está em [docs/analise.md](docs/analise.md).

## Limitações que mudam a leitura

- **Poucos anos completos:** só 12 dos 23 anos da A312 têm cobertura para as médias anuais, e 2025 não tem nenhuma medição publicada.
- **O recorde de 2026 pede cautela:** desde 2020 a A312 mede máximas cerca de 1 °C acima do ERA5, sem causa documentada. Parte do aumento pode vir do instrumento ou do entorno.
- **Prováveis problemas de sensor na A312 em 2008 e 2018:** as máximas ficaram baixas e as mínimas, altas. A tendência das noites quentes dela não é utilizável.
- **As mínimas da estação convencional têm degraus** de até 1,3 °C contra o ERA5 entre décadas, então a tendência delas não é confiável.
- **O ERA5 é uma grade de 28 km** que suaviza extremos: não serve para contar dias de 40 °C.
- **A coleta atual tem buracos**, porque o GitHub pula boa parte das execuções agendadas. Ela mostra o presente e não emenda na série do INMET.

## Como rodar do zero

Requisitos: Python 3.12, [uv](https://docs.astral.sh/uv/) e Node 24 (para o painel). O histórico não precisa de conta nem de chave.

```bash
uv sync
uv run clima-teresina tudo        # baixa o INMET, processa, avalia a qualidade e calcula as métricas
uv run clima-teresina reanalise   # baixa o ERA5 (cerca de 5 min) e compara com a estação
```

O painel já vem com os dados agregados, então também abre sem os comandos acima:

```bash
cd painel
npm ci
npm run dev                       # http://localhost:5173
```

Para a coleta atual e o agente, copie `.env.exemplo` para `.env` e preencha as chaves. A estação convencional depende de um [pedido por e-mail ao INMET](docs/dados.md#como-pedir-a-série-da-estação-convencional).

## Perguntar aos dados

Um agente local transforma perguntas em português em SQL somente leitura e mostra a consulta usada. Precisa de `OPENAI_API_KEY` no `.env`, e cada pergunta é cobrada pela OpenAI.

```bash
uv run clima-teresina preparar-agente
uv run clima-teresina perguntar "Qual foi o mês mais quente de 2019?"
uv run --env-file .env streamlit run streamlit_app.py   # interface em http://localhost:8501
```

Opções, limites de gasto e taxa de acerto estão em [docs/agente.md](docs/agente.md).

## Testes

```bash
uv run pytest
uv run ruff check . && uv run ruff format --check .
cd painel && npm test && npm run lint && npm run build
```

## Documentação

- [Arquitetura](docs/arquitetura.md): diagrama, etapas, rotinas automáticas e publicação.
- [Dados](docs/dados.md) e [qualidade](docs/qualidade.md): formato dos arquivos, regras e cobertura por ano.
- [Decisões técnicas](docs/DECISOES.md): motivos e alternativas.

## Licença

[MIT](LICENSE).
