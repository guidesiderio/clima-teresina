import math
from datetime import date

import pytest
from sinteticos import dias_do_ano, serie_por_dia

from clima_teresina import metricas
from clima_teresina.metricas import regressao_linear, t_975, tabela, tendencias
from clima_teresina.processar import gravar_particoes
from clima_teresina.qualidade import conectar


@pytest.fixture
def con_dias(tmp_path):
    def criar(dias):
        gravar_particoes(serie_por_dia(dias), tmp_path / "horario")
        con = conectar(tmp_path / "horario")
        metricas.criar_views(con)
        return con

    return criar


def test_regressao_reta_exata():
    t = regressao_linear([2000, 2001, 2002, 2003], [1.0, 1.2, 1.4, 1.6])
    assert t.inclinacao_por_decada == pytest.approx(2.0)
    assert t.ic95_inferior == pytest.approx(2.0)
    assert t.r2 == pytest.approx(1.0)
    assert t.significativa
    d = t.como_dict()
    assert d["y_inicio"] == pytest.approx(1.0) and d["y_fim"] == pytest.approx(1.6)


def test_regressao_com_ruido_calculada_a_mao():
    t = regressao_linear([1, 2, 3, 4, 5], [2, 4, 5, 4, 5])
    assert t.inclinacao_por_decada == pytest.approx(6.0)
    assert t.intercepto == pytest.approx(2.2)
    assert t.r2 == pytest.approx(0.6)
    # erro padrão sqrt(2,4 / 3 / 10) e t(3) = 3,182
    assert t.ic95_inferior == pytest.approx((0.6 - 3.182 * 0.282843) * 10, abs=1e-3)
    assert t.ic95_superior == pytest.approx((0.6 + 3.182 * 0.282843) * 10, abs=1e-3)
    assert not t.significativa


def test_regressao_ignora_nulos_e_exige_tres_pontos():
    assert regressao_linear([1, 2, 3], [1.0, None, 2.0]) is None
    assert regressao_linear([1, 1, 1], [1.0, 2.0, 3.0]) is None
    assert regressao_linear([1, 2, 3, 4], [1.0, None, 3.0, 4.0]).n == 3


def test_t_975():
    assert t_975(1) == 12.706
    assert t_975(30) == 2.042
    assert t_975(60) == pytest.approx(2.000, abs=2e-3)
    assert t_975(1000) == pytest.approx(1.962, abs=2e-3)
    with pytest.raises(ValueError):
        t_975(0)


def test_ano_completo(con_dias):
    dias = dias_do_ano(2023)
    for d in range(10, 15):  # 5 dias de 41 °C em outubro
        dias[date(2023, 10, d)] = (41.0, 24.0)
    for d in range(1, 11):  # 10 noites quentes em novembro
        dias[date(2023, 11, d)] = (37.0, 26.0)
    con = con_dias(dias)
    ano = tabela(con, "select * from anual")[0]
    assert ano["ano_valido"] and ano["pico_calor_valido"]
    assert ano["dias_40"] == 5
    assert ano["noites_quentes"] == 10
    assert ano["temp_max_absoluta"] == pytest.approx(41.0)
    # média anual = média das 12 médias mensais (climatologia + anomalia, com um só ano)
    outubro, novembro = (26 * 35 + 5 * 41) / 31, (10 * 37 + 20 * 35) / 30
    assert ano["temp_max_media"] == pytest.approx((10 * 35 + outubro + novembro) / 12)
    assert ano["seco_umidade_min_media"] == pytest.approx(60.0)
    # setembro a dezembro: (30*35 + 26*35 + 5*41 + 10*37 + 20*35 + 31*35) / 4 meses
    meses = [35.0, (26 * 35 + 5 * 41) / 31, (10 * 37 + 20 * 35) / 30, 35.0]
    assert ano["brobro_temp_max"] == pytest.approx(sum(meses) / 4)
    assert tabela(con, "select mes from mes_mais_quente")[0]["mes"] == 10


def test_ano_incompleto_so_conta_o_pico(con_dias):
    dias = {d: v for d, v in dias_do_ano(2023).items() if d.month > 3}  # sem janeiro a março
    dias[date(2023, 9, 20)] = (40.0, 25.0)
    con = con_dias(dias)
    ano = tabela(con, "select * from anual where ano = 2023")[0]
    assert not ano["ano_valido"] and ano["pico_calor_valido"]
    assert ano["temp_max_media"] is None
    assert ano["noites_quentes"] is None
    assert ano["dias_40"] == 1


def test_brobro_exige_tres_meses(con_dias):
    dias = {d: v for d, v in dias_do_ano(2023).items() if d.month not in (10, 11)}
    con = con_dias(dias)
    ano = tabela(con, "select * from anual where ano = 2023")[0]
    assert ano["brobro_temp_max"] is None
    assert not ano["pico_calor_valido"]
    assert ano["dias_40"] is None


