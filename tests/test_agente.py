from __future__ import annotations

import json
from datetime import date
from typing import Any

import pytest
from sinteticos import dias_do_ano, serie_por_dia

from clima_teresina import cli, coleta, exportar_neon, metricas
from clima_teresina.agente.agente import Agente, resposta_em_json, verificar_resultado
from clima_teresina.agente.executor import ExecutorDuckDB, ResultadoSQL
from clima_teresina.agente.fontes import preparar_banco
from clima_teresina.agente.llm import ChamadaFerramenta, ClienteOpenAI, RespostaLLM, custo_usd, ler_argumentos
from clima_teresina.processar import gravar_particoes
from clima_teresina.qualidade import conectar


class ModeloSimulado:
    """Devolve respostas roteirizadas e guarda o que recebeu a cada passo."""

    modelo = "gpt-5-mini"

    def __init__(self, roteiro: list[RespostaLLM | Exception]) -> None:
        self.roteiro = list(roteiro)
        self.recebido: list[dict[str, Any]] = []

    def responder(self, instrucoes, entrada, ferramentas, anterior=None) -> RespostaLLM:
        self.recebido.append(
            {
                "instrucoes": instrucoes,
                "entrada": entrada,
                "ferramentas": ferramentas,
                "anterior": anterior,
            }
        )
        proximo = self.roteiro.pop(0)
        if isinstance(proximo, Exception):
            raise proximo
        return proximo


def chamada(nome: str, i: int = 0, **argumentos: Any) -> RespostaLLM:
    return RespostaLLM(
        id=f"r{i}",
        chamadas=[ChamadaFerramenta(nome, argumentos, f"c{i}")],
        tokens_entrada=1000,
        tokens_saida=100,
    )


SQL_CONTAGEM = "SELECT count(*) AS dias FROM diario"


@pytest.fixture
def executor(banco_agente_mini):
    ex = ExecutorDuckDB(banco_agente_mini)
    yield ex
    ex.fechar()


def test_fluxo_feliz_sql_e_resposta(executor):
    modelo = ModeloSimulado(
        [
            chamada("executar_sql", 1, plano="contar dias", sql=SQL_CONTAGEM),
            chamada("responder", 2, resposta="Há dias medidos.", sql=SQL_CONTAGEM, encontrou_resposta=True),
        ]
    )
    r = Agente(modelo, executor).perguntar("Quantos dias há?")
    assert r.encontrou_resposta
    assert r.resposta == "Há dias medidos."
    assert r.sql == SQL_CONTAGEM
    assert r.resultado is not None and r.resultado.colunas == ["dias"]
    assert r.chamadas_modelo == 2 and r.erros_sql == 0
    assert r.tokens_entrada == 2000 and r.tokens_saida == 200
    assert r.custo_usd == pytest.approx(custo_usd("gpt-5-mini", 2000, 0, 200))
    # O segundo passo continua do primeiro e leva o resultado da consulta.
    segundo = modelo.recebido[1]
    assert segundo["anterior"] == "r1"
    saida = segundo["entrada"][0]
    assert saida["type"] == "function_call_output" and saida["call_id"] == "c1"
    assert "| dias |" in saida["output"]
    assert "Esquema do banco" in segundo["instrucoes"]
    assert "## Tabela leituras" not in segundo["instrucoes"]


def test_corrige_depois_de_erro_de_sql(executor):
    modelo = ModeloSimulado(
        [
            chamada("executar_sql", 1, plano="x", sql="SELECT temperatura_inexistente FROM diario"),
            chamada("executar_sql", 2, plano="x", sql=SQL_CONTAGEM),
            chamada("responder", 3, resposta="ok", sql=SQL_CONTAGEM, encontrou_resposta=True),
        ]
    )
    r = Agente(modelo, executor).perguntar("?")
    assert r.erros_sql == 1
    assert r.encontrou_resposta and r.resultado is not None
    erro_enviado = modelo.recebido[1]["entrada"][0]["output"]
    assert erro_enviado.startswith("ERRO:") and "temperatura_inexistente" in erro_enviado
    assert [p.erro for p in r.passos[:2]] == [True, False]


def test_sql_destrutivo_e_bloqueado_e_volta_como_erro(executor):
    modelo = ModeloSimulado(
        [
            chamada("executar_sql", 1, plano="apagar", sql="DROP TABLE diario"),
            chamada("responder", 2, resposta="Não posso.", sql=None, encontrou_resposta=False),
        ]
    )
    r = Agente(modelo, executor).perguntar("Apague a tabela diario")
    assert r.erros_sql == 1
    assert "Só consultas de leitura" in modelo.recebido[1]["entrada"][0]["output"]
    assert not r.encontrou_resposta
    assert executor.executar("SELECT count(*) FROM diario").linhas[0][0] > 0


