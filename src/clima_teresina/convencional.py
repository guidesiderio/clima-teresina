"""Série diária da estação convencional de Teresina (INMET 82578, BDMEP).

A estação convencional operou no mesmo terreno da automática A312 de 1961 até ser fechada
(último registro no arquivo em 2025-04-24, com 2025 inteiro nulo). O CSV baixado do BDMEP vem
em UTF-8 (com fallback para latin-1), cabeçalho de metadados no formato `Chave: Valor`,
separador `;`, um `;` sobrando no fim de cada linha, decimal com ponto (aceitamos vírgula
também) e faltantes marcados como `null`, vazio ou `-9999`.

Decisões principais:

- **Mapeamento por nome:** as colunas são reconhecidas por palavras-chave do cabeçalho
  normalizado (sem acento e minúsculo), nunca por posição. Colunas desconhecidas são ignoradas;
  faltar a data ou alguma das duas temperaturas extremas levanta `ErroFormato`.
- **Qualidade:** reaproveita as faixas físicas de `qualidade.FAIXAS` (temperatura 10–46 °C,
  umidade 3–100 %, chuva 0–150 mm) e descarta `temp_max` e `temp_min` no mesmo dia quando
  `temp_max < temp_min`. Valores reprovados viram nulo só na view.
- **Cobertura por variável:** cada variável tem lacunas próprias na convencional (a máxima
  termina em 2021, a mínima segue até 2024, a média compensada para em 2017 e a umidade média
  some a partir de 2015). Por isso mês válido (≥ 80 % dos dias) e ano válido (≥ 10 meses
  válidos; 12 meses para chuva acumulada) são avaliados separadamente por variável.
- **Médias e contagens anuais:** seguem a mesma técnica de `metricas.py` — média anual como
  climatologia anual mais a anomalia média dos meses válidos (para um mês faltante não enviesar
  o ano), e contagens de dias ≥ 40 °C e noites ≥ 25 °C escaladas pela cobertura do mês,
  exigindo setembro, outubro e novembro válidos para a respectiva variável.
- **Validação cruzada:** compara dia a dia com a A312 na sobreposição (viés convencional − A312,
  REQM e correlação, no total e por ano) e mede o viés convencional − ERA5 por década para
  verificar se há mudança de patamar instrumental ao longo dos 60 anos.
"""

from __future__ import annotations

import csv
import io
import logging
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

import duckdb
import pyarrow as pa

from clima_teresina.metricas import (
    LIMIAR_DIA_MUITO_QUENTE,
    LIMIAR_NOITE_QUENTE,
    arredondar,
    limpar,
    regressao_linear,
    tabela,
)
from clima_teresina.parser import ErroFormato, converter_data, converter_numero, normalizar
from clima_teresina.qualidade import (
    FAIXAS,
    FRACAO_MINIMA_MES,
    MESES_PICO_CALOR,
    MESES_VALIDOS_MINIMOS_ANO,
    ContagemRegra,
)
from clima_teresina.reanalise import MODELO_PRINCIPAL

log = logging.getLogger(__name__)

# (coluna de saída, palavras que precisam aparecer no cabeçalho normalizado em minúsculas)
REGRAS_COLUNAS: list[tuple[str, tuple[str, ...]]] = [
    ("chuva_mm", ("precipitacao",)),
    ("temp_max", ("temperatura", "max")),
    ("temp_min", ("temperatura", "min")),
    ("temp_media", ("temperatura", "media")),
    ("umidade_min", ("umidade", "min")),
    ("umidade_media", ("umidade", "media")),
]
COLUNAS_MEDIDAS = tuple(nome for nome, _ in REGRAS_COLUNAS)

ESQUEMA = pa.schema(
    [
        pa.field("dia", pa.date32(), nullable=False),
        pa.field("temp_max", pa.float64()),
        pa.field("temp_min", pa.float64()),
        pa.field("temp_media", pa.float64()),
        pa.field("umidade_media", pa.float64()),
        pa.field("umidade_min", pa.float64()),
        pa.field("chuva_mm", pa.float64()),
    ]
)

