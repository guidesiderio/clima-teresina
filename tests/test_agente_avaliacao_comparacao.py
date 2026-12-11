from __future__ import annotations

import datetime as dt

import pytest

from clima_teresina.agente.avaliacao.perguntas import (
    Pergunta,
    linha_contem,
    resposta_aceita,
    resultados_equivalentes,
    valores_iguais,
)


@pytest.mark.parametrize(
    ("esperado", "obtido", "igual"),
    [
        (31.24, 31.2, True),  # arredondado para 1 casa
        (31.24, 31.3, False),
        (1558.2, 1558.24, True),
        (10, 10.0, True),
        (2019, "2019", True),
        ("2023-10-05", dt.date(2023, 10, 5), True),
        ("2023-10-05 15:00:00", dt.datetime(2023, 10, 5, 15), True),
        ("Outubro", "outubro", True),
        (None, None, True),
        (None, 0, False),
        (True, 1, False),
        (11, "novembro", True),  # mês pelo nome
        (11, " Novembro ", True),
        (3, "março", True),
        (11, "outubro", False),
        ("novembro", 11, True),
        (11, "nov", True),
    ],
)
def test_valores_iguais(esperado, obtido, igual):
    assert valores_iguais(esperado, obtido) is igual


def test_linha_contem_aceita_colunas_a_mais_e_ordem_diferente():
    assert linha_contem([11], [2019, 11, 31.8])
    assert linha_contem([11, 31.8], [31.8, 11])
    assert not linha_contem([11, 11], [11, 3])  # cada valor só conta uma vez


def test_resultados_equivalentes_quantidade_de_linhas():
    assert not resultados_equivalentes([[1]], [(1,), (2,)])
    assert resultados_equivalentes([[1], [2]], [(2,), (1,)], "linhas")
    assert not resultados_equivalentes([[1], [2]], [(2,), (1,)], "ordem")
    assert resultados_equivalentes([[1], [2]], [(1, "a"), (2, "b")], "ordem")


def test_resposta_aceita_considera_alternativas():
    p = Pergunta(
        id="x",
        pergunta="?",
        categoria="ambigua",
        sql="SELECT 1",
        resposta=[[10]],
        respostas_alternativas=[[[11]]],
    )
    assert resposta_aceita(p, [(10,)])
    assert resposta_aceita(p, [(11,)])
    assert not resposta_aceita(p, [(12,)])


def test_comparacao_invalida():
    with pytest.raises(ValueError):
        resultados_equivalentes([[1]], [(1,)], "qualquer")