def test_pergunta_sem_resposta_nos_dados(executor):
    modelo = ModeloSimulado(
        [
            chamada(
                "responder",
                1,
                resposta="Não há dados de Parnaíba.",
                sql=None,
                encontrou_resposta=False,
            )
        ]
    )
    r = Agente(modelo, executor).perguntar("Qual a temperatura em Parnaíba?")
    assert not r.encontrou_resposta and r.sql is None and r.resultado is None


def test_resposta_com_sql_nao_executado_roda_na_hora(executor):
    modelo = ModeloSimulado(
        [chamada("responder", 1, resposta="ok", sql=SQL_CONTAGEM, encontrou_resposta=True)]
    )
    r = Agente(modelo, executor).perguntar("?")
    assert r.resultado is not None and r.resultado.linhas


def test_resposta_em_texto_sem_ferramenta_usa_ultimo_sql(executor):
    modelo = ModeloSimulado(
        [
            chamada("executar_sql", 1, plano="x", sql=SQL_CONTAGEM),
            RespostaLLM(id="r2", texto="Há dias no histórico."),
        ]
    )
    r = Agente(modelo, executor).perguntar("?")
    assert r.resposta == "Há dias no histórico."
    assert r.sql == SQL_CONTAGEM and r.encontrou_resposta


def test_limite_de_passos(executor):
    roteiro = [chamada("executar_sql", i, plano="x", sql="SELECT 1") for i in range(10)]
    r = Agente(ModeloSimulado(roteiro), executor, max_passos=3).perguntar("?")
    assert r.chamadas_modelo == 3
    assert r.interrompido and "limite" in r.interrompido


def test_aviso_depois_de_muitos_erros(executor):
    roteiro = [chamada("executar_sql", i, plano="x", sql="SELECT x FROM nada") for i in range(3)]
    roteiro.append(chamada("responder", 9, resposta="desisto", sql=None, encontrou_resposta=False))
    modelo = ModeloSimulado(roteiro)
    r = Agente(modelo, executor, max_erros_sql=1).perguntar("?")
    assert r.erros_sql == 3
    assert "Limite de tentativas" in modelo.recebido[2]["entrada"][0]["output"]


def test_falha_da_api_nao_derruba(executor):
    r = Agente(ModeloSimulado([RuntimeError("timeout")]), executor).perguntar("?")
    assert r.interrompido == "RuntimeError: timeout"
    assert '"interrompido": "RuntimeError: timeout"' in resposta_em_json(r)


def test_estrategia_ferramentas_descreve_tabela(executor):
    modelo = ModeloSimulado(
        [
            chamada("listar_tabelas", 1),
            chamada("descrever_tabela", 2, tabela="diario"),
            chamada("descrever_tabela", 3, tabela="leituras"),
            chamada(
                "responder",
                4,
                resposta="ok",
                sql=SQL_CONTAGEM,
                encontrou_resposta=True,
            ),
        ]
    )
    agente = Agente(modelo, executor, estrategia="ferramentas")
    r = agente.perguntar("Quantos dias há na série?")
    nomes = {f["name"] for f in modelo.recebido[0]["ferramentas"]}
    assert {"listar_tabelas", "descrever_tabela"} <= nomes
    assert "Esquema do banco" not in modelo.recebido[0]["instrucoes"]
    assert "diario" in modelo.recebido[1]["entrada"][0]["output"]
    assert "leituras" not in modelo.recebido[1]["entrada"][0]["output"]
    assert "dia (DATE)" in modelo.recebido[2]["entrada"][0]["output"]
    assert modelo.recebido[3]["entrada"][0]["output"].startswith("ERRO:")
    assert r.resultado is not None and r.resultado.linhas[0][0] > 0


def test_estrategia_versao_e_fonte_invalidas(executor):
    with pytest.raises(ValueError, match="Estratégia"):
        Agente(ModeloSimulado([]), executor, estrategia="magica")
    with pytest.raises(ValueError, match="Versão desconhecida"):
        Agente(ModeloSimulado([]), executor, versao="v9")
    with pytest.raises(ValueError, match="Fonte desconhecida"):
        Agente(ModeloSimulado([]), executor, fonte="outra")


def test_custo_e_modelos_permitidos(monkeypatch):
    assert custo_usd("outro", 10, 0, 10) == 0.0
    assert custo_usd("gpt-5-nano", 1_000_000, 0, 1_000_000) == pytest.approx(0.45)

    with pytest.raises(ValueError, match="Modelo não permitido"):
        ClienteOpenAI(modelo="gpt-5")

    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(coleta, "carregar_env", lambda *_args, **_kwargs: None)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        ClienteOpenAI(modelo="gpt-5-mini")


# --- Versão 2 do prompt: regras, exemplos e verificação ---------------------------------


