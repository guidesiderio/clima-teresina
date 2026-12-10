"""Métricas climáticas sobre a view `diario` (veja `qualidade.py`).

Cria as views `mensal` e `anual` e calcula tendências por regressão linear simples com
intervalo de confiança de 95%. Toda métrica respeita as marcas de cobertura: um mês só entra
se for válido; um ano só entra nas médias anuais se `ano_valido`, e na contagem de dias de
40 °C se `pico_calor_valido`.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import asdict, dataclass
from decimal import ROUND_HALF_UP, Decimal

import duckdb

LIMIAR_DIA_MUITO_QUENTE = 40.0  # °C na máxima
LIMIAR_NOITE_QUENTE = 25.0  # °C na mínima
MESES_BROBRO = (9, 10, 11, 12)  # setembro a dezembro, o B-R-O-BRÓ
MESES_SECOS = (7, 8, 9, 10)  # julho a outubro, a umidade mais baixa do ano
MESES_MINIMOS_PERIODO = 3  # de 4 meses do período, ao menos 3 válidos

# Quantis 0,975 da t de Student para gl = 1..30; acima disso usa a aproximação de Cornish-Fisher.
_T_975 = [
    12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
    2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
    2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042,
]  # fmt: skip


def t_975(graus_liberdade: int) -> float:
    if graus_liberdade < 1:
        raise ValueError("graus de liberdade precisam ser positivos")
    if graus_liberdade <= len(_T_975):
        return _T_975[graus_liberdade - 1]
    z = 1.959964
    g = graus_liberdade
    return z + (z**3 + z) / (4 * g) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * g**2)


@dataclass
class Tendencia:
    """Reta y = intercepto + inclinacao * x, com a inclinação expressa por década."""

    n: int
    inclinacao_por_decada: float
    ic95_inferior: float
    ic95_superior: float
    intercepto: float
    r2: float
    x_inicio: float
    x_fim: float
    autocorrelacao: float = 0.0
    n_efetivo: float | None = None

    @property
    def significativa(self) -> bool:
        """O intervalo de 95% não inclui zero."""
        return self.ic95_inferior > 0 or self.ic95_superior < 0

    def valor_em(self, x: float) -> float:
        return self.intercepto + self.inclinacao_por_decada / 10 * x

    def como_dict(self) -> dict:
        # As pontas da reta vão prontas: com inclinação e intercepto arredondados no JSON, a
        # reta recalculada no painel sairia deslocada (o intercepto fica perto de x = 0).
        return asdict(self) | {
            "significativa": self.significativa,
            "y_inicio": self.valor_em(self.x_inicio),
            "y_fim": self.valor_em(self.x_fim),
        }


def regressao_linear(xs: list[float], ys: list[float]) -> Tendencia | None:
    """Mínimos quadrados com IC de 95% para a inclinação (x em anos, resultado por década).

    Os resíduos de séries climáticas são autocorrelacionados (um mês quente puxa o seguinte), o
    que deixa o IC ingênuo estreito demais. Com autocorrelação de defasagem 1 positiva (r) nos
    resíduos, o erro padrão é inflado pelo tamanho efetivo da amostra n(1 − r)/(1 + r) e os
    graus de liberdade caem junto (Santer et al., 2000).

    Devolve None com menos de 3 pontos (não há graus de liberdade para o erro).
    """
    pares = sorted((x, y) for x, y in zip(xs, ys, strict=True) if x is not None and y is not None)
    n = len(pares)
    if n < 3:
        return None
    media_x = sum(x for x, _ in pares) / n
    media_y = sum(y for _, y in pares) / n
    sxx = sum((x - media_x) ** 2 for x, _ in pares)
    if sxx == 0:
        return None
    sxy = sum((x - media_x) * (y - media_y) for x, y in pares)
    inclinacao = sxy / sxx
    intercepto = media_y - inclinacao * media_x
    residuos = [y - (intercepto + inclinacao * x) for x, y in pares]
    sqr = sum(r * r for r in residuos)
    sqt = sum((y - media_y) ** 2 for _, y in pares)
    r1 = sum(a * b for a, b in itertools.pairwise(residuos)) / sqr if sqr > 1e-12 else 0.0
    erro_padrao = math.sqrt(sqr / (n - 2) / sxx)
    n_efetivo = None
    graus = n - 2
    if r1 > 0:
        n_efetivo = max(3.0, n * (1 - r1) / (1 + r1))
        graus = max(1, math.floor(n_efetivo - 2))
        erro_padrao *= math.sqrt((n - 2) / (n_efetivo - 2))
    margem = t_975(graus) * erro_padrao
    return Tendencia(
        n=n,
        inclinacao_por_decada=inclinacao * 10,
        ic95_inferior=(inclinacao - margem) * 10,
        ic95_superior=(inclinacao + margem) * 10,
        intercepto=intercepto,
        r2=1 - sqr / sqt if sqt else 1.0,
        x_inicio=pares[0][0],
        x_fim=pares[-1][0],
        autocorrelacao=r1,
        n_efetivo=n_efetivo,
    )


def criar_views(con: duckdb.DuckDBPyConnection) -> None:
    """Requer as views de `qualidade.criar_views`."""
    con.execute(
        """
        create or replace view diario_valido as
        select d.*, m.mes_valido
        from diario d join cobertura_mensal m using (ano, mes)
        where d.dia_valido
        """
    )
    con.execute(
        f"""
        create or replace view mensal as
        select m.ano, m.mes, m.mes_valido, m.dias_validos, m.dias_no_mes,
            avg(d.temp_max) as temp_max_media,
            avg(d.temp_min) as temp_min_media,
            avg(d.temp_media) as temp_media,
            max(d.temp_max) as temp_max_absoluta,
            min(d.temp_min) as temp_min_absoluta,
            count(*) filter (where d.temp_max >= {LIMIAR_DIA_MUITO_QUENTE}) as dias_40,
            count(*) filter (where d.temp_min >= {LIMIAR_NOITE_QUENTE}) as noites_quentes,
            avg(d.umidade_min) as umidade_min_media,
            min(d.umidade_min) as umidade_min_absoluta
        from cobertura_mensal m left join diario_valido d using (ano, mes)
        group by m.ano, m.mes, m.mes_valido, m.dias_validos, m.dias_no_mes
        """
    )
    con.execute(
        """
        create or replace view climatologia_mensal as
        select mes, count(*) as anos, avg(temp_max_media) as temp_max_media,
            avg(temp_min_media) as temp_min_media, avg(temp_media) as temp_media,
            avg(umidade_min_media) as umidade_min_media,
            stddev_samp(temp_max_media) as temp_max_desvio
        from mensal where mes_valido
        group by mes
        """
    )
    con.execute(
        """
        create or replace view anomalias_mensais as
        select m.ano, m.mes, m.ano + (m.mes - 0.5) / 12 as ano_decimal,
            m.temp_max_media - c.temp_max_media as anomalia_temp_max,
            m.temp_min_media - c.temp_min_media as anomalia_temp_min,
            m.temp_media - c.temp_media as anomalia_temp_media,
            m.umidade_min_media - c.umidade_min_media as anomalia_umidade_min
        from mensal m join climatologia_mensal c using (mes)
        where m.mes_valido
        """
    )
    con.execute(
        f"""
        create or replace view anual as
        with extremos as (
            select c.ano, c.ano_valido, c.pico_calor_valido, c.dias_validos,
                max(d.temp_max) as temp_max_absoluta,
                min(d.temp_min) as temp_min_absoluta
            from cobertura_anual c left join diario_valido d using (ano)
            group by all
        ),
        contagens as (
            -- Contagens de meses válidos são escaladas pela cobertura do mês (um mês com 25 de
            -- 30 dias vale 30/25 do que contou); meses inválidos entram com a contagem bruta.
            select ano,
                sum(case when mes_valido then dias_40 * dias_no_mes / dias_validos else dias_40 end)
                    as dias_40,
                sum(case when mes_valido then noites_quentes * dias_no_mes / dias_validos
                    else noites_quentes end) as noites_quentes
            from mensal group by ano
        ),
        medias as (
            -- Mesma ideia dos períodos: climatologia anual + anomalia média dos meses válidos,
            -- para que faltar um mês chuvoso (mais frio) não esquente o ano.
            select a.ano,
                any_value(c.temp_max) + avg(a.anomalia_temp_max) as temp_max_media,
                any_value(c.temp_min) + avg(a.anomalia_temp_min) as temp_min_media,
                any_value(c.temp_media) + avg(a.anomalia_temp_media) as temp_media
            from anomalias_mensais a
            cross join (
                select avg(temp_max_media) as temp_max, avg(temp_min_media) as temp_min,
                    avg(temp_media) as temp_media
                from climatologia_mensal
            ) c
            group by a.ano
        ),
        base as (
            select e.*, md.temp_max_media, md.temp_min_media, md.temp_media,
                round(ct.dias_40)::int as dias_40, round(ct.noites_quentes)::int as noites_quentes
            from extremos e
            left join medias md using (ano)
            left join contagens ct using (ano)
        ),
        clima_periodos as (
            select
                avg(temp_max_media) filter (where mes in {MESES_BROBRO}) as brobro_temp_max,
                avg(temp_min_media) filter (where mes in {MESES_BROBRO}) as brobro_temp_min,
                avg(umidade_min_media) filter (where mes in {MESES_SECOS}) as seco_umidade_min
            from climatologia_mensal
        ),
        periodos as (
            -- Média do período = climatologia do período + anomalia média dos meses válidos.
            -- Assim um ano sem dezembro (mais frio que setembro a novembro) não sai mais quente.
            select m.ano,
                count(*) filter (where m.mes in {MESES_BROBRO} and m.mes_valido) as meses_brobro,
                any_value(c.brobro_temp_max) + avg(a.anomalia_temp_max)
                    filter (where m.mes in {MESES_BROBRO}) as brobro_temp_max,
                any_value(c.brobro_temp_min) + avg(a.anomalia_temp_min)
                    filter (where m.mes in {MESES_BROBRO}) as brobro_temp_min,
                count(*) filter (where m.mes in {MESES_SECOS} and m.mes_valido) as meses_secos,
                any_value(c.seco_umidade_min) + avg(a.anomalia_umidade_min)
                    filter (where m.mes in {MESES_SECOS}) as seco_umidade_min_media,
                min(m.umidade_min_absoluta) filter (where m.mes in {MESES_SECOS} and m.mes_valido)
                    as seco_umidade_min_absoluta
            from mensal m
            left join anomalias_mensais a using (ano, mes)
            cross join clima_periodos c
            group by m.ano
        )
        select b.ano, b.ano_valido, b.pico_calor_valido, b.dias_validos::int as dias_validos,
            case when b.ano_valido then b.temp_max_media end as temp_max_media,
            case when b.ano_valido then b.temp_min_media end as temp_min_media,
            case when b.ano_valido then b.temp_media end as temp_media,
            case when b.ano_valido then b.temp_max_absoluta end as temp_max_absoluta,
            case when b.ano_valido then b.temp_min_absoluta end as temp_min_absoluta,
            case when b.pico_calor_valido then b.dias_40 end as dias_40,
            case when b.ano_valido then b.noites_quentes end as noites_quentes,
            case when p.meses_brobro >= {MESES_MINIMOS_PERIODO} then p.brobro_temp_max end as brobro_temp_max,
            case when p.meses_brobro >= {MESES_MINIMOS_PERIODO} then p.brobro_temp_min end as brobro_temp_min,
            case when p.meses_secos >= {MESES_MINIMOS_PERIODO} then p.seco_umidade_min_media end
                as seco_umidade_min_media,
            case when p.meses_secos >= {MESES_MINIMOS_PERIODO} then p.seco_umidade_min_absoluta end
                as seco_umidade_min_absoluta
        from base b join periodos p using (ano)
        """
    )
    con.execute(
        """
        create or replace view mes_mais_quente as
        -- Só anos com setembro a novembro válidos: o mês mais quente sempre cai aí, e um ano
        -- sem esses meses apontaria um mês qualquer.
        select m.ano, arg_max(m.mes, m.temp_max_media) as mes,
            max(m.temp_max_media) as temp_max_media, count(*) as meses_validos
        from mensal m join cobertura_anual c using (ano)
        where m.mes_valido and c.pico_calor_valido
        group by m.ano
        """
    )


SERIES_ANUAIS = {
    "temp_max_media": "Média das máximas diárias (°C)",
    "temp_min_media": "Média das mínimas diárias (°C)",
    "temp_media": "Temperatura média (°C)",
    "dias_40": "Dias com máxima ≥ 40 °C",
    "noites_quentes": "Noites com mínima ≥ 25 °C",
    "brobro_temp_max": "Média das máximas de setembro a dezembro (°C)",
    "brobro_temp_min": "Média das mínimas de setembro a dezembro (°C)",
    "seco_umidade_min_media": "Média da umidade mínima diária de julho a outubro (%)",
}


def tendencias(con: duckdb.DuckDBPyConnection) -> dict[str, Tendencia | None]:
    """Tendência por década de cada série anual e das anomalias mensais."""
    colunas = list(SERIES_ANUAIS)
    linhas = con.execute(f"select ano, {', '.join(colunas)} from anual order by ano").fetchall()
    anos = [float(linha[0]) for linha in linhas]
    resultado: dict[str, Tendencia | None] = {}
    for i, coluna in enumerate(colunas, start=1):
        resultado[coluna] = regressao_linear(anos, [linha[i] for linha in linhas])
    anomalias = con.execute(
        "select ano_decimal, anomalia_temp_max, anomalia_temp_min from anomalias_mensais order by 1"
    ).fetchall()
    xs = [a[0] for a in anomalias]
    resultado["anomalia_mensal_temp_max"] = regressao_linear(xs, [a[1] for a in anomalias])
    resultado["anomalia_mensal_temp_min"] = regressao_linear(xs, [a[2] for a in anomalias])
    return resultado


def tabela(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    cursor = con.execute(sql)
    nomes = [d[0] for d in cursor.description]
    return [dict(zip(nomes, linha, strict=True)) for linha in cursor.fetchall()]


def arredondar(valor):
    """Duas casas, igual em qualquer máquina.

    Médias de dados com uma casa decimal caem muitas vezes exatamente em x,xx5, e a soma paralela
    do DuckDB muda o último bit conforme a máquina (21,2249999… aqui, 21,2250000… no runner).
    Arredondar antes para 6 casas apaga esse ruído; depois vale a regra "metade para cima".
    """
    if isinstance(valor, float):
        if not math.isfinite(valor):
            return None  # NaN (correlação de série constante, por exemplo) não é JSON válido
        limpo = Decimal(repr(round(valor, 6)))
        return float(limpo.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    return valor


def limpar(linhas: list[dict]) -> list[dict]:
    return [{k: arredondar(v) for k, v in linha.items()} for linha in linhas]


def exportar(con: duckdb.DuckDBPyConnection, gerado_em: str) -> dict:
    """Agregados prontos para o painel (JSON pequeno, sem dados horários)."""
    tend = tendencias(con)
    return {
        "gerado_em": gerado_em,
        "estacao": {"codigo": "A312", "nome": "Teresina", "fonte": "INMET"},
        "limiares": {
            "dia_muito_quente_c": LIMIAR_DIA_MUITO_QUENTE,
            "noite_quente_c": LIMIAR_NOITE_QUENTE,
            "meses_brobro": list(MESES_BROBRO),
            "meses_secos": list(MESES_SECOS),
        },
        "anual": limpar(tabela(con, "select * from anual order by ano")),
        "mensal": limpar(
            tabela(
                con,
                "select ano, mes, mes_valido, dias_validos::int as dias_validos, temp_max_media, "
                "temp_min_media, temp_media, temp_max_absoluta, temp_min_absoluta, dias_40, "
                "noites_quentes, umidade_min_media, umidade_min_absoluta from mensal order by ano, mes",
            )
        ),
        "mes_mais_quente": limpar(tabela(con, "select * from mes_mais_quente order by ano")),
        "climatologia_mensal": limpar(tabela(con, "select * from climatologia_mensal order by mes")),
        "tendencias": {
            nome: ({k: arredondar(v) for k, v in t.como_dict().items()} if t else None)
            for nome, t in tend.items()
        },
        "descricoes": SERIES_ANUAIS,
    }
