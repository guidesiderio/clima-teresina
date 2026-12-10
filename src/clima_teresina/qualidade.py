"""Controle de qualidade da série horária e regras de cobertura.

Cria no DuckDB, a partir do Parquet horário, as views usadas por todo o resto:

- `horario_bruto`: o Parquet como veio do INMET;
- `horario_flags`: uma coluna booleana por regra de qualidade;
- `horario`: a série limpa, com os valores reprovados trocados por nulo;
- `diario`: máxima, mínima, média, umidade mínima e chuva por dia local, com a marca
  `dia_valido`;
- `cobertura_mensal` e `cobertura_anual`: dias válidos e as marcas `mes_valido`/`ano_valido`.

Os limites estão nas constantes abaixo e explicados em `docs/qualidade.md`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import duckdb

# Faixas físicas aceitas (fora delas o valor é descartado).
FAIXAS = {
    "temperatura_c": (10.0, 46.0),
    "temperatura_max_c": (10.0, 46.0),
    "temperatura_min_c": (10.0, 46.0),
    "orvalho_c": (-5.0, 35.0),
    "umidade_pct": (3.0, 100.0),
    "umidade_min_pct": (3.0, 100.0),
    "umidade_max_pct": (3.0, 100.0),
    "pressao_hpa": (980.0, 1030.0),
    "precipitacao_mm": (0.0, 150.0),
    "vento_velocidade_ms": (0.0, 40.0),
    "vento_rajada_ms": (0.0, 60.0),
    "radiacao_kj_m2": (0.0, 5000.0),
}
# Subida da temperatura em uma hora acima disto é tratada como erro (quedas grandes são
# normais em pancadas de chuva e não são marcadas).
SUBIDA_MAXIMA_HORA = 8.0
# Máxima da hora acima da maior leitura instantânea (início ou fim da hora) por mais que isto.
EXCESSO_MAXIMA_HORA = 4.0
# Mínima da hora abaixo da menor leitura instantânea por mais que isto (folga maior porque
# chuva forte pode derrubar a temperatura por alguns minutos).
EXCESSO_MINIMA_HORA = 6.0

# Um dia é válido com pelo menos 20 horas de temperatura, sendo ao menos 3 das 5 horas da
# madrugada (03h-07h, quando ocorre a mínima) e 3 das 5 da tarde (12h-16h, a máxima).
HORAS_MINIMAS_DIA = 20
HORAS_MINIMAS_JANELA = 3
# Um mês é válido com 80% dos dias válidos. Um ano é válido para médias anuais com 80% dos
# dias válidos e pelo menos 10 meses válidos. Para contagens de calor extremo basta que o pico
# do calor (setembro, outubro e novembro) esteja completo: é quando caem quase todos os dias
# de 40 °C.
FRACAO_MINIMA_MES = 0.8
FRACAO_MINIMA_ANO = 0.8
MESES_VALIDOS_MINIMOS_ANO = 10
MESES_PICO_CALOR = (9, 10, 11)

# Pluviômetro quebrado gravando zero: um ano inteiro sem chuva (2005 e 2006) ou um mês da
# estação chuvosa (janeiro a maio) com zero em quase todas as horas não é plausível em
# Teresina, que recebe uns 1.400 mm por ano. Nesses casos a chuva vira nula.
HORAS_MINIMAS_CHUVA_ANO = 2000
HORAS_MINIMAS_CHUVA_MES = 500
MESES_CHUVOSOS = (1, 2, 3, 4, 5)


def _sql_faixa(coluna: str) -> str:
    minimo, maximo = FAIXAS[coluna]
    return f"({coluna} is not null and ({coluna} < {minimo} or {coluna} > {maximo}))"


def criar_views(con: duckdb.DuckDBPyConnection, pasta_horario: Path | str) -> None:
    padrao = f"{Path(pasta_horario).as_posix()}/*/*.parquet"
    con.execute(
        f"""
        create or replace view horario_bruto as
        select * exclude (ano)
        from read_parquet('{padrao}', hive_partitioning = true)
        """
    )

    flags_faixa = ",\n".join(f"{_sql_faixa(c)} as fora_faixa_{c}" for c in FAIXAS)
    con.execute(
        f"""
        create or replace view horario_flags as
        with base as (
            select *,
                -- o INMET marca o fim do intervalo: o registro das 00h cobre 23h-24h do dia anterior
                cast(data_hora_local - interval 1 hour as date) as dia,
                hour(data_hora_local - interval 1 hour) as hora_inicio,
                lag(temperatura_c) over w as temp_anterior,
                lag(data_hora_utc) over w as hora_anterior
            from horario_bruto
            window w as (order by data_hora_utc)
        ),
        com_anterior as (
            select *,
                case when hora_anterior = data_hora_utc - interval 1 hour
                     then temp_anterior end as temp_hora_anterior,
                sum(precipitacao_mm) over (partition by year(dia)) as chuva_ano,
                count(precipitacao_mm) over (partition by year(dia)) as horas_chuva_ano,
                sum(precipitacao_mm) over (partition by year(dia), month(dia)) as chuva_mes,
                count(precipitacao_mm) over (partition by year(dia), month(dia)) as horas_chuva_mes
            from base
        )
        select *,
            coalesce(precipitacao_mm is not null
                     and ((horas_chuva_ano >= {HORAS_MINIMAS_CHUVA_ANO} and chuva_ano = 0)
                     or (month(dia) in {MESES_CHUVOSOS} and horas_chuva_mes >= {HORAS_MINIMAS_CHUVA_MES}
                         and chuva_mes = 0)), false) as chuva_zerada,
            {flags_faixa},
            coalesce(temperatura_c - temp_hora_anterior >= {SUBIDA_MAXIMA_HORA}, false)
                as salto_temperatura,
            -- greatest/least ignoram nulos no DuckDB, por isso a hora anterior é exigida
            coalesce(temp_hora_anterior is not null
                     and temperatura_max_c - greatest(temperatura_c, temp_hora_anterior)
                         > {EXCESSO_MAXIMA_HORA}, false) as maxima_inconsistente,
            coalesce(temp_hora_anterior is not null
                     and least(temperatura_c, temp_hora_anterior) - temperatura_min_c
                         > {EXCESSO_MINIMA_HORA}, false) as minima_inconsistente,
            coalesce(temperatura_max_c < temperatura_c - 0.5
                     or temperatura_min_c > temperatura_c + 0.5, false) as extremos_invertidos
        from com_anterior
        """
    )

    def limpo(coluna: str, *extras: str) -> str:
        condicoes = [f"fora_faixa_{coluna}", *extras]
        return f"case when {' or '.join(condicoes)} then null else {coluna} end as {coluna}"

    outras = [c for c in FAIXAS if not c.startswith("temperatura_") and c != "precipitacao_mm"]
    con.execute(
        f"""
        create or replace view horario as
        select estacao, data_hora_utc, data_hora_local, dia,
            year(dia) as ano, month(dia) as mes, hora_inicio as hora,
            {limpo("temperatura_c", "salto_temperatura")},
            {limpo("temperatura_max_c", "maxima_inconsistente", "extremos_invertidos", "salto_temperatura")},
            {limpo("temperatura_min_c", "minima_inconsistente", "extremos_invertidos")},
            {limpo("precipitacao_mm", "chuva_zerada")},
            {", ".join(limpo(c) for c in outras)}
        from horario_flags
        """
    )

    con.execute(
        f"""
        create or replace view diario as
        select dia, ano, mes,
            count(temperatura_c) as horas_com_temperatura,
            count(temperatura_c) filter (where hora between 3 and 7) as horas_madrugada,
            count(temperatura_c) filter (where hora between 12 and 16) as horas_tarde,
            greatest(max(temperatura_max_c), max(temperatura_c)) as temp_max,
            least(min(temperatura_min_c), min(temperatura_c)) as temp_min,
            avg(temperatura_c) as temp_media,
            least(min(umidade_min_pct), min(umidade_pct)) as umidade_min,
            avg(umidade_pct) as umidade_media,
            sum(precipitacao_mm) as chuva_mm,
            count(precipitacao_mm) as horas_com_chuva_medida,
            (count(temperatura_c) >= {HORAS_MINIMAS_DIA}
             and count(temperatura_c) filter (where hora between 3 and 7) >= {HORAS_MINIMAS_JANELA}
             and count(temperatura_c) filter (where hora between 12 and 16) >= {HORAS_MINIMAS_JANELA}
            ) as dia_valido
        from horario
        group by dia, ano, mes
        """
    )

    con.execute(
        f"""
        create or replace view cobertura_mensal as
        select ano, mes,
            day(last_day(make_date(ano::int, mes::int, 1))) as dias_no_mes,
            count(*) filter (where dia_valido) as dias_validos,
            count(*) filter (where dia_valido) / day(last_day(make_date(ano::int, mes::int, 1)))
                as fracao_valida,
            count(*) filter (where dia_valido)
                >= {FRACAO_MINIMA_MES} * day(last_day(make_date(ano::int, mes::int, 1))) as mes_valido
        from diario
        group by ano, mes
        """
    )

    con.execute(
        f"""
        create or replace view cobertura_anual as
        with por_ano as (
            select ano,
                sum(dias_validos) as dias_validos,
                count(*) as meses_presentes,
                count(*) filter (where mes_valido) as meses_validos,
                count(*) filter (where mes_valido and mes in {MESES_PICO_CALOR}) as meses_pico_validos
            from cobertura_mensal
            group by ano
        ),
        com_dias as (
            select *, dayofyear(make_date(ano::int, 12, 31)) as dias_no_ano
            from por_ano
        )
        select ano, dias_no_ano, dias_validos,
            dias_validos / dias_no_ano as fracao_valida,
            meses_validos,
            (meses_presentes = 12
             and dias_validos >= {FRACAO_MINIMA_ANO} * dias_no_ano
             and meses_validos >= {MESES_VALIDOS_MINIMOS_ANO}) as ano_valido,
            meses_pico_validos = {len(MESES_PICO_CALOR)} as pico_calor_valido
        from com_dias
        """
    )


def conectar(pasta_horario: Path | str) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect()
    criar_views(con, pasta_horario)
    return con


@dataclass
class ContagemRegra:
    regra: str
    descricao: str
    ocorrencias: int


DESCRICOES_REGRAS = {
    "salto_temperatura": f"temperatura subiu {SUBIDA_MAXIMA_HORA:g} °C ou mais em uma hora",
    "maxima_inconsistente": (
        f"máxima da hora passa a maior leitura instantânea em mais de {EXCESSO_MAXIMA_HORA:g} °C"
    ),
    "minima_inconsistente": (
        f"mínima da hora fica abaixo da menor leitura instantânea em mais de {EXCESSO_MINIMA_HORA:g} °C"
    ),
    "extremos_invertidos": "máxima da hora abaixo da leitura, ou mínima acima (tolerância de 0,5 °C)",
    "chuva_zerada": (
        "chuva zero o ano inteiro, ou num mês de janeiro a maio quase todo medido (pluviômetro parado)"
    ),
}


def contar_regras(con: duckdb.DuckDBPyConnection) -> list[ContagemRegra]:
    regras = list(DESCRICOES_REGRAS)
    regras += [f"fora_faixa_{c}" for c in FAIXAS]
    somas = ", ".join(f"count(*) filter (where {r})" for r in regras)
    valores = con.execute(f"select {somas} from horario_flags").fetchall()[0]
    contagens = []
    for regra, valor in zip(regras, valores, strict=True):
        if regra.startswith("fora_faixa_"):
            coluna = regra.removeprefix("fora_faixa_")
            minimo, maximo = FAIXAS[coluna]
            descricao = f"`{coluna}` fora de [{minimo:g}, {maximo:g}]"
        else:
            descricao = DESCRICOES_REGRAS[regra]
        contagens.append(ContagemRegra(regra, descricao, int(valor)))
    return contagens


def maior_sequencia_repetida(con: duckdb.DuckDBPyConnection) -> tuple[int, str | None]:
    """Maior sequência de horas consecutivas com a mesma temperatura (sinal de sensor travado)."""
    linha = con.execute(
        """
        with x as (
            select data_hora_utc, data_hora_local, temperatura_c,
                lag(temperatura_c) over w as anterior,
                lag(data_hora_utc) over w as hora_anterior
            from horario_bruto where temperatura_c is not null
            window w as (order by data_hora_utc)
        ),
        grupos as (
            select *, sum(case when temperatura_c = anterior
                               and hora_anterior = data_hora_utc - interval 1 hour
                          then 0 else 1 end) over (order by data_hora_utc) as grupo
            from x
        )
        select count(*) as n, strftime(min(data_hora_local), '%Y-%m-%d %H:%M')
        from grupos group by grupo order by n desc, min(data_hora_utc) limit 1
        """
    ).fetchall()
    return (int(linha[0][0]), linha[0][1]) if linha else (0, None)


def _tabela_md(cabecalho: list[str], linhas: list[list]) -> str:
    def fmt(v) -> str:
        if v is None:
            return "–"
        if isinstance(v, bool):
            return "sim" if v else "não"
        if isinstance(v, float):
            return f"{v:.1f}".replace(".", ",")
        return str(v)

    saida = ["| " + " | ".join(cabecalho) + " |", "|" + "---|" * len(cabecalho)]
    saida += ["| " + " | ".join(fmt(v) for v in linha) + " |" for linha in linhas]
    return "\n".join(saida)


def gerar_relatorio(con: duckdb.DuckDBPyConnection, gerado_em: str) -> str:
    """Monta `docs/qualidade.md` a partir das views."""
    regras = contar_regras(con)
    anual = con.execute(
        """
        select c.ano, count(h.data_hora_utc) as horas, count(h.temperatura_c) as horas_temp,
            100.0 * count(h.temperatura_c) / (c.dias_no_ano * 24) as pct_horas,
            c.dias_validos::int, c.meses_validos, c.ano_valido, c.pico_calor_valido
        from cobertura_anual c join horario h using (ano)
        group by c.ano, c.dias_no_ano, c.dias_validos, c.meses_validos, c.ano_valido, c.pico_calor_valido
        order by c.ano
        """
    ).fetchall()
    mensal = con.execute(
        """
        select ano, list(round(100 * fracao_valida)::int order by mes), list(mes order by mes)
        from cobertura_mensal group by ano order by ano
        """
    ).fetchall()
    marcadas = con.execute(
        """
        select strftime(data_hora_local, '%Y-%m-%d %H:%M'), temp_hora_anterior, temperatura_c,
            temperatura_max_c, temperatura_min_c,
            concat_ws(', ',
                case when salto_temperatura then 'salto' end,
                case when maxima_inconsistente then 'máxima' end,
                case when minima_inconsistente then 'mínima' end,
                case when extremos_invertidos then 'invertidos' end)
        from horario_flags
        where salto_temperatura or maxima_inconsistente or minima_inconsistente or extremos_invertidos
        order by data_hora_utc
        """
    ).fetchall()
    travado = maior_sequencia_repetida(con)
    validos = [str(a[0]) for a in anual if a[6]]
    pico = [str(a[0]) for a in anual if a[7]]

    linhas_mensais = []
    for ano, pcts, meses in mensal:
        por_mes = dict(zip(meses, pcts, strict=True))
        linhas_mensais.append([ano, *[por_mes.get(m) for m in range(1, 13)]])

    partes = [
        "# Qualidade dos dados da estação A312 (Teresina)",
        "",
        f"Relatório gerado por `uv run clima-teresina qualidade` em {gerado_em}. "
        "Não edite à mão: rode o comando de novo.",
        "",
        "## Regras",
        "",
        "Cada hora passa pelas regras abaixo. Um valor reprovado vira nulo na view `horario`; "
        "o Parquet original não muda. Quedas bruscas de temperatura não são marcadas porque "
        "pancadas de chuva derrubam a temperatura em 8 a 10 °C numa hora com frequência.",
        "",
        _tabela_md(
            ["Regra", "Descrição", "Horas marcadas"],
            [[f"`{r.regra}`", r.descricao, r.ocorrencias] for r in regras],
        ),
        "",
        'Também foi conferido se o sensor "travou" num valor: a maior sequência de leituras '
        f"horárias idênticas de temperatura tem {travado[0]} horas (começando em {travado[1]}, "
        f"hora local), o que não indica defeito.",
        "",
        "## Cobertura",
        "",
        f"- **Dia válido**: pelo menos {HORAS_MINIMAS_DIA} horas com temperatura, sendo ao menos "
        f"{HORAS_MINIMAS_JANELA} das 5 horas entre 03h e 07h (quando ocorre a mínima) e "
        f"{HORAS_MINIMAS_JANELA} das 5 entre 12h e 16h (a máxima). Em 2020 e 2024 a estação "
        "perdeu muitas noites inteiras; sem a exigência da madrugada, a mínima desses dias "
        "sairia alta demais.",
        f"- **Mês válido**: pelo menos {FRACAO_MINIMA_MES:.0%} dos dias válidos.",
        f"- **Ano válido** (médias e extremos anuais): os 12 meses presentes, "
        f"{FRACAO_MINIMA_ANO:.0%} dos dias válidos e pelo menos {MESES_VALIDOS_MINIMOS_ANO} meses "
        "válidos.",
        "- **Pico do calor válido** (contagem de dias de 40 °C): setembro, outubro e novembro "
        "válidos. Todos os dias de 40 °C registrados caem entre setembro e dezembro, e quase "
        "todos em setembro a novembro.",
        "",
        f"Anos válidos: {', '.join(validos) or 'nenhum'} ({len(validos)} anos).",
        "",
        f"Anos com o pico do calor válido: {', '.join(pico) or 'nenhum'} ({len(pico)} anos).",
        "",
        _tabela_md(
            [
                "Ano",
                "Horas no arquivo",
                "Horas com temperatura",
                "% das horas do ano",
                "Dias válidos",
                "Meses válidos",
                "Ano válido",
                "Pico do calor válido",
            ],
            [list(a) for a in anual],
        ),
        "",
        "### Dias válidos por mês (%)",
        "",
        _tabela_md(["Ano", *[str(m) for m in range(1, 13)]], linhas_mensais),
        "",
        "## Horas com temperatura reprovada",
        "",
        "A temperatura anterior é a leitura da hora imediatamente anterior, quando existe.",
        "",
        _tabela_md(
            ["Hora local", "Temp. anterior", "Temp.", "Máx. da hora", "Mín. da hora", "Regras"],
            [list(m) for m in marcadas],
        ),
        "",
    ]
    return "\n".join(partes)