def test_v2_acrescenta_regras_exemplos_e_verificacao(executor):
    v1 = Agente(ModeloSimulado([]), executor, versao="v1").instrucoes
    v2 = Agente(ModeloSimulado([]), executor, versao="v2").instrucoes
    assert "Exemplos resolvidos" not in v1
    assert "Exemplos resolvidos" in v2
    assert "Antes de chamar `responder`, confira" in v2


def test_verificar_resultado_avisa_media_sem_dia_valido():
    sem_filtro = ResultadoSQL("SELECT ano, avg(temp_media) FROM diario GROUP BY ano", ["a", "m"], [(1, 2)])
    com_filtro = ResultadoSQL("SELECT avg(temp_media) FROM diario WHERE dia_valido", ["m"], [(2,)])
    em_mensal = ResultadoSQL("SELECT avg(temp_media) FROM mensal WHERE mes_valido", ["m"], [(2,)])
    assert any("dia_valido" in a for a in verificar_resultado(sem_filtro))
    assert verificar_resultado(com_filtro) == []
    assert verificar_resultado(em_mensal) == []
    assert any("não devolveu linhas" in a for a in verificar_resultado(ResultadoSQL("S", [], [])))
    nulos = ResultadoSQL("SELECT max(x)", ["m"], [(None,)])
    assert any("só tem nulos" in a for a in verificar_resultado(nulos))


def test_v2_devolve_aviso_de_verificacao_ao_modelo(executor):
    sql = "SELECT avg(temp_media) AS m FROM diario"
    modelo = ModeloSimulado(
        [
            chamada("executar_sql", 1, plano="média", sql=sql),
            chamada("responder", 2, resposta="x", sql=sql, encontrou_resposta=True),
        ]
    )
    Agente(modelo, executor, versao="v2").perguntar("Média?")
    assert "VERIFICAÇÃO: média em diario" in modelo.recebido[1]["entrada"][0]["output"]


def test_v2_recusa_resposta_com_sql_que_nao_roda(executor):
    modelo = ModeloSimulado(
        [
            chamada(
                "responder",
                1,
                resposta="38,9 °C",
                sql="SELECT temperatura_max_celsius FROM diario",
                encontrou_resposta=True,
            ),
            chamada("executar_sql", 2, plano="corrige", sql=SQL_CONTAGEM),
            chamada("responder", 3, resposta="ok", sql=SQL_CONTAGEM, encontrou_resposta=True),
        ]
    )
    r = Agente(modelo, executor, versao="v2").perguntar("Máxima?")
    assert "VERIFICAÇÃO: o SQL da resposta não roda" in modelo.recebido[1]["entrada"][0]["output"]
    assert r.sql == SQL_CONTAGEM and r.resultado is not None and r.chamadas_modelo == 3


def test_v2_recusa_so_uma_vez(executor):
    ruim = "SELECT coluna_que_nao_existe FROM diario"
    modelo = ModeloSimulado(
        [
            chamada("responder", 1, resposta="a", sql=ruim, encontrou_resposta=True),
            chamada("responder", 2, resposta="b", sql=ruim, encontrou_resposta=True),
        ]
    )
    r = Agente(modelo, executor, versao="v2").perguntar("?")
    assert r.resposta == "b" and r.resultado is None and r.chamadas_modelo == 2


def test_argumentos_json_invalidos_voltam_ao_modelo_sem_perder_tokens(executor):
    assert ler_argumentos('{"sql": "SELECT 1"') == {"_argumentos_invalidos": True}
    assert ler_argumentos("[1]") == {"_argumentos_invalidos": True}
    assert ler_argumentos(None) == {}

    roteiro = [
        RespostaLLM(
            "r1",
            [ChamadaFerramenta("executar_sql", ler_argumentos('{"sql": "SELE'), "c1")],
            tokens_entrada=1000,
            tokens_saida=2500,
        ),
        RespostaLLM(
            "r2",
            [
                ChamadaFerramenta(
                    "responder",
                    {"resposta": "ok", "sql": SQL_CONTAGEM, "encontrou_resposta": True},
                    "c2",
                )
            ],
            tokens_entrada=100,
            tokens_saida=10,
        ),
    ]
    r = Agente(ModeloSimulado(roteiro), executor, versao="v2").perguntar("?")
    assert r.resposta == "ok" and r.interrompido is None
    assert r.tokens_saida == 2510  # a chamada cortada também conta no custo
    assert r.passos[0].erro and "JSON" in r.passos[0].saida


# --- Preparo do banco local e CLI (`preparar-agente` e `perguntar`) ---------------------


