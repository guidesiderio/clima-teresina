import argparse

import pytest

from clima_teresina.cli import _intervalo_anos


def test_intervalo_de_anos():
    assert _intervalo_anos("2004-2006") == [2004, 2005, 2006]
    assert _intervalo_anos("2023,2025") == [2023, 2025]


@pytest.mark.parametrize("texto", ["2026-2004", "abc", "2020-"])
def test_intervalo_invalido(texto):
    with pytest.raises(argparse.ArgumentTypeError):
        _intervalo_anos(texto)


def test_qualidade_e_metricas_pela_linha_de_comando(tmp_path, capsys):
    import json

    from sinteticos import dias_do_ano, serie_por_dia

    from clima_teresina.cli import main
    from clima_teresina.processar import gravar_particoes

    pasta = tmp_path / "horario"
    gravar_particoes(serie_por_dia(dias_do_ano(2022) | dias_do_ano(2023, maxima=36.0)), pasta)
    relatorio = tmp_path / "qualidade.md"
    agregados = tmp_path / "metricas.json"
    assert main(["--pasta-horario", str(pasta), "qualidade", "--saida", str(relatorio)]) == 0
    assert main(["--pasta-horario", str(pasta), "metricas", "--saida", str(agregados)]) == 0
    assert "Anos válidos: 2022, 2023" in relatorio.read_text(encoding="utf-8")
    dados = json.loads(agregados.read_text(encoding="utf-8"))
    assert [a["ano"] for a in dados["anual"]] == [2022, 2023]
    assert dados["anual"][1]["temp_max_media"] == 36.0
    assert "Tendência por década" in capsys.readouterr().out


@pytest.mark.parametrize("argumentos,forcar", [([], False), (["--forcar"], True)])
def test_coletar_pula_hora_ja_coletada_e_repassa_forcar(monkeypatch, capsys, argumentos, forcar):
    from clima_teresina import coleta
    from clima_teresina.cli import main

    recebido = {}

    def coletar_falso(database_url, api_key, forcar=False):
        recebido["forcar"] = forcar
        return {"leitura": None, "nova": False, "pulada": True, "legado_copiado": 0, "total": 7}

    monkeypatch.setattr(coleta, "carregar_env", lambda: None)
    monkeypatch.setenv("DATABASE_URL", "postgresql://falso")
    monkeypatch.setenv("OPENWEATHER_API_KEY", "chave")
    monkeypatch.setattr(coleta, "coletar", coletar_falso)
    assert main(["coletar", *argumentos]) == 0
    assert recebido["forcar"] is forcar
    assert "Hora corrente já coletada" in capsys.readouterr().out
