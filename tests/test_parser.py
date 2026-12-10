from datetime import date, datetime

import pytest

from clima_teresina.parser import (
    ErroFormato,
    converter_data,
    converter_hora,
    converter_numero,
    ler_csv_inmet,
    mapear_coluna,
    normalizar,
)


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("23,8", 23.8),
        (",6", 0.6),
        ("-,4", -0.4),
        ("0", 0.0),
        ("1002,9", 1002.9),
        ("-9999", None),
        ("", None),
        ("  ", None),
        ("-9999,0", None),
        ("abc", None),
    ],
)
def test_converter_numero(texto, esperado):
    assert converter_numero(texto) == esperado


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("0000 UTC", 0), ("1200 UTC", 12), ("2300 UTC", 23), ("00:00", 0), ("21:00", 21), ("0900", 9), ("7", 7)],
)
def test_converter_hora(texto, esperado):
    assert converter_hora(texto) == esperado


@pytest.mark.parametrize("texto", ["2430 UTC", "12:30", "", "abc"])
def test_converter_hora_invalida(texto):
    with pytest.raises(ErroFormato):
        converter_hora(texto)


@pytest.mark.parametrize("texto", ["2023/01/31", "2023-01-31", "31/01/2023"])
def test_converter_data(texto):
    assert converter_data(texto) == date(2023, 1, 31)


def test_converter_data_invalida():
    with pytest.raises(ErroFormato):
        converter_data("31.01.2023")


def test_normalizar_tira_acentos_e_espacos():
    assert normalizar("  Precipitação   total, horário (mm) ") == "PRECIPITACAO TOTAL, HORARIO (MM)"


@pytest.mark.parametrize(
    ("cabecalho", "coluna"),
    [
        ("DATA (YYYY-MM-DD)", "data"),
        ("Data", "data"),
        ("HORA (UTC)", "hora"),
        ("Hora UTC", "hora"),
        ("TEMPERATURA DO AR - BULBO SECO, HORARIA (°C)", "temperatura_c"),
        ("TEMPERATURA MÁXIMA NA HORA ANT. (AUT) (°C)", "temperatura_max_c"),
        ("TEMPERATURA MÍNIMA NA HORA ANT. (AUT) (°C)", "temperatura_min_c"),
        ("TEMPERATURA ORVALHO MAX. NA HORA ANT. (AUT) (°C)", "orvalho_max_c"),
        ("TEMPERATURA DO PONTO DE ORVALHO (°C)", "orvalho_c"),
        ("PRESSÃO ATMOSFERICA MAX.NA HORA ANT. (AUT) (mB)", "pressao_max_hpa"),
        ("PRESSAO ATMOSFERICA AO NIVEL DA ESTACAO, HORARIA (mB)", "pressao_hpa"),
        ("UMIDADE REL. MIN. NA HORA ANT. (AUT) (%)", "umidade_min_pct"),
        ("UMIDADE RELATIVA DO AR, HORARIA (%)", "umidade_pct"),
        ("RADIACAO GLOBAL (Kj/m²)", "radiacao_kj_m2"),
        ("VENTO, RAJADA MAXIMA (m/s)", "vento_rajada_ms"),
        ("VENTO, DIREÇÃO HORARIA (gr) (° (gr))", "vento_direcao_graus"),
        ("", None),
        ("COLUNA NOVA", None),
    ],
)
def test_mapear_coluna(cabecalho, coluna):
    assert mapear_coluna(cabecalho) == coluna


def test_layout_antigo_2005(fixtures):
    arquivo = ler_csv_inmet((fixtures / "inmet_2005_trecho.csv").read_bytes())
    tabela = arquivo.tabela
    assert arquivo.metadados["CODIGO (WMO)"] == "A312"
    assert arquivo.metadados["ESTACAO"] == "TERESINA"
    assert tabela.num_rows == 26
    assert arquivo.colunas_ignoradas == []
    linhas = tabela.to_pylist()
    # 12:00 UTC sem dados (-9999)
    assert linhas[0]["temperatura_c"] is None
    assert linhas[0]["data_hora_local"] == datetime(2005, 5, 13, 9)
    # 20:00 UTC = 17:00 em Teresina, com umidade mínima faltante
    linha = next(r for r in linhas if r["data_hora_local"] == datetime(2005, 5, 13, 17))
    assert linha["temperatura_c"] == 32.8
    assert linha["temperatura_max_c"] == 33.4
    assert linha["umidade_pct"] == 78
    assert linha["umidade_min_pct"] is None
    assert linha["radiacao_kj_m2"] == 59.6
    assert linha["estacao"] == "A312"