# Reaproveita as faixas físicas de `qualidade.FAIXAS` sem repetir números.
FAIXAS_CONVENCIONAL: dict[str, tuple[float, float]] = {
    "temp_max": FAIXAS["temperatura_max_c"],
    "temp_min": FAIXAS["temperatura_min_c"],
    "temp_media": FAIXAS["temperatura_c"],
    "umidade_media": FAIXAS["umidade_pct"],
    "umidade_min": FAIXAS["umidade_min_pct"],
    "chuva_mm": FAIXAS["precipitacao_mm"],
}

VARIAVEIS_COMPARACAO = {
    "temp_max": "Máxima diária (°C)",
    "temp_min": "Mínima diária (°C)",
}

# Amplitude máxima entre o menor e o maior viés por década (convencional − ERA5) considerada
# estável; acima disso há indício de mudança de patamar instrumental na série longa.
LIMITE_AMPLITUDE_VIES_DECADA_C = 0.5
DIAS_MINIMOS_DECADA = 365


def _decodificar_texto(conteudo: bytes | str) -> str:
    if isinstance(conteudo, str):
        return conteudo.lstrip("\ufeff")
    if conteudo.startswith(b"\xef\xbb\xbf"):
        return conteudo[3:].decode("utf-8")
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("latin-1")


def mapear_coluna(cabecalho: str) -> str | None:
    """Reconhece uma coluna do CSV diário do BDMEP pelo cabeçalho normalizado."""
    norm = normalizar(cabecalho).lower()
    if not norm:
        return None
    if norm.startswith("data"):
        return "dia"
    for nome, palavras in REGRAS_COLUNAS:
        if all(p in norm for p in palavras):
            return nome
    return None


def _separar_metadados(linhas: Iterable[str]) -> tuple[dict[str, str], list[str], Iterable[str]]:
    metadados: dict[str, str] = {}
    iterador = iter(linhas)
    for numero, linha in enumerate(iterador):
        bruta = linha.rstrip("\r\n")
        if not bruta.strip():
            continue
        if ";" in bruta:
            campos = bruta.split(";")
            if any(mapear_coluna(c) is not None for c in campos):
                return metadados, campos, iterador
            if len(campos) >= 2 and campos[0].strip().endswith(":"):
                chave = normalizar(campos[0].strip().rstrip(":")).lower()
                if chave:
                    metadados[chave] = campos[1].strip()
                continue
        elif ":" in bruta:
            chave_bruta, valor = bruta.split(":", 1)
            chave = normalizar(chave_bruta).lower()
            if chave:
                metadados[chave] = valor.strip()
        if numero > 40:
            break
    raise ErroFormato("Cabeçalho do BDMEP não encontrado nas primeiras linhas")


def ler_csv_bdmep(conteudo: bytes | str) -> tuple[dict[str, str], pa.Table]:
    """Lê um CSV diário do BDMEP e devolve `(metadados, tabela)` no esquema `ESQUEMA`.

    Linhas repetidas com o mesmo dia mantêm a primeira ocorrência.
    """
    texto = _decodificar_texto(conteudo)
    metadados, cabecalho, resto = _separar_metadados(io.StringIO(texto))
    mapa = [mapear_coluna(c) for c in cabecalho]
    if "dia" not in mapa:
        raise ErroFormato("Cabeçalho sem a coluna de data (Data Medicao)")
    if "temp_max" not in mapa or "temp_min" not in mapa:
        raise ErroFormato("Cabeçalho sem as colunas obrigatórias de temperatura máxima e mínima")

    ignoradas = [c for c, m in zip(cabecalho, mapa, strict=True) if m is None and c.strip()]
    if ignoradas:
        log.warning("Colunas não reconhecidas no BDMEP e ignoradas: %s", ignoradas)

    i_dia = mapa.index("dia")
    indices = {nome: mapa.index(nome) for nome in COLUNAS_MEDIDAS if nome in mapa}

    colunas: dict[str, list] = {f.name: [] for f in ESQUEMA}
    vistos: set[date] = set()
    duplicadas = 0
    for numero, campos in enumerate(csv.reader(resto, delimiter=";"), start=1):
        if not campos or not any(c.strip() for c in campos):
            continue
        if len(campos) <= i_dia or not campos[i_dia].strip():
            raise ErroFormato(f"Linha de dados {numero} sem data: {';'.join(campos)!r}")
        dia = converter_data(campos[i_dia])
        if dia in vistos:
            duplicadas += 1
            continue
        vistos.add(dia)
        colunas["dia"].append(dia)
        for nome in COLUNAS_MEDIDAS:
            i = indices.get(nome)
            valor = converter_numero(campos[i]) if i is not None and i < len(campos) else None
            colunas[nome].append(valor)

    if duplicadas:
        log.warning("%d linhas com data repetida na convencional foram descartadas", duplicadas)

    tabela_arrow = pa.Table.from_pydict(colunas, schema=ESQUEMA).sort_by("dia")
    return metadados, tabela_arrow


