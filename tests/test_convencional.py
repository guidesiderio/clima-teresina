import json
import math
import statistics
from datetime import date, timedelta

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from sinteticos import serie_por_dia

from clima_teresina import convencional, metricas, reanalise
from clima_teresina.cli import main
from clima_teresina.metricas import tabela
from clima_teresina.parser import ErroFormato
from clima_teresina.processar import gravar_particoes
from clima_teresina.qualidade import conectar

FIXTURE = "bdmep_82578_trecho.csv"


def _intervalo(inicio: date, fim: date) -> list[date]:
    return [inicio + timedelta(days=i) for i in range((fim - inicio).days + 1)]


def _tabela_conv(linhas: list[dict]) -> pa.Table:
    colunas: dict[str, list] = {f.name: [] for f in convencional.ESQUEMA}
    for linha in linhas:
        for f in convencional.ESQUEMA:
            colunas[f.name].append(linha.get(f.name))
    return pa.Table.from_pydict(colunas, schema=convencional.ESQUEMA)


# ---------------------------------------------------------------- parser


def test_ler_csv_bdmep_fixture_real(fixtures):
    # A fixture contém o cabeçalho completo e 40 linhas reais de 1961-01-01 a 1961-02-09
    # mais uma linha sintética em 1961-02-10 com máxima 52.0 °C (fora da faixa física)
    # para testar o descarte na camada de qualidade.
    metadados, tab = convencional.ler_csv_bdmep((fixtures / FIXTURE).read_bytes())
    assert tab.schema == convencional.ESQUEMA
    assert tab.num_rows == 41
    assert metadados["nome"] == "TERESINA"
    assert metadados["codigo estacao"] == "82578"
    assert metadados["situacao"] == "Fechada"
    linhas = tab.to_pylist()
    # 1961-01-01 tem chuva `null`
    assert linhas[0] == {
        "dia": date(1961, 1, 1),
        "temp_max": 36.0,
        "temp_min": 23.0,
        "temp_media": 29.0,
        "umidade_media": 60.0,
        "umidade_min": 43.0,
        "chuva_mm": None,
    }
    # 1961-01-04 tem chuva `.4` (sem zero antes do ponto)
    assert linhas[3]["dia"] == date(1961, 1, 4)
    assert linhas[3]["chuva_mm"] == pytest.approx(0.4)
    # 1961-02-10 é a linha sintética com máxima fora da faixa
    assert linhas[-1]["dia"] == date(1961, 2, 10)
    assert linhas[-1]["temp_max"] == 52.0


def test_ler_csv_bdmep_virgula_latin1_reordenado_e_faltantes():
    texto = (
        "Nome: TERESINA\r\n"
        "Codigo Estacao: 82578\r\n"
        "Situação: Fechada\r\n"
        "\r\n"
        "COLUNA DESCONHECIDA;TEMPERATURA MÍNIMA, DIÁRIA (°C);Data Medição;"
        "TEMPERATURA MÁXIMA, DIÁRIA (°C);PRECIPITAÇÃO TOTAL (mm);\r\n"
        "99;23,5;1976-01-02;35,4;,8;\r\n"
        "10;-9999;1976-01-01;;null;\r\n"
        "11;21,0;1976-01-02;40,0;0;\r\n"  # duplicata: mantém a primeira
    )
    metadados, tab = convencional.ler_csv_bdmep(texto.encode("latin-1"))
    assert metadados["situacao"] == "Fechada"
    assert tab.num_rows == 2
    linhas = tab.to_pylist()
    assert linhas[0] == {
        "dia": date(1976, 1, 1),
        "temp_max": None,
        "temp_min": None,
        "temp_media": None,
        "umidade_media": None,
        "umidade_min": None,
        "chuva_mm": None,
    }
    assert linhas[1]["dia"] == date(1976, 1, 2)
    assert linhas[1]["temp_max"] == 35.4
    assert linhas[1]["temp_min"] == 23.5
    assert linhas[1]["chuva_mm"] == 0.8


