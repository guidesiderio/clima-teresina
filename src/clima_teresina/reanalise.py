"""Reanálise ERA5 (via Open-Meteo) para validar a estação A312 e preencher as lacunas.

A API histórica do Open-Meteo (<https://open-meteo.com/en/docs/historical-weather-api>) é
gratuita, sem chave, e entrega séries diárias desde 1940 já agregadas no fuso de Teresina. Dois
modelos são baixados:

- `era5`: a reanálise global do ECMWF, grade de 0,25° (uns 28 km), desde 1940. É a série
  principal: a de tendências longas e a usada para preencher lacunas.
- `era5_land`: a mesma reanálise refeita só sobre o continente com grade de 0,1° (uns 9 km),
  desde 1950. Entra só na validação, como comparação.

O que sai daqui:

- validação dia a dia contra a A312 (viés, erro quadrático médio, correlação) e o viés de cada
  ano, que denuncia problemas de sensor e o degrau de 2020;
- a série da A312 com os meses inválidos preenchidos pelo ERA5 corrigido pelo viés médio de
  cada mês do ano (a origem de cada mês fica marcada);
- a série anual do ERA5 desde 1940, com as tendências desde 1961 e desde 1979.

Diferença de definição que explica parte do viés: a máxima da A312 vem da máxima instantânea de
cada hora, e a do ERA5 sai das temperaturas horárias de uma célula de grade que mistura cidade,
mata e rio. A reanálise suaviza os extremos, por isso este módulo não conta dias de 40 °C nela.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import requests

from clima_teresina.metricas import arredondar, limpar, regressao_linear, tabela

logger = logging.getLogger(__name__)

URL_ARQUIVO = "https://archive-api.open-meteo.com/v1/archive"
# Coordenadas atuais da A312. O cadastro mudou em 2019: as duas caem na mesma célula do ERA5
# (0,25°), mas não do ERA5-Land (0,1°), então a linha do ERA5-Land na validação compara os dias
# antes de 2019 com a célula vizinha à das coordenadas antigas.
LATITUDE = -5.0347
LONGITUDE = -42.8014
FUSO = "America/Fortaleza"
MODELOS = ("era5", "era5_land")
MODELO_PRINCIPAL = "era5"
INICIO = date(1940, 1, 1)
# O plano gratuito conta cada 14 dias pedidos como uma chamada (até 10 variáveis, então os dois
# modelos juntos custam o mesmo que um) e aceita 600 chamadas por minuto, 5.000 por hora e
# 10.000 por dia. A série inteira pesa umas 2.300 chamadas: em blocos de 10 anos (~260 cada) com
# uma pausa entre eles, fica abaixo do limite por minuto e leva uns 5 minutos.
ANOS_POR_BLOCO = 10
PAUSA_ENTRE_BLOCOS_S = 30.0
TENTATIVAS = 4
ESPERA_INICIAL_S = 65.0  # o limite por minuto zera em até um minuto
TEMPO_LIMITE_S = 180

# Variável diária da API → coluna local.
VARIAVEIS = {
    "temperature_2m_max": "temp_max",
    "temperature_2m_min": "temp_min",
    "temperature_2m_mean": "temp_media",
    "relative_humidity_2m_min": "umidade_min",
    "precipitation_sum": "chuva_mm",
}
ESQUEMA = pa.schema(
    [("dia", pa.date32()), ("modelo", pa.string())] + [(c, pa.float64()) for c in VARIAVEIS.values()]
)

# Variáveis comparadas com a A312: coluna da view `diario` (igual nos dois lados).
VARIAVEIS_VALIDACAO = {
    "temp_max": "Máxima diária (°C)",
    "temp_min": "Mínima diária (°C)",
    "temp_media": "Temperatura média diária (°C)",
    "umidade_min": "Umidade relativa mínima diária (%)",
}
# Data da mudança de coordenadas no cadastro da A312 (ver docs/dados.md). Só informativa.
MUDANCA_COORDENADAS = date(2019, 1, 1)
# Onde o viés da máxima (A312 − ERA5) muda de patamar: 2019 ainda fica no nível de antes
# (+0,3 °C) e de 2020 em diante a estação mede de +0,7 a +1,3 °C a mais. O viés usado no
# preenchimento é calculado separadamente antes e depois desta data.
QUEBRA_VIES = date(2020, 1, 1)
# Um ano é suspeito (provável problema de sensor) quando o viés anual da máxima ou da mínima se
# afasta mais que isto da mediana do seu período. Só entram anos com dias suficientes, e só
# períodos com anos suficientes para a mediana fazer sentido.
LIMITE_SUSPEITO_C = 1.0
DIAS_MINIMOS_ANO = 200
ANOS_MINIMOS_PERIODO = 3
# Períodos das tendências longas: 1961 é o começo da normal climatológica mais antiga em uso; 1979
# é o começo da era dos satélites, quando o ERA5 fica bem mais confiável.
INICIOS_TENDENCIA = (1961, 1979)


def periodos() -> tuple[str, str]:
    return f"antes de {QUEBRA_VIES.year}", f"desde {QUEBRA_VIES.year}"


def _sql_periodo(expressao_data: str) -> str:
    antes, depois = periodos()
    return f"case when {expressao_data} < date '{QUEBRA_VIES}' then '{antes}' else '{depois}' end"


class ErroReanalise(Exception):
    """Falha ao baixar ou interpretar a resposta do Open-Meteo."""


@dataclass(frozen=True)
class Bloco:
    inicio: date
    fim: date


def blocos(inicio: date, fim: date, anos: int = ANOS_POR_BLOCO) -> list[Bloco]:
    """Divide [inicio, fim] em blocos de `anos` anos civis (o primeiro e o último podem ser menores)."""
    if fim < inicio:
        raise ValueError("fim antes do início")
    resultado = []
    atual = inicio
    while atual <= fim:
        fim_bloco = min(date(atual.year + anos, 1, 1) - timedelta(days=1), fim)
        resultado.append(Bloco(atual, fim_bloco))
        atual = fim_bloco + timedelta(days=1)
    return resultado


def ler_resposta(dados: dict, modelos: tuple[str, ...] = MODELOS) -> pa.Table:
    """Converte o JSON diário do Open-Meteo numa tabela longa (uma linha por dia e modelo).

    Com mais de um modelo a API devolve cada variável com o sufixo do modelo
    (`temperature_2m_max_era5`); com um só, sem sufixo. Dias com todas as variáveis nulas (o ERA5
    chega com uns 5 dias de atraso) são descartados.
    """
    if "daily" not in dados:
        motivo = dados.get("reason") if isinstance(dados, dict) else None
        raise ErroReanalise(f"resposta sem dados diários{f': {motivo}' if motivo else ''}")
    diario = dados["daily"]
    dias = [date.fromisoformat(d) for d in diario["time"]]
    colunas: dict[str, list] = {nome: [] for nome in ESQUEMA.names}
    for modelo in modelos:
        valores = {}
        for api, local in VARIAVEIS.items():
            chave = f"{api}_{modelo}" if len(modelos) > 1 else api
            if chave not in diario:
                raise ErroReanalise(f"variável {chave} ausente na resposta")
            if len(diario[chave]) != len(dias):
                raise ErroReanalise(f"variável {chave} com tamanho diferente do de time")
            valores[local] = diario[chave]
        for i, dia in enumerate(dias):
            linha = {local: valores[local][i] for local in VARIAVEIS.values()}
            if all(v is None for v in linha.values()):
                continue
            colunas["dia"].append(dia)
            colunas["modelo"].append(modelo)
            for local, valor in linha.items():
                colunas[local].append(None if valor is None else float(valor))
    return pa.Table.from_pydict(colunas, schema=ESQUEMA)


def _parametros(bloco: Bloco, modelos: tuple[str, ...]) -> dict[str, str]:
    return {
        "latitude": str(LATITUDE),
        "longitude": str(LONGITUDE),
        "start_date": bloco.inicio.isoformat(),
        "end_date": bloco.fim.isoformat(),
        "daily": ",".join(VARIAVEIS),
        "timezone": FUSO,
        "models": ",".join(modelos),
    }


def baixar_bloco(
    sessao: requests.Session,
    bloco: Bloco,
    modelos: tuple[str, ...] = MODELOS,
    espera_inicial: float = ESPERA_INICIAL_S,
) -> pa.Table:
    """Uma requisição, com novas tentativas em falha de rede, 429 e erros 5xx (espera dobrando)."""
    ultimo_erro = ""
    for tentativa in range(TENTATIVAS):
        if tentativa:
            time.sleep(espera_inicial * 2 ** (tentativa - 1))
        try:
            resposta = sessao.get(URL_ARQUIVO, params=_parametros(bloco, modelos), timeout=TEMPO_LIMITE_S)
        except requests.RequestException as erro:
            ultimo_erro = f"falha de rede ({type(erro).__name__})"
            logger.warning("Open-Meteo %s a %s: %s", bloco.inicio, bloco.fim, ultimo_erro)
            continue
        if resposta.status_code == 429 or resposta.status_code >= 500:
            ultimo_erro = f"HTTP {resposta.status_code}"
            logger.warning("Open-Meteo %s a %s: %s", bloco.inicio, bloco.fim, ultimo_erro)
            continue
        try:
            dados = resposta.json()
        except ValueError as erro:
            raise ErroReanalise(f"resposta não é JSON (HTTP {resposta.status_code})") from erro
        if resposta.status_code != 200:
            raise ErroReanalise(f"HTTP {resposta.status_code}: {dados.get('reason', 'erro desconhecido')}")
        return ler_resposta(dados, modelos)
    raise ErroReanalise(f"{bloco.inicio} a {bloco.fim}: {ultimo_erro} após {TENTATIVAS} tentativas")


def baixar(
    inicio: date = INICIO,
    fim: date | None = None,
    modelos: tuple[str, ...] = MODELOS,
    sessao: requests.Session | None = None,
    pausa: float = PAUSA_ENTRE_BLOCOS_S,
    espera_inicial: float = ESPERA_INICIAL_S,
) -> pa.Table:
    """Série diária completa, de `inicio` até ontem (ou `fim`)."""
    fim = fim or date.today() - timedelta(days=1)
    sessao = sessao or requests.Session()
    sessao.headers.setdefault("User-Agent", "clima-teresina (projeto pessoal de dados)")
    partes = []
    for i, bloco in enumerate(blocos(inicio, fim)):
        if i:
            time.sleep(pausa)
        logger.info("Baixando ERA5 de %s a %s", bloco.inicio, bloco.fim)
        partes.append(baixar_bloco(sessao, bloco, modelos, espera_inicial))
    return pa.concat_tables(partes).sort_by([("modelo", "ascending"), ("dia", "ascending")])


def salvar(tabela_diaria: pa.Table, caminho: Path) -> None:
    """Grava num arquivo temporário e troca, para nunca deixar um Parquet pela metade."""
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_suffix(".parquet.tmp")
    pq.write_table(tabela_diaria, temporario)
    temporario.replace(caminho)


def criar_view_anos_suspeitos(con: duckdb.DuckDBPyConnection) -> None:
    """Anos cujo viés anual da máxima ou da mínima foge da mediana do período. Requer `vies_anual`.

    São anos em que a estação discorda da reanálise de um jeito que o clima regional não explica
    (2008 e 2018 na A312): ficam de fora do viés usado para preencher lacunas.
    """
    con.execute(
        f"""
        create or replace view anos_suspeitos as
        with anos as (
            select * from vies_anual
            where dias >= {DIAS_MINIMOS_ANO} and vies_temp_max is not null and vies_temp_min is not null
        ),
        medianas as (
            select modelo, periodo, median(vies_temp_max) as mediana_max,
                median(vies_temp_min) as mediana_min
            from anos
            group by modelo, periodo
            having count(*) >= {ANOS_MINIMOS_PERIODO}
        )
        select a.modelo, a.ano, a.periodo,
            a.vies_temp_max - m.mediana_max as desvio_max,
            a.vies_temp_min - m.mediana_min as desvio_min
        from anos a join medianas m using (modelo, periodo)
        where abs(a.vies_temp_max - m.mediana_max) > {LIMITE_SUSPEITO_C}
            or abs(a.vies_temp_min - m.mediana_min) > {LIMITE_SUSPEITO_C}
        """
    )


def criar_view_vies_mensal(con: duckdb.DuckDBPyConnection) -> None:
    """Viés médio de cada mês do ano por período, sem os anos suspeitos. Requer `comparacao_diaria`."""
    con.execute(
        """
        create or replace view vies_mensal as
        select modelo, periodo, mes, count(*) as dias,
            avg(temp_max - era5_temp_max) as vies_temp_max,
            avg(temp_min - era5_temp_min) as vies_temp_min,
            avg(temp_media - era5_temp_media) as vies_temp_media,
            avg(umidade_min - era5_umidade_min) as vies_umidade_min
        from comparacao_diaria c
        where not exists (
            select 1 from anos_suspeitos s where s.modelo = c.modelo and s.ano = c.ano
        )
        group by modelo, periodo, mes
        """
    )


def criar_views(con: duckdb.DuckDBPyConnection, caminho: Path | str) -> None:
    """Views do ERA5 e da comparação. Requer as views de `qualidade` e de `metricas`."""
    con.execute(
        f"""
        create or replace view era5_diario as
        select dia, year(dia)::int as ano, month(dia)::int as mes, modelo,
            temp_max, temp_min, temp_media, umidade_min, chuva_mm
        from read_parquet('{Path(caminho).as_posix()}')
        """
    )
    con.execute(
        """
        create or replace view era5_mensal as
        select modelo, ano, mes, count(*) as dias,
            count(*) = day(last_day(make_date(ano, mes, 1)))
                and count(temp_max) = count(*) and count(temp_min) = count(*) as mes_completo,
            avg(temp_max) as temp_max_media, avg(temp_min) as temp_min_media,
            avg(temp_media) as temp_media, avg(umidade_min) as umidade_min_media,
            sum(chuva_mm) as chuva_mm
        from era5_diario
        group by modelo, ano, mes
        """
    )
    con.execute(
        """
        create or replace view era5_anual as
        select modelo, ano,
            avg(temp_max_media) as temp_max_media, avg(temp_min_media) as temp_min_media,
            avg(temp_media) as temp_media, avg(umidade_min_media) as umidade_min_media,
            sum(chuva_mm) as chuva_mm
        from era5_mensal
        group by modelo, ano
        having count(*) filter (where mes_completo) = 12
        """
    )
    # Pares dia a dia: só dias válidos da A312. A diferença é sempre estação − reanálise. O viés
    # muda de patamar em 2020 (QUEBRA_VIES), então cada período tem o seu.
    con.execute(
        f"""
        create or replace view comparacao_diaria as
        select e.modelo, d.dia, d.ano, d.mes, {_sql_periodo("d.dia")} as periodo,
            d.temp_max, e.temp_max as era5_temp_max,
            d.temp_min, e.temp_min as era5_temp_min,
            d.temp_media, e.temp_media as era5_temp_media,
            d.umidade_min, e.umidade_min as era5_umidade_min
        from diario_valido d join era5_diario e using (dia)
        """
    )
    con.execute(
        """
        create or replace view vies_anual as
        select modelo, ano, periodo, count(*) as dias,
            avg(temp_max - era5_temp_max) as vies_temp_max,
            avg(temp_min - era5_temp_min) as vies_temp_min,
            avg(umidade_min - era5_umidade_min) as vies_umidade_min
        from comparacao_diaria
        group by modelo, ano, periodo
        """
    )
    criar_view_anos_suspeitos(con)
    criar_view_vies_mensal(con)
    # Série da A312 sem buracos: mês válido fica como está; mês inválido vira ERA5 + viés médio
    # daquele mês do ano no mesmo período (antes ou depois de QUEBRA_VIES). Vai do primeiro ao último mês
    # da A312 que o ERA5 já cobre por inteiro.
    con.execute(
        f"""
        create or replace view mensal_preenchido as
        with limites as (
            select min(make_date(ano::int, mes::int, 1)) as inicio,
                max(make_date(ano::int, mes::int, 1)) as fim
            from mensal where dias_validos > 0
        ),
        meses as (
            select e.ano, e.mes
            from era5_mensal e, limites l
            where e.modelo = '{MODELO_PRINCIPAL}' and e.mes_completo
                and make_date(e.ano, e.mes, 1) between l.inicio and l.fim
        )
        select x.ano, x.mes,
            case when m.mes_valido then 'inmet' else 'era5' end as origem,
            case when m.mes_valido then m.temp_max_media
                else e.temp_max_media + v.vies_temp_max end as temp_max_media,
            case when m.mes_valido then m.temp_min_media
                else e.temp_min_media + v.vies_temp_min end as temp_min_media,
            case when m.mes_valido then m.temp_media
                else e.temp_media + v.vies_temp_media end as temp_media
        from meses x
        left join mensal m on m.ano = x.ano and m.mes = x.mes
        join era5_mensal e on e.modelo = '{MODELO_PRINCIPAL}' and e.ano = x.ano and e.mes = x.mes
        join vies_mensal v on v.modelo = '{MODELO_PRINCIPAL}' and v.mes = x.mes
            and v.periodo = {_sql_periodo("make_date(x.ano, x.mes, 1)")}
        """
    )
    con.execute(
        """
        create or replace view anual_preenchido as
        select ano, count(*) filter (where origem = 'inmet')::int as meses_inmet,
            avg(temp_max_media) as temp_max_media, avg(temp_min_media) as temp_min_media,
            avg(temp_media) as temp_media
        from mensal_preenchido
        group by ano
        having count(*) = 12
        """
    )


def validacao(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """Viés, erro quadrático médio e correlações de cada modelo e variável contra a A312.

    Além da correlação diária, mede a correlação das anomalias mensais (cada mês menos a média
    daquele mês do ano, nos dois lados), que é o que importa para preencher lacunas: diz se o ERA5
    acerta quando um mês foi mais quente ou mais frio que o normal.
    """
    resultado = []
    for variavel, descricao in VARIAVEIS_VALIDACAO.items():
        linhas = tabela(
            con,
            f"""
            with diaria as (
                select modelo, count(*) as dias,
                    avg({variavel} - era5_{variavel}) as vies,
                    sqrt(avg(({variavel} - era5_{variavel}) ^ 2)) as reqm,
                    corr({variavel}, era5_{variavel}) as correlacao_diaria
                from comparacao_diaria
                where {variavel} is not null and era5_{variavel} is not null
                group by modelo
            ),
            mensal_par as (
                select modelo, ano, mes, avg({variavel}) as estacao, avg(era5_{variavel}) as era5
                from comparacao_diaria c
                join cobertura_mensal m using (ano, mes)
                where m.mes_valido and {variavel} is not null and era5_{variavel} is not null
                group by modelo, ano, mes
            ),
            anomalias as (
                select modelo,
                    estacao - avg(estacao) over (partition by modelo, mes) as a_estacao,
                    era5 - avg(era5) over (partition by modelo, mes) as a_era5
                from mensal_par
            )
            select d.modelo, d.dias, d.vies, d.reqm, d.correlacao_diaria,
                (select corr(a_estacao, a_era5) from anomalias a where a.modelo = d.modelo)
                    as correlacao_anomalia_mensal,
                (select count(*) from mensal_par p where p.modelo = d.modelo) as meses
            from diaria d
            order by d.modelo
            """,
        )
        for linha in linhas:
            resultado.append({"variavel": variavel, "descricao": descricao, **linha})
    return resultado


def vies_por_periodo(con: duckdb.DuckDBPyConnection, modelo: str = MODELO_PRINCIPAL) -> list[dict]:
    """Viés médio antes e depois de QUEBRA_VIES, sem os anos suspeitos."""
    return tabela(
        con,
        f"""
        select periodo, count(*) as dias,
            avg(temp_max - era5_temp_max) as vies_temp_max,
            avg(temp_min - era5_temp_min) as vies_temp_min,
            avg(umidade_min - era5_umidade_min) as vies_umidade_min
        from comparacao_diaria c
        where modelo = '{modelo}'
            and not exists (select 1 from anos_suspeitos s where s.modelo = c.modelo and s.ano = c.ano)
        group by 1 order by 1
        """,
    )


def tendencias(con: duckdb.DuckDBPyConnection) -> dict[str, dict | None]:
    """Tendências por década do ERA5 (períodos longos e os mesmos anos da A312) e da série preenchida."""
    era5 = con.execute(
        f"select ano, temp_max_media, temp_min_media, temp_media from era5_anual "
        f"where modelo = '{MODELO_PRINCIPAL}' order by ano"
    ).fetchall()
    resultado: dict[str, dict | None] = {}

    def registrar(nome: str, linhas: list[tuple], indice: int) -> None:
        t = regressao_linear([float(r[0]) for r in linhas], [r[indice] for r in linhas])
        resultado[nome] = t.como_dict() if t else None

    for inicio in INICIOS_TENDENCIA:
        trecho = [r for r in era5 if r[0] >= inicio]
        registrar(f"era5_{inicio}_temp_max", trecho, 1)
        registrar(f"era5_{inicio}_temp_min", trecho, 2)
        registrar(f"era5_{inicio}_temp_media", trecho, 3)

    # Mesmos anos válidos da A312: separa "a reanálise discorda" de "o período é curto".
    validos = {r[0] for r in con.execute("select ano from anual where ano_valido").fetchall()}
    mesmos_anos = [r for r in era5 if r[0] in validos]
    registrar("era5_anos_validos_inmet_temp_max", mesmos_anos, 1)
    registrar("era5_anos_validos_inmet_temp_min", mesmos_anos, 2)
    inmet = con.execute(
        "select ano, temp_max_media, temp_min_media from anual where ano_valido order by ano"
    ).fetchall()
    registrar("inmet_anos_validos_temp_max", inmet, 1)
    registrar("inmet_anos_validos_temp_min", inmet, 2)

    # A série preenchida herda o degrau de QUEBRA_VIES da estação. O ERA5 nos mesmos anos mostra
    # quanto da tendência dela é clima e quanto é o degrau.
    preenchido = con.execute(
        "select ano, temp_max_media, temp_min_media from anual_preenchido order by ano"
    ).fetchall()
    registrar("preenchido_temp_max", preenchido, 1)
    registrar("preenchido_temp_min", preenchido, 2)
    anos_preenchido = {r[0] for r in preenchido}
    era5_preenchido = [r for r in era5 if r[0] in anos_preenchido]
    registrar("era5_anos_preenchido_temp_max", era5_preenchido, 1)
    registrar("era5_anos_preenchido_temp_min", era5_preenchido, 2)
    return resultado


def exportar(con: duckdb.DuckDBPyConnection, gerado_em: str) -> dict:
    """Agregados da reanálise para o painel (`painel/public/dados/reanalise.json`)."""
    ultimo_dia = con.execute(
        f"select max(dia) from era5_diario where modelo = '{MODELO_PRINCIPAL}' and temp_max is not null"
    ).fetchone()[0]
    return {
        "gerado_em": gerado_em,
        "fonte": "ERA5 (ECMWF/Copernicus) pela API histórica do Open-Meteo",
        "modelo_principal": MODELO_PRINCIPAL,
        "coordenadas": {"latitude": LATITUDE, "longitude": LONGITUDE},
        "ultimo_dia": str(ultimo_dia) if ultimo_dia else None,
        "mudanca_coordenadas": MUDANCA_COORDENADAS.isoformat(),
        "quebra_vies": QUEBRA_VIES.isoformat(),
        "anos_suspeitos": [
            linha[0]
            for linha in con.execute(
                f"select ano from anos_suspeitos where modelo = '{MODELO_PRINCIPAL}' order by ano"
            ).fetchall()
        ],
        "validacao": limpar(validacao(con)),
        "vies_mensal": limpar(
            tabela(
                con,
                f"select periodo, mes, dias, vies_temp_max, vies_temp_min, vies_temp_media, vies_umidade_min "
                f"from vies_mensal where modelo = '{MODELO_PRINCIPAL}' order by periodo, mes",
            )
        ),
        "vies_anual": limpar(
            tabela(
                con,
                f"select ano, periodo, dias, vies_temp_max, vies_temp_min, vies_umidade_min "
                f"from vies_anual where modelo = '{MODELO_PRINCIPAL}' order by ano",
            )
        ),
        "vies_por_periodo": limpar(vies_por_periodo(con)),
        "era5_anual": limpar(
            tabela(
                con,
                f"select ano, temp_max_media, temp_min_media, temp_media, umidade_min_media, chuva_mm "
                f"from era5_anual where modelo = '{MODELO_PRINCIPAL}' order by ano",
            )
        ),
        "anual_preenchido": limpar(tabela(con, "select * from anual_preenchido order by ano")),
        "meses_preenchidos": limpar(
            tabela(
                con,
                "select ano, mes, temp_max_media, temp_min_media from mensal_preenchido "
                "where origem = 'era5' order by ano, mes",
            )
        ),
        "tendencias": {
            nome: ({k: arredondar(v) for k, v in t.items()} if t else None)
            for nome, t in tendencias(con).items()
        },
    }