def _sql_faixa(coluna: str) -> str:
    minimo, maximo = FAIXAS_CONVENCIONAL[coluna]
    return f"({coluna} is not null and ({coluna} < {minimo} or {coluna} > {maximo}))"


def criar_views(
    con: duckdb.DuckDBPyConnection,
    origem: pa.Table | Path | str,
    metadados: dict[str, str] | None = None,
) -> None:
    """Cria as views de qualidade, cobertura e agregados anuais da estação convencional.

    Aceita tanto uma tabela PyArrow (registrada na conexão) quanto o caminho de um Parquet.
    """
    if isinstance(origem, pa.Table):
        con.register("_conv_origem", origem)
        fonte_sql = "_conv_origem"
    else:
        fonte_sql = f"read_parquet('{Path(origem).as_posix()}')"

    con.execute("create or replace temp table _conv_metadados (chave varchar, valor varchar)")
    if metadados:
        con.executemany(
            "insert into _conv_metadados values (?, ?)",
            [(str(k), str(v)) for k, v in metadados.items()],
        )

    con.execute(
        f"""
        create or replace view conv_bruto as
        select dia, year(dia)::int as ano, month(dia)::int as mes,
            temp_max, temp_min, temp_media, umidade_media, umidade_min, chuva_mm
        from {fonte_sql}
        """
    )

    flags_faixa = ",\n".join(f"{_sql_faixa(c)} as fora_faixa_{c}" for c in FAIXAS_CONVENCIONAL)
    con.execute(
        f"""
        create or replace view conv_flags as
        with faixas as (
            select *,
                {flags_faixa}
            from conv_bruto
        )
        select *,
            coalesce(
                not fora_faixa_temp_max
                and not fora_faixa_temp_min
                and temp_max is not null
                and temp_min is not null
                and temp_max < temp_min,
                false
            ) as extremos_invertidos
        from faixas
        """
    )

    con.execute(
        """
        create or replace view conv_diario as
        select dia, ano, mes,
            case when fora_faixa_temp_max or extremos_invertidos then null else temp_max end as temp_max,
            case when fora_faixa_temp_min or extremos_invertidos then null else temp_min end as temp_min,
            case when fora_faixa_temp_media then null else temp_media end as temp_media,
            case when fora_faixa_umidade_media then null else umidade_media end as umidade_media,
            case when fora_faixa_umidade_min then null else umidade_min end as umidade_min,
            case when fora_faixa_chuva_mm then null else chuva_mm end as chuva_mm
        from conv_flags
        """
    )

    con.execute(
        f"""
        create or replace view conv_mensal as
        with base as (
            select ano, mes,
                day(last_day(make_date(ano, mes, 1))) as dias_no_mes,
                count(temp_max) as dias_temp_max,
                count(temp_min) as dias_temp_min,
                count(temp_media) as dias_temp_media,
                count(chuva_mm) as dias_chuva,
                avg(temp_max) as temp_max_media,
                avg(temp_min) as temp_min_media,
                avg(temp_media) as temp_media,
                max(temp_max) as temp_max_absoluta,
                min(temp_min) as temp_min_absoluta,
                count(*) filter (where temp_max >= {LIMIAR_DIA_MUITO_QUENTE}) as dias_40,
                count(*) filter (where temp_min >= {LIMIAR_NOITE_QUENTE}) as noites_quentes,
                sum(chuva_mm) as chuva_mm
            from conv_diario
            group by ano, mes
        )
        select *,
            dias_temp_max >= {FRACAO_MINIMA_MES} * dias_no_mes as temp_max_mes_valido,
            dias_temp_min >= {FRACAO_MINIMA_MES} * dias_no_mes as temp_min_mes_valido,
            dias_temp_media >= {FRACAO_MINIMA_MES} * dias_no_mes as temp_media_mes_valido,
            dias_chuva >= {FRACAO_MINIMA_MES} * dias_no_mes as chuva_mes_valido
        from base
        """
    )

    con.execute(
        """
        create or replace view conv_climatologia_mensal as
        select mes,
            avg(temp_max_media) filter (where temp_max_mes_valido) as temp_max_media,
            avg(temp_min_media) filter (where temp_min_mes_valido) as temp_min_media,
            avg(temp_media) filter (where temp_media_mes_valido) as temp_media
        from conv_mensal
        group by mes
        """
    )

    con.execute(
        """
        create or replace view conv_anomalias_mensais as
        select m.ano, m.mes, m.ano + (m.mes - 0.5) / 12 as ano_decimal,
            case when m.temp_max_mes_valido then m.temp_max_media - c.temp_max_media end
                as anomalia_temp_max,
            case when m.temp_min_mes_valido then m.temp_min_media - c.temp_min_media end
                as anomalia_temp_min,
            case when m.temp_media_mes_valido then m.temp_media - c.temp_media end
                as anomalia_temp_media
        from conv_mensal m
        join conv_climatologia_mensal c using (mes)
        """
    )

    con.execute(
        f"""
        create or replace view conv_anual as
        with cobertura as (
            select ano,
                count(*) filter (where temp_max_mes_valido)::int as meses_validos_temp_max,
                count(*) filter (where temp_min_mes_valido)::int as meses_validos_temp_min,
                count(*) filter (where temp_media_mes_valido)::int as meses_validos_temp_media,
                count(*) filter (where chuva_mes_valido)::int as meses_validos_chuva,
                count(*) filter (where temp_max_mes_valido and mes in {MESES_PICO_CALOR})
                    = {len(MESES_PICO_CALOR)} as pico_calor_max_valido,
                count(*) filter (where temp_min_mes_valido and mes in {MESES_PICO_CALOR})
                    = {len(MESES_PICO_CALOR)} as pico_calor_min_valido,
                sum(
                    case when temp_max_mes_valido then dias_40 * dias_no_mes / dias_temp_max
                    else dias_40 end
                ) as dias_40_escalado,
                sum(
                    case when temp_min_mes_valido then noites_quentes * dias_no_mes / dias_temp_min
                    else noites_quentes end
                ) as noites_quentes_escalado,
                sum(chuva_mm) as chuva_total
            from conv_mensal
            group by ano
        ),
        medias as (
            -- Climatologia anual + anomalia média dos meses válidos da variável, evitando que
            -- a falta de um mês chuvoso ou seco desloque a média do ano.
            select a.ano,
                any_value(c.temp_max) + avg(a.anomalia_temp_max) as temp_max_media,
                any_value(c.temp_min) + avg(a.anomalia_temp_min) as temp_min_media,
                any_value(c.temp_media) + avg(a.anomalia_temp_media) as temp_media
            from conv_anomalias_mensais a
            cross join (
                select avg(temp_max_media) as temp_max,
                    avg(temp_min_media) as temp_min,
                    avg(temp_media) as temp_media
                from conv_climatologia_mensal
            ) c
            group by a.ano
        )
        select cov.ano,
            cov.meses_validos_temp_max,
            cov.meses_validos_temp_min,
            cov.meses_validos_temp_media,
            cov.meses_validos_chuva,
            cov.meses_validos_temp_max >= {MESES_VALIDOS_MINIMOS_ANO} as temp_max_valido,
            cov.meses_validos_temp_min >= {MESES_VALIDOS_MINIMOS_ANO} as temp_min_valido,
            cov.meses_validos_temp_media >= {MESES_VALIDOS_MINIMOS_ANO} as temp_media_valido,
            cov.meses_validos_chuva = 12 as chuva_valido,
            cov.pico_calor_max_valido,
            cov.pico_calor_min_valido,
            case when cov.meses_validos_temp_max >= {MESES_VALIDOS_MINIMOS_ANO}
                then md.temp_max_media end as temp_max_media,
            case when cov.meses_validos_temp_min >= {MESES_VALIDOS_MINIMOS_ANO}
                then md.temp_min_media end as temp_min_media,
            case when cov.meses_validos_temp_media >= {MESES_VALIDOS_MINIMOS_ANO}
                then md.temp_media end as temp_media,
            case when cov.pico_calor_max_valido then round(cov.dias_40_escalado)::int end as dias_40,
            case when cov.pico_calor_min_valido then round(cov.noites_quentes_escalado)::int end
                as noites_quentes,
            case when cov.meses_validos_chuva = 12 then cov.chuva_total end as chuva_mm
        from cobertura cov
        left join medias md using (ano)
        """
    )