@pytest.mark.parametrize(
    "csv_texto",
    [
        "PRECIPITACAO(mm);TEMPERATURA MAXIMA(C);TEMPERATURA MINIMA(C);\n0;35;23;\n",
        "Data Medicao;PRECIPITACAO(mm);TEMPERATURA MAXIMA(C);\n1961-01-01;0;35;\n",
        "Data Medicao;PRECIPITACAO(mm);TEMPERATURA MINIMA(C);\n1961-01-01;0;23;\n",
        "sem cabecalho nenhum\napenas texto\n",
    ],
)
def test_ler_csv_bdmep_coluna_obrigatoria_faltando(csv_texto):
    with pytest.raises(ErroFormato):
        convencional.ler_csv_bdmep(csv_texto)


# ---------------------------------------------------------------- qualidade


def test_regras_de_qualidade_faixas_e_invertidos(tmp_path):
    tab = _tabela_conv(
        [
            # dia normal
            {
                "dia": date(1980, 1, 1),
                "temp_max": 35.0,
                "temp_min": 22.0,
                "temp_media": 28.0,
                "umidade_media": 70.0,
                "umidade_min": 45.0,
                "chuva_mm": 10.0,
            },
            # fora da faixa em todas as colunas
            {
                "dia": date(1980, 1, 2),
                "temp_max": 48.0,
                "temp_min": 5.0,
                "temp_media": 50.0,
                "umidade_media": 105.0,
                "umidade_min": 1.0,
                "chuva_mm": 200.0,
            },
            # temp_max < temp_min (ambas na faixa): descarta as duas
            {
                "dia": date(1980, 1, 3),
                "temp_max": 22.0,
                "temp_min": 25.0,
                "temp_media": 24.0,
                "umidade_media": 65.0,
                "umidade_min": 40.0,
                "chuva_mm": 0.0,
            },
        ]
    )
    parquet = tmp_path / "conv.parquet"
    pq.write_table(tab, parquet)

    con = duckdb.connect()
    convencional.criar_views(con, parquet)

    diario = tabela(con, "select * from conv_diario order by dia")
    assert diario[0]["temp_max"] == 35.0 and diario[0]["chuva_mm"] == 10.0
    for col in convencional.COLUNAS_MEDIDAS:
        assert diario[1][col] is None, col
    assert diario[2]["temp_max"] is None and diario[2]["temp_min"] is None
    assert diario[2]["temp_media"] == 24.0  # não é afetada pela inversão max/min

    contagens = {r.regra: r.ocorrencias for r in convencional.contar_regras(con)}
    assert contagens["extremos_invertidos"] == 1
    for col in convencional.COLUNAS_MEDIDAS:
        assert contagens[f"fora_faixa_{col}"] == 1


def test_fixture_descarta_valor_fora_da_faixa(fixtures):
    metadados, tab = convencional.ler_csv_bdmep((fixtures / FIXTURE).read_bytes())
    con = duckdb.connect()
    convencional.criar_views(con, tab, metadados)
    contagens = {r.regra: r.ocorrencias for r in convencional.contar_regras(con)}
    assert contagens["fora_faixa_temp_max"] == 1
    assert sum(contagens.values()) == 1
    dia_bad = tabela(con, "select temp_max, temp_min from conv_diario where dia = date '1961-02-10'")[0]
    assert dia_bad["temp_max"] is None
    assert dia_bad["temp_min"] == 22.4


# ---------------------------------------------------------------- cobertura e escalamento