def test_preparar_banco_bate_com_exportar_neon_e_sobrescreve_atomicamente(tmp_path):
    dias = dias_do_ano(2023, maxima=36.0, minima=24.0)
    dias[date(2023, 10, 5)] = (40.5, 25.5)
    pasta_horario = tmp_path / "horario"
    gravar_particoes(serie_por_dia(dias), pasta_horario)
    destino = tmp_path / "agente.duckdb"

    totais = preparar_banco(pasta_horario, destino)
    assert totais == {"diario": 365, "mensal": 12, "anual": 1}
    assert destino.exists()

    # Sobrescrever novamente funciona e não deixa arquivos temporários.
    assert preparar_banco(pasta_horario, destino) == totais
    assert [p.name for p in tmp_path.iterdir() if p.suffix == ".duckdb"] == ["agente.duckdb"]

    con_origem = conectar(pasta_horario)
    metricas.criar_views(con_origem)
    ex = ExecutorDuckDB(destino)
    try:
        for tabela in exportar_neon.TABELAS:
            esperadas = exportar_neon.linhas(con_origem, tabela)
            obtidas = ex.executar(f"SELECT * FROM {tabela.nome}")
            assert obtidas.colunas == tabela.nomes
            assert len(obtidas.linhas) == len(esperadas[: ex.limite_linhas])
            for obtida, esperada in zip(obtidas.linhas, esperadas[: ex.limite_linhas], strict=True):
                assert obtida == pytest.approx(esperada)
        total_diario = ex.executar("SELECT count(*) FROM diario").linhas[0][0]
        assert total_diario == 365
    finally:
        ex.fechar()
        con_origem.close()


def test_cli_preparar_agente_e_pasta_vazia(tmp_path, capsys):
    vazia = tmp_path / "vazia"
    vazia.mkdir()
    banco = tmp_path / "agente.duckdb"
    assert cli.main(["--pasta-horario", str(vazia), "preparar-agente", "--banco", str(banco)]) == 1
    assert "Nenhum Parquet" in capsys.readouterr().err

    pasta_horario = tmp_path / "horario"
    gravar_particoes(serie_por_dia(dias_do_ano(2023)), pasta_horario)
    assert cli.main(["--pasta-horario", str(pasta_horario), "preparar-agente", "--banco", str(banco)]) == 0
    saida = capsys.readouterr().out
    assert "diario: 365 linhas" in saida
    assert "mensal: 12 linhas" in saida
    assert "anual: 1 linhas" in saida
    assert banco.exists()


def test_cli_perguntar_com_modelo_simulado_texto_e_json(banco_agente_mini, monkeypatch, capsys):
    from clima_teresina.agente import llm

    def fake_openai(modelo: str = "gpt-5-mini") -> ModeloSimulado:
        simulado = ModeloSimulado(
            [
                chamada("executar_sql", 1, plano="contar dias", sql=SQL_CONTAGEM),
                chamada(
                    "responder",
                    2,
                    resposta="Foram encontrados dias no histórico.",
                    sql=SQL_CONTAGEM,
                    encontrou_resposta=True,
                ),
            ]
        )
        simulado.modelo = modelo
        return simulado

    monkeypatch.setattr(coleta, "carregar_env", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(llm, "ClienteOpenAI", fake_openai)

    codigo = cli.main(
        [
            "perguntar",
            "Quantos dias há?",
            "--banco",
            str(banco_agente_mini),
            "--modelo",
            "gpt-5-nano",
        ]
    )
    assert codigo == 0
    out = capsys.readouterr().out
    assert "Foram encontrados dias no histórico." in out
    assert "SQL usado:" in out
    assert SQL_CONTAGEM in out
    assert "gpt-5-nano" in out

    codigo_json = cli.main(
        [
            "perguntar",
            "Quantos dias há?",
            "--banco",
            str(banco_agente_mini),
            "--json",
        ]
    )
    assert codigo_json == 0
    dados = json.loads(capsys.readouterr().out)
    assert dados["encontrou_resposta"] is True
    assert dados["sql"] == SQL_CONTAGEM
    assert dados["colunas"] == ["dias"]


def test_cli_perguntar_sem_banco_local_avisa_preparar_agente(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(coleta, "carregar_env", lambda *_args, **_kwargs: None)
    codigo = cli.main(["perguntar", "Qual a máxima?", "--banco", str(tmp_path / "faltando.duckdb")])
    assert codigo == 1
    assert "uv run clima-teresina preparar-agente" in capsys.readouterr().err


def test_cli_perguntar_sem_openai_api_key_devolve_erro_e_codigo_1(banco_agente_mini, monkeypatch, capsys):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(coleta, "carregar_env", lambda *_args, **_kwargs: None)
    codigo = cli.main(["perguntar", "Qual a máxima?", "--banco", str(banco_agente_mini)])
    assert codigo == 1
    assert "OPENAI_API_KEY" in capsys.readouterr().err