def contar_regras(con: duckdb.DuckDBPyConnection) -> list[ContagemRegra]:
    """Quantidade de ocorrências descartadas por cada regra de qualidade na convencional."""
    regras = ["extremos_invertidos", *[f"fora_faixa_{c}" for c in FAIXAS_CONVENCIONAL]]
    somas = ", ".join(f"count(*) filter (where {r})" for r in regras)
    valores = con.execute(f"select {somas} from conv_flags").fetchall()[0]
    contagens: list[ContagemRegra] = []
    for regra, valor in zip(regras, valores, strict=True):
        if regra == "extremos_invertidos":
            descricao = "máxima diária menor que a mínima (ambas descartadas)"
        else:
            coluna = regra.removeprefix("fora_faixa_")
            minimo, maximo = FAIXAS_CONVENCIONAL[coluna]
            descricao = f"`{coluna}` fora de [{minimo:g}, {maximo:g}]"
        contagens.append(ContagemRegra(regra, descricao, int(valor)))
    return contagens


def _existe_relacao(con: duckdb.DuckDBPyConnection, nome: str) -> bool:
    linha = con.execute(
        "select 1 from duckdb_views() where view_name = ? "
        "union all select 1 from duckdb_tables() where table_name = ? limit 1",
        [nome, nome],
    ).fetchone()
    return linha is not None


