from datetime import UTC, datetime, timedelta

import pyarrow as pa
import pytest

from clima_teresina.parser import COLUNAS_MEDIDAS, ESQUEMA, FUSO_LOCAL
from clima_teresina.processar import gravar_particoes
from clima_teresina.qualidade import conectar, contar_regras, gerar_relatorio, maior_sequencia_repetida


def _dia_tipico(hora_local: int) -> float:
    """Curva diária simples: 23 °C às 6h, 35 °C às 15h."""
    return 23.0 + 12.0 * max(0.0, 1 - abs(hora_local - 15) / 9)


def montar_horario(inicio: datetime, horas: int, ajustes=None, remover=()) -> pa.Table:
    """Série horária sintética em UTC. `ajustes[i]` sobrescreve colunas da hora i."""
    ajustes = ajustes or {}
    colunas = {f.name: [] for f in ESQUEMA}
    for i in range(horas):
        if i in remover:
            continue
        utc = inicio + timedelta(hours=i)
        local = utc.astimezone(FUSO_LOCAL).replace(tzinfo=None)
        temp = _dia_tipico(local.hour)
        valores = dict.fromkeys(COLUNAS_MEDIDAS)
        valores |= {
            "temperatura_c": temp,
            "temperatura_max_c": temp + 0.3,
            "temperatura_min_c": temp - 0.3,
            "umidade_pct": 60.0,
            "precipitacao_mm": 0.0,
        }
        valores |= ajustes.get(i, {})
        colunas["estacao"].append("A312")
        colunas["data_hora_utc"].append(utc)
        colunas["data_hora_local"].append(local)
        colunas["data_local"].append(local.date())
        for nome in COLUNAS_MEDIDAS:
            colunas[nome].append(valores[nome])
    return pa.Table.from_pydict(colunas, schema=ESQUEMA)


# 2023-01-01 04:00 UTC = 01:00 local. O INMET marca o fim do intervalo, então a leitura
# i cobre a hora local que começa em i: as horas i = 0..23 formam o dia 2023-01-01.
INICIO = datetime(2023, 1, 1, 4, tzinfo=UTC)


@pytest.fixture
def con_com(tmp_path):
    def criar(tabela: pa.Table):
        gravar_particoes(tabela, tmp_path / "horario")
        return conectar(tmp_path / "horario")

    return criar


def test_dia_completo_e_extremos(con_com):
    con = con_com(montar_horario(INICIO, 24))
    dia = con.execute("select horas_com_temperatura, temp_max, temp_min, dia_valido from diario").fetchall()
    assert dia == [(24, pytest.approx(35.3), pytest.approx(22.7), True)]


def test_salto_de_temperatura_vira_nulo(con_com):
    # 10h local (i=10) sobe de ~27 °C para 40 °C
    con = con_com(montar_horario(INICIO, 24, {10: {"temperatura_c": 40.0, "temperatura_max_c": 40.0}}))
    linha = con.execute("select salto_temperatura from horario_flags where hora_inicio = 10").fetchall()
    assert linha == [(True,)]
    temp, maxima = con.execute(
        "select temperatura_c, temperatura_max_c from horario where hora = 10"
    ).fetchall()[0]
    assert temp is None and maxima is None
    assert con.execute("select temp_max from diario").fetchall()[0][0] == pytest.approx(35.3)


def test_queda_brusca_nao_e_marcada(con_com):
    # pancada de chuva às 16h: de ~33,7 °C para 24 °C, e a noite segue fresca
    ajuste = {16: {"temperatura_c": 24.0, "temperatura_min_c": 23.8, "temperatura_max_c": 33.7}}
    ajuste |= {
        h: {"temperatura_c": 24.0, "temperatura_min_c": 23.8, "temperatura_max_c": 24.2}
        for h in range(17, 24)
    }
    con = con_com(montar_horario(INICIO, 24, ajuste))
    regras = {r.regra: r.ocorrencias for r in contar_regras(con)}
    assert regras["salto_temperatura"] == 0
    assert regras["minima_inconsistente"] == 0
    assert regras["maxima_inconsistente"] == 0