def test_cobertura_por_variavel_anomalia_e_chuva():
    # Dois anos completos (1990 e 1991) com ciclo sazonal forte: jan e fev são 4 °C mais frios.
    # Em 1992, faltam jan e fev só para temp_max (10 meses válidos -> ainda válido, mas média
    # simples sairia quente demais; a técnica climatologia + anomalia devolve o nível correto).
    # Em 1992, temp_min tem só 9 meses válidos (-> inválido) e chuva tem 11 meses (-> None).
    # Em 1993, só temp_min é válido (12 meses), temp_max todo nulo (-> independente por variável).
    linhas = []
    for ano in (1990, 1991, 1992, 1993):
        deslocamento = 1.0 if ano == 1992 else 0.0
        for dia in _intervalo(date(ano, 1, 1), date(ano, 12, 31)):
            sazonal = -4.0 if dia.month in (1, 2) else 0.0
            tmax = 34.0 + sazonal + deslocamento
            tmin = 22.0 + sazonal * 0.5 + deslocamento
            if ano == 1992 and dia.month in (1, 2):
                tmax = None  # 10 meses válidos para temp_max
            if ano == 1992 and dia.month in (1, 2, 3):
                tmin = None  # 9 meses válidos para temp_min -> inválido
            if ano == 1993:
                tmax = None
            chuva = None if (ano == 1992 and dia.month == 12) else 2.0
            linhas.append(
                {
                    "dia": dia,
                    "temp_max": tmax,
                    "temp_min": tmin,
                    "temp_media": 27.0 if ano < 1993 else None,
                    "chuva_mm": chuva,
                }
            )

    con = duckdb.connect()
    convencional.criar_views(con, _tabela_conv(linhas))
    anual = {r["ano"]: r for r in tabela(con, "select * from conv_anual order by ano")}

    # Climatologia inclui 1992 nos meses 3..12:
    #   meses 1–2: média(30, 30) = 30,0; meses 3–12: média(34, 34, 35) = 103/3.
    #   climatologia anual = (2*30 + 10*103/3) / 12; anomalia de 1992 nos 10 meses = 35 - 103/3.
    # Uma média simples de 1992 sem ajuste daria 35,0 °C (+0,72 °C acima do valor ajustado).
    clima_1990 = (2 * 30.0 + 10 * 34.0) / 12
    clima_mes_quente = (34.0 + 34.0 + 35.0) / 3
    clima_anual = (2 * 30.0 + 10 * clima_mes_quente) / 12
    assert anual[1990]["temp_max_media"] == pytest.approx(clima_1990)
    assert anual[1992]["temp_max_valido"] is True
    assert anual[1992]["temp_max_media"] == pytest.approx(clima_anual + (35.0 - clima_mes_quente))
    assert anual[1992]["temp_max_media"] < 34.5  # bem abaixo da média ingênua (35,0 °C)
    assert anual[1992]["temp_min_valido"] is False
    assert anual[1992]["temp_min_media"] is None
    assert anual[1992]["chuva_valido"] is False
    assert anual[1992]["chuva_mm"] is None
    assert anual[1990]["chuva_valido"] is True
    assert anual[1990]["chuva_mm"] == pytest.approx(365 * 2.0)

    # 1993: mínima válida mesmo sem nenhuma máxima
    assert anual[1993]["temp_max_valido"] is False
    assert anual[1993]["temp_max_media"] is None
    assert anual[1993]["temp_min_valido"] is True
    assert anual[1993]["temp_min_media"] is not None