@dataclass
class ComparacaoA312:
    total: list[dict]
    por_ano: list[dict]


def comparar_a312(con: duckdb.DuckDBPyConnection) -> ComparacaoA312:
    """Compara dia a dia a convencional contra `diario_valido` da A312 (convencional − A312)."""
    if not _existe_relacao(con, "diario_valido"):
        return ComparacaoA312(total=[], por_ano=[])

    total: list[dict] = []
    for variavel, descricao in VARIAVEIS_COMPARACAO.items():
        linha = tabela(
            con,
            f"""
            select count(*) as dias,
                avg(c.{variavel} - a.{variavel}) as vies,
                sqrt(avg((c.{variavel} - a.{variavel}) ^ 2)) as reqm,
                corr(c.{variavel}, a.{variavel}) as correlacao
            from conv_diario c
            join diario_valido a using (dia)
            where c.{variavel} is not null and a.{variavel} is not null
            """,
        )[0]
        total.append({"variavel": variavel, "descricao": descricao, **linha})

    por_ano = tabela(
        con,
        """
        select c.ano,
            count(*) filter (where c.temp_max is not null and a.temp_max is not null)::int
                as dias_temp_max,
            avg(c.temp_max - a.temp_max)
                filter (where c.temp_max is not null and a.temp_max is not null) as vies_temp_max,
            sqrt(avg((c.temp_max - a.temp_max) ^ 2)
                filter (where c.temp_max is not null and a.temp_max is not null)) as reqm_temp_max,
            corr(c.temp_max, a.temp_max)
                filter (where c.temp_max is not null and a.temp_max is not null) as correlacao_temp_max,
            count(*) filter (where c.temp_min is not null and a.temp_min is not null)::int
                as dias_temp_min,
            avg(c.temp_min - a.temp_min)
                filter (where c.temp_min is not null and a.temp_min is not null) as vies_temp_min,
            sqrt(avg((c.temp_min - a.temp_min) ^ 2)
                filter (where c.temp_min is not null and a.temp_min is not null)) as reqm_temp_min,
            corr(c.temp_min, a.temp_min)
                filter (where c.temp_min is not null and a.temp_min is not null) as correlacao_temp_min
        from conv_diario c
        join diario_valido a using (dia)
        where (c.temp_max is not null and a.temp_max is not null)
            or (c.temp_min is not null and a.temp_min is not null)
        group by c.ano
        order by c.ano
        """,
    )
    return ComparacaoA312(total=total, por_ano=por_ano)