def test_tendencia_de_aquecimento(con_dias):
    dias = {}
    for i, ano in enumerate(range(2015, 2020)):
        dias |= dias_do_ano(ano, maxima=34.0 + 0.1 * i, minima=23.0)
    con = con_dias(dias)
    resultado = tendencias(con)
    assert resultado["temp_max_media"].n == 5
    assert resultado["temp_max_media"].inclinacao_por_decada == pytest.approx(1.0, abs=1e-6)
    assert resultado["temp_min_media"].inclinacao_por_decada == pytest.approx(0.0, abs=1e-6)
    assert resultado["anomalia_mensal_temp_max"].inclinacao_por_decada == pytest.approx(1.0, abs=0.05)
    climatologia = tabela(con, "select * from climatologia_mensal where mes = 7")[0]
    assert climatologia["anos"] == 5
    assert climatologia["temp_max_media"] == pytest.approx(34.2)


def test_brobro_sem_dezembro_usa_anomalias(con_dias):
    # 2022 completo: setembro a novembro a 38 °C, dezembro a 34 °C. 2023 sem dezembro e com
    # setembro a novembro a 39 °C. A média simples de 2023 daria 39 °C, 2 °C acima de 2022.
    # Climatologia: set-nov 38,5 e dez 34, período (3 * 38,5 + 34) / 4 = 37,375.
    # 2022: anomalias -0,5 (x3) e 0 -> 37,0; 2023: anomalias +0,5 (x3) -> 37,875.
    dias = {}
    for ano, extra in ((2022, 0.0), (2023, 1.0)):
        for d, _ in dias_do_ano(ano).items():
            if d.month in (9, 10, 11):
                dias[d] = (38.0 + extra, 23.0)
            elif d.month == 12:
                if ano == 2022:
                    dias[d] = (34.0, 23.0)
            else:
                dias[d] = (35.0, 23.0)
    con = con_dias(dias)
    anos = {a["ano"]: a for a in tabela(con, "select * from anual")}
    assert anos[2022]["brobro_temp_max"] == pytest.approx(37.0)
    assert anos[2023]["brobro_temp_max"] == pytest.approx(37.875)


def test_mes_mais_quente_exige_pico_do_calor(con_dias):
    dias = {d: v for d, v in dias_do_ano(2023).items() if d.month <= 6}
    dias[date(2023, 2, 10)] = (39.0, 23.0)
    con = con_dias(dias)
    assert tabela(con, "select * from mes_mais_quente") == []


def test_regressao_corrige_autocorrelacao():
    # Resíduos em blocos (autocorrelação forte) alargam o intervalo.
    xs = list(range(40))
    ondas = [1.0 if (i // 5) % 2 == 0 else -1.0 for i in xs]
    t = regressao_linear(xs, [0.02 * x + o for x, o in zip(xs, ondas, strict=True)])
    assert t.autocorrelacao > 0.5
    assert t.n_efetivo < 40 / 3
    ingenuo = regressao_linear(xs[::5], [0.02 * x for x in xs[::5]])
    assert ingenuo.n_efetivo is None  # resíduos nulos, nada a corrigir
    largura = t.ic95_superior - t.ic95_inferior
    erro_ingenuo = math.sqrt(
        sum((o - sum(ondas) / 40) ** 2 for o in ondas) / 38 / sum((x - 19.5) ** 2 for x in xs)
    )
    assert largura > 2 * 2.024 * erro_ingenuo * 10 * 1.5


def test_ano_sem_meses_chuvosos_nao_fica_mais_quente(con_dias):
    # 2022 e 2023 idênticos: março a 31 °C e o resto a 35 °C. Em 2023 falta março, que é mais
    # frio (só 10 dias medidos, mês inválido). A média direta dos dias daria 2023 mais quente; a
    # média por anomalia mantém igual.
    dias = {}
    for ano in (2022, 2023):
        for d, _ in dias_do_ano(ano).items():
            if d.month == 3:
                if ano == 2022 or d.day <= 10:
                    dias[d] = (31.0, 23.0)
            else:
                dias[d] = (35.0, 23.0)
    con = con_dias(dias)
    anos = {a["ano"]: a for a in tabela(con, "select * from anual")}
    assert anos[2023]["ano_valido"]
    assert anos[2023]["temp_max_media"] == pytest.approx(anos[2022]["temp_max_media"])


def test_contagem_escalada_pela_cobertura(con_dias):
    # Outubro com 25 dos 31 dias, 5 deles a 41 °C: estimativa 5 * 31 / 25 = 6,2 -> 6.
    dias = dias_do_ano(2023)
    for d in range(1, 32):
        if d > 25:
            del dias[date(2023, 10, d)]
        elif d <= 5:
            dias[date(2023, 10, d)] = (41.0, 23.0)
    con = con_dias(dias)
    assert tabela(con, "select dias_40 from anual")[0]["dias_40"] == 6


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        (21.225, 21.23),
        (21.224999999999998, 21.23),
        (21.225000000000001, 21.23),
        (32.875, 32.88),
        (-0.125, -0.13),
        (36.52, 36.52),
    ],
)
def test_arredondar_ignora_o_ruido_do_ultimo_bit(valor, esperado):
    assert metricas.arredondar(valor) == esperado


def test_arredondar_preserva_o_que_nao_e_float_e_anula_nao_finitos():
    assert metricas.arredondar(None) is None
    assert metricas.arredondar(7) == 7
    # NaN e infinito não são JSON válido
    assert metricas.arredondar(float("nan")) is None
    assert metricas.arredondar(float("inf")) is None