def test_dias_40_e_noites_quentes_escalados_pela_cobertura():
    # Em 2000: outubro tem 25 de 31 dias medidos (80,6 % -> válido), sendo 5 dias ≥ 40 °C
    # e 10 noites ≥ 25 °C. Os demais meses são completos e abaixo dos limiares.
    # Contagem escalada: 5 * 31 / 25 = 6,2 -> 6; 10 * 31 / 25 = 12,4 -> 12.
    # Em 2001: outubro tem só 20 de 31 dias (64,5 % -> inválido) -> pico inválido -> None.
    linhas = []
    for ano in (2000, 2001):
        for dia in _intervalo(date(ano, 1, 1), date(ano, 12, 31)):
            if dia.month == 10:
                limite_dias = 25 if ano == 2000 else 20
                if dia.day > limite_dias:
                    linhas.append({"dia": dia})
                    continue
                tmax = 40.5 if dia.day <= 5 else 35.0
                tmin = 25.5 if dia.day <= 10 else 22.0
            else:
                tmax, tmin = 34.0, 22.0
            linhas.append({"dia": dia, "temp_max": tmax, "temp_min": tmin})

    con = duckdb.connect()
    convencional.criar_views(con, _tabela_conv(linhas))
    mensal = {(r["ano"], r["mes"]): r for r in tabela(con, "select * from conv_mensal where mes = 10")}
    assert mensal[(2000, 10)]["temp_max_mes_valido"] is True
    assert mensal[(2001, 10)]["temp_max_mes_valido"] is False

    anual = {r["ano"]: r for r in tabela(con, "select * from conv_anual order by ano")}
    assert anual[2000]["pico_calor_max_valido"] is True
    assert anual[2000]["dias_40"] == round(5 * 31 / 25)
    assert anual[2000]["pico_calor_min_valido"] is True
    assert anual[2000]["noites_quentes"] == round(10 * 31 / 25)
    assert anual[2001]["pico_calor_max_valido"] is False
    assert anual[2001]["dias_40"] is None
    assert anual[2001]["pico_calor_min_valido"] is False
    assert anual[2001]["noites_quentes"] is None


# ---------------------------------------------------------------- comparação A312, ERA5, tendências, exportar


def _montar_cenario_integrado(tmp_path):
    """Monta 6 anos sintéticos (1998–2003) na convencional e no ERA5, com A312 em 2002–2003."""
    anos = list(range(1998, 2004))
    conv_linhas = []
    era5_cols = {nome: [] for nome in reanalise.ESQUEMA.names}
    a312_dias: dict[date, tuple[float, float]] = {}

    for ano in anos:
        # Tendência conhecida na convencional: +0,5 °C/década na máxima, +0,2 °C/década na mínima
        inc_max = 0.05 * (ano - 1998)
        inc_min = 0.02 * (ano - 1998)
        # Degrau no viés convencional − ERA5 a partir de 2000:
        #   máxima: +0,2 °C nos anos 1990, +0,3 °C nos anos 2000 (estável, amplitude 0,1 <= 0,5)
        #   mínima: -1,2 °C nos anos 1990, -0,2 °C nos anos 2000 (mudança de patamar, amplitude 1,0 > 0,5)
        vies_era5_max = 0.2 if ano < 2000 else 0.3
        vies_era5_min = -1.2 if ano < 2000 else -0.2

        for dia in _intervalo(date(ano, 1, 1), date(ano, 12, 31)):
            var_dia = 0.5 * (dia.toordinal() % 5)
            var_min = 0.3 * (dia.toordinal() % 7)
            c_max = 33.0 + inc_max + var_dia
            c_min = 22.0 + inc_min + var_min
            conv_linhas.append(
                {
                    "dia": dia,
                    "temp_max": c_max,
                    "temp_min": c_min,
                    "temp_media": (c_max + c_min) / 2,
                    "umidade_media": 70.0,
                    "umidade_min": 45.0,
                    "chuva_mm": 1.0,
                }
            )
            era5_cols["dia"].append(dia)
            era5_cols["modelo"].append("era5")
            era5_cols["temp_max"].append(c_max - vies_era5_max)
            era5_cols["temp_min"].append(c_min - vies_era5_min)
            era5_cols["temp_media"].append((c_max + c_min) / 2)
            era5_cols["umidade_min"].append(45.0)
            era5_cols["chuva_mm"].append(1.0)

            if ano >= 2002:
                # A312 com viés conhecido: convencional − A312 = +0,4 °C (max) e -0,3 °C (min)
                a312_dias[dia] = (c_max - 0.4, c_min + 0.3)

    pasta_horario = tmp_path / "horario"
    gravar_particoes(serie_por_dia(a312_dias), pasta_horario)
    arquivo_era5 = tmp_path / "era5.parquet"
    reanalise.salvar(pa.Table.from_pydict(era5_cols, schema=reanalise.ESQUEMA), arquivo_era5)

    con = conectar(pasta_horario)
    metricas.criar_views(con)
    reanalise.criar_views(con, arquivo_era5)
    meta = {"nome": "TERESINA", "codigo estacao": "82578", "situacao": "Fechada"}
    convencional.criar_views(con, _tabela_conv(conv_linhas), meta)
    return con, pasta_horario, arquivo_era5