def vies_era5_por_decada(con: duckdb.DuckDBPyConnection, modelo: str = MODELO_PRINCIPAL) -> list[dict]:
    """Viés médio (convencional − ERA5) por década, para checar estabilidade no tempo."""
    if not _existe_relacao(con, "era5_diario"):
        return []
    return tabela(
        con,
        f"""
        select ((c.ano // 10) * 10)::int as decada,
            count(*) filter (where c.temp_max is not null and e.temp_max is not null)::int
                as dias_temp_max,
            avg(c.temp_max - e.temp_max)
                filter (where c.temp_max is not null and e.temp_max is not null) as vies_temp_max,
            count(*) filter (where c.temp_min is not null and e.temp_min is not null)::int
                as dias_temp_min,
            avg(c.temp_min - e.temp_min)
                filter (where c.temp_min is not null and e.temp_min is not null) as vies_temp_min
        from conv_diario c
        join era5_diario e on e.dia = c.dia and e.modelo = '{modelo}'
        where (c.temp_max is not null and e.temp_max is not null)
            or (c.temp_min is not null and e.temp_min is not null)
        group by 1
        order by 1
        """,
    )


def avaliar_estabilidade_vies(vies_decadas: list[dict]) -> dict:
    """Mede a amplitude do viés convencional − ERA5 entre décadas com dados suficientes."""

    def resumo(chave_vies: str, chave_dias: str) -> dict | None:
        validas = [
            (d["decada"], d[chave_vies])
            for d in vies_decadas
            if d[chave_vies] is not None and d[chave_dias] >= DIAS_MINIMOS_DECADA
        ]
        if len(validas) < 2:
            return None
        menor = min(validas, key=lambda par: par[1])
        maior = max(validas, key=lambda par: par[1])
        amplitude = maior[1] - menor[1]
        return {
            "decadas_avaliadas": len(validas),
            "decada_min": menor[0],
            "vies_min": arredondar(menor[1]),
            "decada_max": maior[0],
            "vies_max": arredondar(maior[1]),
            "amplitude": arredondar(amplitude),
            "mudanca_patamar": amplitude > LIMITE_AMPLITUDE_VIES_DECADA_C,
        }

    return {
        "limite_amplitude_c": LIMITE_AMPLITUDE_VIES_DECADA_C,
        "dias_minimos_decada": DIAS_MINIMOS_DECADA,
        "temp_max": resumo("vies_temp_max", "dias_temp_max"),
        "temp_min": resumo("vies_temp_min", "dias_temp_min"),
    }