def test_maxima_da_hora_inconsistente(con_com):
    con = con_com(montar_horario(INICIO, 24, {12: {"temperatura_max_c": 41.0}}))
    assert con.execute("select temperatura_max_c from horario where hora = 12").fetchall() == [(None,)]


def test_maxima_sem_hora_anterior_nao_e_julgada(con_com):
    # sem a leitura das 11h não dá para saber se a máxima das 12h é absurda
    con = con_com(montar_horario(INICIO, 24, {12: {"temperatura_max_c": 41.0}}, remover={11}))
    assert con.execute("select temperatura_max_c from horario where hora = 12").fetchall() == [(41.0,)]


def test_fora_da_faixa(con_com):
    con = con_com(montar_horario(INICIO, 24, {3: {"umidade_pct": 120.0, "radiacao_kj_m2": 6000.0}}))
    regras = {r.regra: r.ocorrencias for r in contar_regras(con)}
    assert regras["fora_faixa_umidade_pct"] == 1
    assert regras["fora_faixa_radiacao_kj_m2"] == 1
    assert con.execute("select umidade_pct from horario where hora = 3").fetchall() == [(None,)]


def test_dia_sem_madrugada_nao_e_valido(con_com):
    # 21 horas com dado, mas faltam 03h a 05h: sobram só 2 horas na janela da madrugada
    con = con_com(montar_horario(INICIO, 24, remover={3, 4, 5}))
    assert con.execute("select horas_com_temperatura, dia_valido from diario").fetchall() == [(21, False)]


def test_dia_com_poucas_horas_nao_e_valido(con_com):
    con = con_com(montar_horario(INICIO, 24, remover={0, 1, 9, 10, 20}))
    assert con.execute("select dia_valido from diario").fetchall() == [(False,)]


def test_cobertura_mensal_e_anual(con_com):
    inicio = INICIO
    horas = 365 * 24
    # tira 10 dias de setembro (dias 244 a 253 do ano) e todo o mês de fevereiro
    remover = {d * 24 + h for d in range(243, 253) for h in range(24)}
    remover |= {d * 24 + h for d in range(31, 59) for h in range(24)}
    con = con_com(montar_horario(inicio, horas, remover=remover))
    mensal = dict(con.execute("select mes, mes_valido from cobertura_mensal where ano = 2023").fetchall())
    assert mensal[9] is False  # 20 de 30 dias
    assert mensal[10] is True
    assert 2 not in mensal or mensal[2] is False
    ano = con.execute(
        "select dias_validos, meses_validos, ano_valido, pico_calor_valido "
        "from cobertura_anual where ano = 2023"
    ).fetchall()[0]
    assert ano == (365 - 10 - 28, 10, False, False)


def test_ano_valido(con_com):
    con = con_com(montar_horario(INICIO, 365 * 24))
    assert con.execute("select ano_valido, pico_calor_valido from cobertura_anual").fetchall() == [
        (True, True)
    ]


def test_sequencia_repetida_e_relatorio(con_com):
    ajustes = {i: {"temperatura_c": 25.0} for i in range(2, 9)}
    con = con_com(montar_horario(INICIO, 24, ajustes))
    assert maior_sequencia_repetida(con) == (7, "2023-01-01 03:00")
    texto = gerar_relatorio(con, "2026-12-09")
    assert "# Qualidade dos dados" in texto
    assert "| 2023 |" in texto


def test_chuva_zerada_no_ano_inteiro_vira_nula(con_com):
    con = con_com(montar_horario(INICIO, 100 * 24))
    regras = {r.regra: r.ocorrencias for r in contar_regras(con)}
    assert regras["chuva_zerada"] == 100 * 24
    assert con.execute("select count(precipitacao_mm) from horario").fetchall() == [(0,)]


def test_chuva_de_verdade_fica(con_com):
    ajustes = {i: {"precipitacao_mm": 2.0} for i in range(0, 100 * 24, 50)}
    con = con_com(montar_horario(INICIO, 100 * 24, ajustes))
    assert con.execute("select count(precipitacao_mm) from horario").fetchall() == [(2400,)]