def test_comparacao_a312_vies_era5_tendencias_e_exportar(tmp_path):
    con, _, _ = _montar_cenario_integrado(tmp_path)

    comp = convencional.comparar_a312(con)
    totais = {r["variavel"]: r for r in comp.total}
    assert totais["temp_max"]["dias"] == 730
    assert totais["temp_max"]["vies"] == pytest.approx(0.4)
    assert totais["temp_max"]["reqm"] == pytest.approx(0.4)
    assert totais["temp_max"]["correlacao"] == pytest.approx(1.0)
    assert totais["temp_min"]["vies"] == pytest.approx(-0.3)
    assert totais["temp_min"]["reqm"] == pytest.approx(0.3)
    assert [r["ano"] for r in comp.por_ano] == [2002, 2003]

    decadas = {r["decada"]: r for r in convencional.vies_era5_por_decada(con)}
    assert set(decadas) == {1990, 2000}
    assert decadas[1990]["vies_temp_max"] == pytest.approx(0.2)
    assert decadas[2000]["vies_temp_max"] == pytest.approx(0.3)
    assert decadas[1990]["vies_temp_min"] == pytest.approx(-1.2)
    assert decadas[2000]["vies_temp_min"] == pytest.approx(-0.2)

    estabilidade = convencional.avaliar_estabilidade_vies(list(decadas.values()))
    assert estabilidade["temp_max"]["mudanca_patamar"] is False
    assert estabilidade["temp_min"]["mudanca_patamar"] is True
    assert estabilidade["temp_min"]["amplitude"] == pytest.approx(1.0)

    tend = convencional.tendencias(con)
    assert tend["convencional_temp_max"]["inclinacao_por_decada"] == pytest.approx(0.5, abs=0.02)
    assert tend["convencional_temp_max"]["significativa"] is True
    assert tend["convencional_temp_min"]["inclinacao_por_decada"] == pytest.approx(0.2, abs=0.02)
    assert tend["era5_mesmos_anos_temp_max"]["n"] == 6
    assert tend["era5_mesmos_anos_temp_min"]["n"] == 6

    dados = convencional.exportar(con, "2026-12-12")
    texto = json.dumps(dados, allow_nan=False)
    carregado = json.loads(texto)
    assert carregado["estacao"]["codigo"] == "82578"
    assert carregado["estacao"]["situacao"] == "Fechada"
    assert carregado["estacao"]["primeiro_dia"] == "1998-01-01"
    assert carregado["estacao"]["ultimo_dia"] == "2003-12-31"
    assert len(carregado["anual"]) == 6
    assert carregado["regras"]["total_descartes"] == 0
    assert carregado["estabilidade_vies_era5"]["temp_min"]["mudanca_patamar"] is True


