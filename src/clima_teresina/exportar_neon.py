"""Exporta as tabelas diária, mensal e anual do histórico para o Neon (schema `clima_teresina`).

Serve à fonte `neon` do agente texto → SQL (`clima_teresina.agente`), que consulta o banco em
linguagem natural. Por isso cada tabela e cada coluna leva um comentário em português: é o que o
modelo lê para montar o SQL.

A carga é idempotente e atômica: os dados vão por COPY para uma tabela temporária e, numa única
transação, entram na tabela final com `insert ... on conflict do update`; chaves que sumiram do
histórico (raro, só se o INMET retirar dias) são apagadas. Nada fora do schema é tocado.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import duckdb

from clima_teresina.coleta import SCHEMA

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Coluna:
    nome: str
    tipo: str  # tipo no Postgres
    descricao: str


@dataclass(frozen=True)
class Tabela:
    nome: str
    descricao: str
    chave: tuple[str, ...]
    colunas: tuple[Coluna, ...]
    origem: str  # view do DuckDB (de `qualidade.criar_views` + `metricas.criar_views`)

    @property
    def nome_completo(self) -> str:
        return f"{SCHEMA}.{self.nome}"

    @property
    def nomes(self) -> list[str]:
        return [c.nome for c in self.colunas]


_NOTA_DIA = (
    "O dia vai das 00h às 24h no horário de Teresina (America/Fortaleza, UTC-3); cada registro "
    "horário do INMET conta para a hora em que o intervalo começa."
)

TABELAS: tuple[Tabela, ...] = (
    Tabela(
        nome="diario",
        descricao=(
            "Resumo diário da estação automática A312 do INMET em Teresina-PI, desde 2004-11-24. "
            "Uma linha por dia com pelo menos uma hora medida. Use só dias com dia_valido = true "
            "para médias e contagens. " + _NOTA_DIA
        ),
        chave=("dia",),
        colunas=(
            Coluna("dia", "date", "Data local (Teresina)."),
            Coluna("ano", "smallint", "Ano da data."),
            Coluna("mes", "smallint", "Mês da data (1 a 12)."),
            Coluna("horas_com_temperatura", "smallint", "Horas do dia com temperatura medida (0 a 24)."),
            Coluna("temp_max", "real", "Temperatura máxima do dia, em °C."),
            Coluna("temp_min", "real", "Temperatura mínima do dia, em °C."),
            Coluna("temp_media", "real", "Média das temperaturas horárias do dia, em °C."),
            Coluna("umidade_min", "real", "Umidade relativa mínima do dia, em %."),
            Coluna("umidade_media", "real", "Média da umidade relativa horária do dia, em %."),
            Coluna("chuva_mm", "real", "Chuva acumulada no dia, em mm (nula se o pluviômetro falhou)."),
            Coluna(
                "dia_valido",
                "boolean",
                "Dia com cobertura suficiente: 20 horas medidas ou mais, incluindo madrugada e tarde.",
            ),
            Coluna("mes_valido", "boolean", "O mês deste dia tem 80% ou mais dos dias válidos."),
        ),
        origem="""
            select d.dia, d.ano, d.mes, d.horas_com_temperatura, d.temp_max, d.temp_min,
                d.temp_media, d.umidade_min, d.umidade_media, d.chuva_mm, d.dia_valido, m.mes_valido
            from diario d join cobertura_mensal m using (ano, mes)
            order by d.dia
        """,
    ),
    Tabela(
        nome="mensal",
        descricao=(
            "Resumo mensal da estação A312 do INMET em Teresina-PI, calculado só com os dias "
            "válidos. Compare meses apenas quando mes_valido = true."
        ),
        chave=("ano", "mes"),
        colunas=(
            Coluna("ano", "smallint", "Ano."),
            Coluna("mes", "smallint", "Mês (1 a 12)."),
            Coluna("mes_valido", "boolean", "Mês com 80% ou mais dos dias válidos."),
            Coluna("dias_validos", "smallint", "Dias válidos no mês."),
            Coluna("dias_no_mes", "smallint", "Número de dias do mês no calendário."),
            Coluna("temp_max_media", "real", "Média das máximas diárias, em °C."),
            Coluna("temp_min_media", "real", "Média das mínimas diárias, em °C."),
            Coluna("temp_media", "real", "Média das temperaturas médias diárias, em °C."),
            Coluna("temp_max_absoluta", "real", "Maior máxima diária do mês, em °C."),
            Coluna("temp_min_absoluta", "real", "Menor mínima diária do mês, em °C."),
            Coluna("dias_40", "smallint", "Dias válidos com máxima de 40 °C ou mais."),
            Coluna("noites_quentes", "smallint", "Dias válidos com mínima de 25 °C ou mais."),
            Coluna("umidade_min_media", "real", "Média das umidades mínimas diárias, em %."),
            Coluna("umidade_min_absoluta", "real", "Menor umidade relativa do mês, em %."),
        ),
        origem="""
            select ano, mes, mes_valido, dias_validos, dias_no_mes, temp_max_media, temp_min_media,
                temp_media, temp_max_absoluta, temp_min_absoluta, dias_40, noites_quentes,
                umidade_min_media, umidade_min_absoluta
            from mensal order by ano, mes
        """,
    ),
    Tabela(
        nome="anual",
        descricao=(
            "Resumo anual da estação A312 do INMET em Teresina-PI. Médias anuais só existem quando "
            "ano_valido = true; dias_40 só quando pico_calor_valido = true. As médias são a "
            "climatologia somada à anomalia dos meses válidos, e as contagens são escaladas pela "
            "cobertura de cada mês (veja docs/DECISOES.md do repositório clima-teresina). "
            "B-R-O-BRÓ é o período quente e seco de setembro a dezembro."
        ),
        chave=("ano",),
        colunas=(
            Coluna("ano", "smallint", "Ano."),
            Coluna("ano_valido", "boolean", "Ano com 12 meses presentes, 80% dos dias e 10 meses válidos."),
            Coluna("pico_calor_valido", "boolean", "Setembro, outubro e novembro válidos."),
            Coluna("dias_validos", "smallint", "Dias válidos no ano."),
            Coluna("temp_max_media", "real", "Média anual das máximas diárias, em °C."),
            Coluna("temp_min_media", "real", "Média anual das mínimas diárias, em °C."),
            Coluna("temp_media", "real", "Temperatura média anual, em °C."),
            Coluna("temp_max_absoluta", "real", "Maior máxima diária do ano, em °C."),
            Coluna("temp_min_absoluta", "real", "Menor mínima diária do ano, em °C."),
            Coluna("dias_40", "smallint", "Dias com máxima de 40 °C ou mais no ano."),
            Coluna("noites_quentes", "smallint", "Noites com mínima de 25 °C ou mais no ano."),
            Coluna("brobro_temp_max", "real", "Média das máximas de setembro a dezembro (B-R-O-BRÓ), em °C."),
            Coluna("brobro_temp_min", "real", "Média das mínimas de setembro a dezembro, em °C."),
            Coluna(
                "seco_umidade_min_media", "real", "Média da umidade mínima diária de julho a outubro, em %."
            ),
            Coluna("seco_umidade_min_absoluta", "real", "Menor umidade relativa de julho a outubro, em %."),
        ),
        origem="""
            select ano, ano_valido, pico_calor_valido, dias_validos, temp_max_media, temp_min_media,
                temp_media, temp_max_absoluta, temp_min_absoluta, dias_40, noites_quentes,
                brobro_temp_max, brobro_temp_min, seco_umidade_min_media, seco_umidade_min_absoluta
            from anual order by ano
        """,
    ),
)


def _literal(texto: str) -> str:
    return "'" + texto.replace("'", "''") + "'"


def ddl(tabela: Tabela) -> list[str]:
    """Comandos que criam a tabela (se faltar) e (re)escrevem os comentários."""
    colunas = ",\n    ".join(f"{c.nome} {c.tipo}" for c in tabela.colunas)
    comandos = [
        f"create schema if not exists {SCHEMA}",
        f"create table if not exists {tabela.nome_completo} (\n    {colunas},\n"
        f"    primary key ({', '.join(tabela.chave)})\n)",
        f"comment on table {tabela.nome_completo} is {_literal(tabela.descricao)}",
    ]
    comandos += [
        f"comment on column {tabela.nome_completo}.{c.nome} is {_literal(c.descricao)}"
        for c in tabela.colunas
    ]
    return comandos


def sql_upsert(tabela: Tabela, temporaria: str) -> str:
    nomes = ", ".join(tabela.nomes)
    atualizar = ", ".join(f"{n} = excluded.{n}" for n in tabela.nomes if n not in tabela.chave)
    return (
        f"insert into {tabela.nome_completo} ({nomes}) select {nomes} from {temporaria} "
        f"on conflict ({', '.join(tabela.chave)}) do update set {atualizar}"
    )


def sql_apagar_ausentes(tabela: Tabela, temporaria: str) -> str:
    chave = ", ".join(tabela.chave)
    return f"delete from {tabela.nome_completo} where ({chave}) not in (select {chave} from {temporaria})"


def linhas(con_duck: duckdb.DuckDBPyConnection, tabela: Tabela) -> list[tuple]:
    resultado = con_duck.execute(tabela.origem)
    obtidas = [d[0] for d in resultado.description]
    if obtidas != tabela.nomes:
        raise ValueError(f"colunas de {tabela.nome} não batem: {obtidas} != {tabela.nomes}")
    return resultado.fetchall()


def carregar(con_pg, tabela: Tabela, dados: list[tuple]) -> int:
    """Grava `dados` na tabela do Neon dentro da transação corrente. Devolve o total de linhas."""
    temporaria = f"carga_{tabela.nome}"
    for comando in ddl(tabela):
        con_pg.execute(comando)
    con_pg.execute(
        f"create temporary table {temporaria} (like {tabela.nome_completo} including defaults) on commit drop"
    )
    with (
        con_pg.cursor() as cur,
        cur.copy(f"copy {temporaria} ({', '.join(tabela.nomes)}) from stdin") as copia,
    ):
        for linha in dados:
            copia.write_row(linha)
    con_pg.execute(sql_upsert(tabela, temporaria))
    apagadas = con_pg.execute(sql_apagar_ausentes(tabela, temporaria)).rowcount
    if apagadas:
        logger.warning("%s: %d linhas sumiram do histórico e foram apagadas", tabela.nome, apagadas)
    return con_pg.execute(f"select count(*) from {tabela.nome_completo}").fetchone()[0]


class ErroExportacao(RuntimeError):
    pass


def exportar(con_duck: duckdb.DuckDBPyConnection, database_url: str) -> dict[str, int]:
    """Exporta todas as tabelas numa única transação. Devolve as linhas por tabela."""
    import psycopg

    preparadas = [(t, linhas(con_duck, t)) for t in TABELAS]
    try:
        with psycopg.connect(database_url, connect_timeout=30) as con_pg, con_pg.transaction():
            return {t.nome: carregar(con_pg, t, dados) for t, dados in preparadas}
    except psycopg.Error as erro:
        raise ErroExportacao(f"falha no banco: {type(erro).__name__}: {str(erro).strip()[:300]}") from None