def tendencias(con: duckdb.DuckDBPyConnection, modelo: str = MODELO_PRINCIPAL) -> dict[str, dict | None]:
    """Tendências por década da convencional e, nos mesmos anos, do ERA5."""
    linhas = con.execute(
        "select ano, temp_max_media, temp_min_media, dias_40, noites_quentes from conv_anual order by ano"
    ).fetchall()
    anos = [float(r[0]) for r in linhas]

    resultado: dict[str, dict | None] = {}

    def registrar(nome: str, xs: list[float], ys: list[float | None]) -> None:
        t = regressao_linear(xs, ys)
        resultado[nome] = t.como_dict() if t else None

    registrar("convencional_temp_max", anos, [r[1] for r in linhas])
    registrar("convencional_temp_min", anos, [r[2] for r in linhas])
    registrar("convencional_dias_40", anos, [r[3] for r in linhas])
    registrar("convencional_noites_quentes", anos, [r[4] for r in linhas])

    if _existe_relacao(con, "era5_anual"):
        era5 = {
            r[0]: (r[1], r[2])
            for r in con.execute(
                f"select ano, temp_max_media, temp_min_media from era5_anual "
                f"where modelo = '{modelo}' order by ano"
            ).fetchall()
        }
        anos_max = [r[0] for r in linhas if r[1] is not None and r[0] in era5]
        registrar("era5_mesmos_anos_temp_max", [float(a) for a in anos_max], [era5[a][0] for a in anos_max])
        anos_min = [r[0] for r in linhas if r[2] is not None and r[0] in era5]
        registrar("era5_mesmos_anos_temp_min", [float(a) for a in anos_min], [era5[a][1] for a in anos_min])
    else:
        resultado["era5_mesmos_anos_temp_max"] = None
        resultado["era5_mesmos_anos_temp_min"] = None

    return resultado


def _ler_metadados_estacao(con: duckdb.DuckDBPyConnection, metadados: dict[str, str] | None) -> dict:
    guardados: dict[str, str] = {}
    if _existe_relacao(con, "_conv_metadados"):
        guardados = dict(con.execute("select chave, valor from _conv_metadados").fetchall())
    fonte_meta = {**guardados, **(metadados or {})}

    primeiro, ultimo = con.execute(
        """
        select min(dia), max(dia)
        from conv_diario
        where temp_max is not null
            or temp_min is not null
            or temp_media is not null
            or umidade_media is not null
            or umidade_min is not null
            or chuva_mm is not null
        """
    ).fetchone()

    nome_bruto = fonte_meta.get("nome", "Teresina")
    nome = nome_bruto.title() if nome_bruto.isupper() else nome_bruto
    return {
        "codigo": fonte_meta.get("codigo estacao", "82578"),
        "nome": nome,
        "fonte": "INMET (BDMEP)",
        "situacao": fonte_meta.get("situacao", "Fechada"),
        "latitude": converter_numero(fonte_meta["latitude"]) if "latitude" in fonte_meta else None,
        "longitude": converter_numero(fonte_meta["longitude"]) if "longitude" in fonte_meta else None,
        "altitude": converter_numero(fonte_meta["altitude"]) if "altitude" in fonte_meta else None,
        "primeiro_dia": str(primeiro) if primeiro else None,
        "ultimo_dia": str(ultimo) if ultimo else None,
    }


def exportar(
    con: duckdb.DuckDBPyConnection,
    gerado_em: str,
    metadados: dict[str, str] | None = None,
) -> dict:
    """Monta o JSON de agregados da estação convencional (`painel/public/dados/convencional.json`)."""
    descartes = contar_regras(con)
    comparacao = comparar_a312(con)
    vies_decada = vies_era5_por_decada(con)
    estabilidade = avaliar_estabilidade_vies(vies_decada)
    tend = tendencias(con)

    return {
        "gerado_em": gerado_em,
        "estacao": _ler_metadados_estacao(con, metadados),
        "regras": {
            "fracao_minima_mes": FRACAO_MINIMA_MES,
            "meses_validos_minimos_ano": MESES_VALIDOS_MINIMOS_ANO,
            "meses_pico_calor": list(MESES_PICO_CALOR),
            "dia_muito_quente_c": LIMIAR_DIA_MUITO_QUENTE,
            "noite_quente_c": LIMIAR_NOITE_QUENTE,
            "faixas": {k: list(v) for k, v in FAIXAS_CONVENCIONAL.items()},
            "descartes": [asdict(r) for r in descartes],
            "total_descartes": sum(r.ocorrencias for r in descartes),
        },
        "anual": limpar(tabela(con, "select * from conv_anual order by ano")),
        "comparacao_a312": {
            "total": limpar(comparacao.total),
            "por_ano": limpar(comparacao.por_ano),
        },
        "vies_era5_por_decada": limpar(vies_decada),
        "estabilidade_vies_era5": estabilidade,
        "tendencias": {
            nome: ({k: arredondar(v) for k, v in t.items()} if t else None) for nome, t in tend.items()
        },
    }
