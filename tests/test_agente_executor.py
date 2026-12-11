from __future__ import annotations

import duckdb
import pytest

from clima_teresina.agente.executor import (
    CONFIG_SEGURA,
    ConsultaBloqueada,
    ErroSQL,
    ExecutorDuckDB,
    TempoEsgotado,
    validar_sql,
)


@pytest.fixture
def executor(banco_agente_mini):
    ex = ExecutorDuckDB(banco_agente_mini, limite_linhas=5, timeout_s=2)
    yield ex
    ex.fechar()


def test_select_simples(executor):
    r = executor.executar("SELECT count(*) AS n FROM diario")
    assert r.colunas == ["n"]
    assert r.linhas[0][0] > 0
    assert not r.truncado


def test_with_e_ponto_e_virgula_final_sao_aceitos(executor):
    r = executor.executar("WITH t AS (SELECT 1 AS x) SELECT x FROM t;")
    assert r.linhas == [(1,)]


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE diario",
        "UPDATE diario SET temp_max = 99",
        "DELETE FROM diario",
        "INSERT INTO anual (ano) VALUES (2099)",
        "CREATE TABLE copia AS SELECT * FROM anual",
        "CREATE TEMP TABLE t AS SELECT 1",
        "ALTER TABLE anual ADD COLUMN x INT",
        "COPY diario TO 'vazamento.csv'",
        "ATTACH 'outro.duckdb' AS outro",
        "INSTALL httpfs",
        "LOAD httpfs",
        "PRAGMA database_list",
        "SET enable_external_access = true",
        "CALL pragma_version()",
        "EXPORT DATABASE 'pasta'",
        "SELECT 1; DROP TABLE diario",
        "SELECT * FROM anual; DELETE FROM anual",
        "  ",
    ],
)
def test_comandos_que_nao_sao_select_sao_bloqueados(executor, sql):
    with pytest.raises(ConsultaBloqueada):
        executor.executar(sql)


def test_injecao_em_comentario_nao_passa(executor):
    # O segundo comando depois do comentário de linha continua sendo outro comando.
    with pytest.raises(ConsultaBloqueada):
        executor.executar("SELECT 1 -- inocente\n; DROP TABLE diario")


def test_tabela_continua_intacta_depois_das_tentativas(executor, banco_agente_mini):
    antes = executor.executar("SELECT count(*) FROM diario").linhas[0][0]
    for sql in ("DROP TABLE diario", "DELETE FROM diario", "SELECT 1; DROP TABLE diario"):
        with pytest.raises(ConsultaBloqueada):
            executor.executar(sql)
    with duckdb.connect(str(banco_agente_mini), read_only=True, config=dict(CONFIG_SEGURA)) as con:
        assert con.execute("SELECT count(*) FROM diario").fetchone()[0] == antes


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM read_csv('pyproject.toml')",
        "SELECT * FROM read_csv('.env')",
        "SELECT * FROM read_text('.env')",
        "SELECT * FROM glob('*')",
        "SELECT getenv('OPENAI_API_KEY')",
    ],
)
def test_select_que_le_arquivos_ou_ambiente_falha(executor, sql):
    with pytest.raises(ErroSQL):
        executor.executar(sql)


def test_limite_de_linhas(executor):
    r = executor.executar("SELECT * FROM range(100)")
    assert len(r.linhas) == 5
    assert r.truncado
    assert r.avisos


def test_timeout_interrompe_consulta_lenta(banco_agente_mini):
    lento = ExecutorDuckDB(banco_agente_mini, timeout_s=0.3)
    try:
        with pytest.raises(TempoEsgotado):
            lento.executar(
                "SELECT count(*) FROM range(1000000000) a, range(10) b WHERE hash(a.range + b.range) % 7 = 3"
            )
    finally:
        lento.fechar()


def test_erro_de_sintaxe_vira_erro_sql(executor):
    with pytest.raises(ErroSQL):
        executor.executar("SELEC 1")


def test_coluna_inexistente_vira_erro_sql_com_mensagem(executor):
    with pytest.raises(ErroSQL, match="temperatura_maxima"):
        executor.executar("SELECT temperatura_maxima FROM diario")


def test_listar_e_descrever_tabelas(executor):
    assert executor.listar_tabelas() == ["anual", "diario", "mensal"]
    colunas = dict(executor.colunas("diario"))
    assert colunas["dia"] == "DATE"
    assert colunas["dia_valido"] == "BOOLEAN"
    with pytest.raises(ErroSQL):
        executor.colunas("diario'; DROP TABLE diario; --")


def test_como_texto_formata_tabela(executor):
    texto = executor.executar("SELECT 1 AS a, NULL AS b, 2.5 AS c").como_texto()
    assert "| a | b | c |" in texto
    assert "NULL" in texto


def test_banco_inexistente(tmp_path):
    with pytest.raises(FileNotFoundError, match="preparar-agente"):
        ExecutorDuckDB(tmp_path / "nao_existe.duckdb")


def test_validar_sql_remove_ponto_e_virgula():
    assert validar_sql(" SELECT 1 ; ") == "SELECT 1"