def test_exportar_sem_nan_mesmo_com_serie_constante(tmp_path):
    # Série constante: `corr` no DuckDB devolve NaN; `exportar` deve converter para None.
    dias = _intervalo(date(2020, 1, 1), date(2020, 12, 31))
    conv_linhas = [{"dia": d, "temp_max": 35.0, "temp_min": 23.0} for d in dias]
    a312_dias = {d: (35.0, 23.0) for d in dias}
    pasta_horario = tmp_path / "horario"
    gravar_particoes(serie_por_dia(a312_dias), pasta_horario)

    con = conectar(pasta_horario)
    metricas.criar_views(con)
    convencional.criar_views(con, _tabela_conv(conv_linhas))

    dados = convencional.exportar(con, "2026-12-12")
    # allow_nan=False garante ausência total de NaN/Infinity em qualquer nível
    json.dumps(dados, allow_nan=False)
    for item in dados["comparacao_a312"]["total"]:
        assert item["correlacao"] is None
    assert not any(
        isinstance(v, float) and not math.isfinite(v)
        for linha in dados["comparacao_a312"]["por_ano"]
        for v in linha.values()
    )


def test_comparacao_a312_correlacao_bate_com_statistics(tmp_path):
    dias = _intervalo(date(2021, 1, 1), date(2021, 3, 31))
    conv_max = [33.0 + (i % 7) * 0.6 for i in range(len(dias))]
    a312_max = [32.5 + (i % 7) * 0.5 + (i % 3) * 0.2 for i in range(len(dias))]
    conv_linhas = [{"dia": d, "temp_max": cm, "temp_min": 22.0} for d, cm in zip(dias, conv_max, strict=True)]
    a312_dias = {d: (am, 22.0) for d, am in zip(dias, a312_max, strict=True)}
    pasta_horario = tmp_path / "horario"
    gravar_particoes(serie_por_dia(a312_dias), pasta_horario)

    con = conectar(pasta_horario)
    metricas.criar_views(con)
    convencional.criar_views(con, _tabela_conv(conv_linhas))

    total_max = next(r for r in convencional.comparar_a312(con).total if r["variavel"] == "temp_max")
    assert total_max["correlacao"] == pytest.approx(statistics.correlation(conv_max, a312_max))


# ---------------------------------------------------------------- CLI


def test_cli_convencional_arquivo_ausente_devolve_1(tmp_path, capsys):
    codigo = main(
        [
            "convencional",
            "--arquivo",
            str(tmp_path / "nao_existe.csv"),
            "--saida",
            str(tmp_path / "convencional.json"),
        ]
    )
    assert codigo == 1
    erro = capsys.readouterr().err
    assert "não encontrado" in erro
    assert "Traceback" not in erro


def test_cli_convencional_gera_json_e_imprime_resumo(tmp_path, capsys):
    _, pasta_horario, arquivo_era5 = _montar_cenario_integrado(tmp_path)
    # Grava CSV sintético compatível com o cenário
    linhas_csv = [
        "Nome: TERESINA",
        "Codigo Estacao: 82578",
        "Situacao: Fechada",
        "",
        "Data Medicao;TEMPERATURA MAXIMA, DIARIA(°C);TEMPERATURA MINIMA, DIARIA(°C);",
    ]
    for ano in range(1998, 2004):
        inc = 0.05 * (ano - 1998)
        for dia in _intervalo(date(ano, 1, 1), date(ano, 12, 31)):
            linhas_csv.append(f"{dia.isoformat()};{33.0 + inc:.2f};{22.0:.2f};")
    arquivo_csv = tmp_path / "82578.csv"
    arquivo_csv.write_text("\n".join(linhas_csv) + "\n", encoding="utf-8")
    saida = tmp_path / "convencional.json"

    codigo = main(
        [
            "--pasta-horario",
            str(pasta_horario),
            "convencional",
            "--arquivo",
            str(arquivo_csv),
            "--arquivo-era5",
            str(arquivo_era5),
            "--saida",
            str(saida),
        ]
    )
    assert codigo == 0
    assert saida.exists()
    dados = json.loads(saida.read_text(encoding="utf-8"))
    assert dados["estacao"]["codigo"] == "82578"
    out = capsys.readouterr().out
    assert "Anos válidos:" in out
    assert "Convencional − A312" in out
    assert " * convencional_temp_max" in out