def test_layout_novo_2023_e_fuso(fixtures):
    arquivo = ler_csv_inmet((fixtures / "inmet_2023_trecho.csv").read_bytes())
    linhas = arquivo.tabela.to_pylist()
    primeira = linhas[0]
    # 2023-01-01 00:00 UTC ainda é 31 de dezembro em Teresina (UTC-3)
    assert primeira["data_hora_utc"].isoformat() == "2023-01-01T00:00:00+00:00"
    assert primeira["data_hora_local"] == datetime(2022, 12, 31, 21)
    assert primeira["data_local"] == date(2022, 12, 31)
    assert primeira["temperatura_c"] == 23.8
    assert primeira["vento_velocidade_ms"] == 0.6  # veio como ",6"
    assert primeira["radiacao_kj_m2"] is None  # campo vazio
    assert linhas[3]["data_local"] == date(2023, 1, 1)
    vazia = next(r for r in linhas if r["data_hora_utc"].isoformat() == "2023-10-08T11:00:00+00:00")
    assert all(vazia[c] is None for c in ("temperatura_c", "umidade_pct", "precipitacao_mm"))


def test_layout_2019_com_metadado_estranho(fixtures):
    arquivo = ler_csv_inmet((fixtures / "inmet_2019_trecho.csv").read_bytes())
    assert arquivo.tabela.num_rows == 5
    assert arquivo.tabela.column("temperatura_c").to_pylist()[0] == 28.4


def test_linhas_repetidas_ficam_com_a_primeira():
    texto = (
        "CODIGO (WMO):;A999\n"
        "Data;Hora UTC;TEMPERATURA DO AR - BULBO SECO, HORARIA (°C);\n"
        "2023/01/01;0100 UTC;25,0;\n"
        "2023/01/01;0000 UTC;24,0;\n"
        "2023/01/01;0100 UTC;99,0;\n"
        ";;;\n"
    )
    arquivo = ler_csv_inmet(texto)
    assert arquivo.linhas_duplicadas == 1
    assert arquivo.tabela.column("temperatura_c").to_pylist() == [24.0, 25.0]
    assert arquivo.tabela.column("estacao").to_pylist() == ["A999", "A999"]
    assert arquivo.tabela.column("umidade_pct").null_count == 2  # coluna ausente vira nula


def test_cabecalho_ausente():
    with pytest.raises(ErroFormato):
        ler_csv_inmet("a;b\n1;2\n")


def test_sem_temperatura():
    with pytest.raises(ErroFormato):
        ler_csv_inmet("Data;Hora UTC;UMIDADE RELATIVA DO AR, HORARIA (%);\n2023/01/01;0000 UTC;80;\n")


def test_linha_curta_vira_erro_de_formato():
    with pytest.raises(ErroFormato, match="sem data ou hora"):
        ler_csv_inmet("Data;Hora UTC;TEMPERATURA DO AR - BULBO SECO, HORARIA (°C);\n2023/01/01\n")


def test_crlf_bom_e_coluna_desconhecida():
    texto = (
        "\ufeffCODIGO (WMO):;A312\r\n"
        "Data;Hora UTC;TEMPERATURA DO AR - BULBO SECO, HORARIA (°C);COLUNA NOVA (x);\r\n"
        "2023/01/01;0000 UTC;24,0;7;\r\n"
    )
    arquivo = ler_csv_inmet(texto.encode("utf-8"))
    assert arquivo.colunas_ignoradas == ["COLUNA NOVA (x)"]
    assert arquivo.tabela.column("temperatura_c").to_pylist() == [24.0]


def test_arquivo_so_com_metadados():
    arquivo = ler_csv_inmet(
        "CODIGO (WMO):;A312\nData;Hora UTC;TEMPERATURA DO AR - BULBO SECO, HORARIA (°C);\n"
    )
    assert arquivo.tabela.num_rows == 0
