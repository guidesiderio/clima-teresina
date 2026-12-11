"""Testes do executor Postgres (fonte `neon`) e validação SQL."""

from __future__ import annotations

import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import psycopg
import pytest

from clima_teresina import coleta
from clima_teresina.agente.dicionario import carregar_dicionario
from clima_teresina.agente.executor import ConsultaBloqueada, ErroSQL, TempoEsgotado, validar_sql
from clima_teresina.agente.executor_postgres import (
    ExecutorPostgres,
    _sem_literais,
    validar_sql_postgres,
)
from clima_teresina.agente.fontes import criar_executor

URL_FALSA = "postgresql://usuario_teste:senha_super_secreta@db.exemplo.invalid/clima"


@dataclass
class ColunaFalsa:
    name: str


class CursorFalso:
    """Cursor nomeado falso que registra consultas e devolve linhas programadas."""

    def __init__(self, conexao: ConexaoFalsa, name: str | None) -> None:
        self.conexao = conexao
        self.name = name
        self.executados: list[str] = []
        self.fetchmany_tamanhos: list[int] = []
        self.description: list[ColunaFalsa] | None = None
        self.fechado = False
        self._linhas: list[tuple[Any, ...]] = []

    def execute(self, sql: str) -> None:
        self.executados.append(sql)
        colunas, linhas = self.conexao._responder(sql)
        self.description = [ColunaFalsa(c) for c in colunas]
        self._linhas = list(linhas)

    def fetchmany(self, size: int) -> list[tuple[Any, ...]]:
        self.fetchmany_tamanhos.append(size)
        return self._linhas[:size]

    def close(self) -> None:
        self.fechado = True


class ConexaoFalsa:
    """Conexão psycopg falsa que grava transações, cursores e fechamentos."""

    def __init__(
        self,
        url: str,
        kwargs: dict[str, Any],
        handler: Callable[[str], tuple[list[str], list[tuple[Any, ...]]]],
    ) -> None:
        self.url = url
        self.kwargs = kwargs
        self._responder = handler
        self.comandos: list[str] = []
        self.cursores: list[CursorFalso] = []
        self.closed = False
        self.broken = False

    def execute(self, sql: str) -> None:
        self.comandos.append(sql)

    def cursor(self, name: str | None = None) -> CursorFalso:
        cur = CursorFalso(self, name=name)
        self.cursores.append(cur)
        return cur

    def close(self) -> None:
        self.closed = True


def _instalar_connect_falso(
    monkeypatch: pytest.MonkeyPatch,
    handler: Callable[[str], tuple[list[str], list[tuple[Any, ...]]]] | None = None,
) -> list[ConexaoFalsa]:
    """Substitui `psycopg.connect` por uma fábrica de `ConexaoFalsa` e devolve as conexões."""
    conexoes: list[ConexaoFalsa] = []
    responder = handler or (lambda _sql: (["valor"], [(1,)]))

    def fake_connect(url: str, **kwargs: Any) -> ConexaoFalsa:
        con = ConexaoFalsa(url, kwargs, responder)
        conexoes.append(con)
        return con

    monkeypatch.setattr(psycopg, "connect", fake_connect)
    return conexoes


# ---------------------------------------------------------------------------
# 1. Validação (`validar_sql_postgres`), sem banco
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE diario",
        "UPDATE diario SET temp_max = 99",
        "DELETE FROM diario",
        "INSERT INTO diario (ano) VALUES (2026)",
        "CREATE TABLE copia AS SELECT * FROM diario",
        "ALTER TABLE diario ADD COLUMN x INT",
        "TRUNCATE TABLE diario",
        "COPY diario TO '/tmp/vazamento.csv'",
        "SET statement_timeout = 0",
        "SELECT 1; DROP TABLE diario",
        "SELECT 1 -- comentario inocente\n; DROP TABLE diario",
        "",
        "   ",
        ";;;",
    ],
)
def test_validar_bloqueia_comandos_nao_select_e_multiplos(sql: str) -> None:
    with pytest.raises(ConsultaBloqueada):
        validar_sql_postgres(sql)


def test_validar_bloqueia_grant() -> None:
    # O parser do DuckDB não reconhece GRANT e recusa com ErroSQL antes de classificar o comando;
    # a consulta segue bloqueada antes de chegar ao Postgres.
    with pytest.raises(ErroSQL):
        validar_sql_postgres("GRANT SELECT ON diario TO public")


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT pg_sleep(5)",
        "SELECT pg_terminate_backend(1)",
        "SELECT pg_read_file('x')",
        "SELECT * FROM pg_stat_activity",
        "SELECT set_config('statement_timeout', '0', false)",
        "SELECT current_setting('is_superuser')",
        "SELECT dblink('dbname=x', 'SELECT 1')",
        "SELECT lo_import('/etc/passwd')",
        "SELECT * FROM information_schema.tables",
        "SELECT txid_current()",
        "SELECT query_to_xml('SELECT 1', true, true, '')",
        "SELECT PG_SLEEP(5)",
        "SELECT * FROM INFORMATION_SCHEMA.TABLES",
        "SELECT SET_CONFIG('search_path', 'public', false)",
        "SELECT '--' || pg_sleep(5)",
        "SELECT '/*' || pg_sleep(5) || '*/'",
        "SELECT '$$', pg_sleep(5), '$$'",
        'SELECT "pg_sleep"(5)',
        'SELECT * FROM "pg_stat_activity"',
        "SELECT 'a'''||pg_sleep(1)",
        'SELECT "--", pg_sleep(5)',
    ],
)
def test_validar_bloqueia_funcoes_e_catalogos_de_sistema(sql: str) -> None:
    with pytest.raises(ConsultaBloqueada):
        validar_sql_postgres(sql)


@pytest.mark.parametrize(
    "sql",
    [
        r'SELECT U&"\0070g_sleep"(1)',
        r'SELECT u&"\0070g_terminate_backend"(1)',
    ],
)
def test_validar_bloqueia_identificador_com_escape_unicode(sql: str) -> None:
    # O Postgres decodifica U&"\0070g_sleep" para pg_sleep, que a busca por nome não veria.
    with pytest.raises(ConsultaBloqueada, match="Unicode"):
        validar_sql_postgres(sql)


def test_validar_aceita_u_e_comercial_dentro_de_string() -> None:
    assert validar_sql_postgres("SELECT 'U&\"x\"' AS t") == "SELECT 'U&\"x\"' AS t"


def test_sem_literais_varre_da_esquerda_para_a_direita() -> None:
    assert _sem_literais("SELECT '--' || pg_sleep(5)") == "SELECT '' || pg_sleep(5)"
    assert _sem_literais("SELECT 1 -- pg_sleep(5)\n/* outro */") == "SELECT 1  \n "
    assert (
        _sem_literais("SELECT \"pg_sleep\"(5), $$pg_sleep$$, 'it''s pg_sleep'")
        == "SELECT \"pg_sleep\"(5), '', ''"
    )


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT 1",
        "WITH t AS (SELECT 1 AS x) SELECT x FROM t",
        "SELECT count(*) FROM diario;",
        "SELECT * FROM leituras WHERE descricao LIKE '%pg_%'",
        "SELECT 1 -- pg_sleep(5)",
        "SELECT 1 /* pg_sleep(5) */",
        "SELECT 'it''s pg_sleep'",
        "SELECT $$pg_sleep$$",
        "SELECT $t$pg_sleep$t$",
    ],
)
def test_validar_aceita_select_seguro_e_literais_com_nomes_proibidos(sql: str) -> None:
    limpo = validar_sql_postgres(sql)
    assert limpo == validar_sql(sql)


def test_validar_devolve_sql_limpo_como_executor_duckdb() -> None:
    bruto = "  \n SELECT 1 AS ok ;  \n"
    assert validar_sql_postgres(bruto) == "SELECT 1 AS ok"
    assert validar_sql_postgres(bruto) == validar_sql(bruto)


# ---------------------------------------------------------------------------
# 2. `ExecutorPostgres` com conexão falsa (sem rede)
# ---------------------------------------------------------------------------


def test_abertura_da_transacao_cursor_nomeado_e_rollback_em_sucesso(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conexoes = _instalar_connect_falso(monkeypatch, lambda _sql: (["ano", "n"], [(2026, 25)]))
    executor = ExecutorPostgres(url=URL_FALSA, schema="clima_teresina", timeout_s=2.5)

    r = executor.executar("SELECT ano, count(*) AS n FROM diario GROUP BY ano;")

    assert r.sql == "SELECT ano, count(*) AS n FROM diario GROUP BY ano"
    assert r.colunas == ["ano", "n"]
    assert r.linhas == [(2026, 25)]
    assert not r.truncado
    assert r.avisos == []

    assert len(conexoes) == 1
    con = conexoes[0]
    assert con.kwargs["autocommit"] is True
    assert len(con.comandos) == 2
    abertura, encerramento = con.comandos
    assert "BEGIN READ ONLY" in abertura
    assert "SET LOCAL statement_timeout = 2500" in abertura
    assert "SET LOCAL search_path = clima_teresina" in abertura
    assert "SET LOCAL TimeZone = 'America/Fortaleza'" in abertura
    assert encerramento == "ROLLBACK"

    assert len(con.cursores) == 1
    cur = con.cursores[0]
    assert cur.name == "consulta_agente"
    assert cur.fechado is True


def test_rollback_executado_tambem_quando_consulta_falha(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def falhar(_sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
        raise psycopg.errors.UndefinedTable("tabela nao existe")

    conexoes = _instalar_connect_falso(monkeypatch, falhar)
    executor = ExecutorPostgres(url=URL_FALSA)

    with pytest.raises(ErroSQL, match="UndefinedTable"):
        executor.executar("SELECT * FROM inexistente")

    assert len(conexoes) == 1
    con = conexoes[0]
    assert con.comandos[-1] == "ROLLBACK"
    assert con.cursores[0].fechado is True


def test_corte_em_limite_linhas_trunca_e_avisa(monkeypatch: pytest.MonkeyPatch) -> None:
    conexoes = _instalar_connect_falso(monkeypatch, lambda _sql: (["i"], [(i,) for i in range(10)]))
    executor = ExecutorPostgres(url=URL_FALSA, limite_linhas=3)

    r = executor.executar("SELECT i FROM diario")

    assert conexoes[0].cursores[0].fetchmany_tamanhos == [4]
    assert r.truncado is True
    assert len(r.linhas) == 3
    assert r.linhas == [(0,), (1,), (2,)]
    assert len(r.avisos) == 1
    assert "3" in r.avisos[0]


def test_sem_corte_quando_resultado_cabe_no_limite(monkeypatch: pytest.MonkeyPatch) -> None:
    conexoes = _instalar_connect_falso(monkeypatch, lambda _sql: (["i"], [(0,), (1,), (2,)]))
    executor = ExecutorPostgres(url=URL_FALSA, limite_linhas=3)

    r = executor.executar("SELECT i FROM diario")

    assert conexoes[0].cursores[0].fetchmany_tamanhos == [4]
    assert r.truncado is False
    assert r.linhas == [(0,), (1,), (2,)]
    assert r.avisos == []


def test_query_canceled_vira_tempo_esgotado(monkeypatch: pytest.MonkeyPatch) -> None:
    def cancelar(_sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
        raise psycopg.errors.QueryCanceled("canceling statement due to statement timeout")

    conexoes = _instalar_connect_falso(monkeypatch, cancelar)
    executor = ExecutorPostgres(url=URL_FALSA, timeout_s=1.5)

    with pytest.raises(TempoEsgotado, match=r"1\.5"):
        executor.executar("SELECT 1")

    assert conexoes[0].comandos[-1] == "ROLLBACK"


def test_operational_error_na_primeira_tentativa_reconecta_e_tenta_de_novo(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tentativas = 0

    def responder(_sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
        nonlocal tentativas
        tentativas += 1
        if tentativas == 1:
            raise psycopg.OperationalError("conexão caiu")
        return ["ok"], [(42,)]

    conexoes = _instalar_connect_falso(monkeypatch, responder)
    executor = ExecutorPostgres(url=URL_FALSA)

    r = executor.executar("SELECT 42 AS ok")

    assert r.linhas == [(42,)]
    assert len(conexoes) == 2
    assert conexoes[0].closed is True
    assert conexoes[1].closed is False


def test_operational_error_nas_duas_tentativas_vira_erro_sql_de_conexao(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def sempre_falhar(_sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
        raise psycopg.OperationalError("servidor indisponível")

    conexoes = _instalar_connect_falso(monkeypatch, sempre_falhar)
    executor = ExecutorPostgres(url=URL_FALSA)

    with pytest.raises(ErroSQL, match=r"(?i)conexão"):
        executor.executar("SELECT 1")

    assert len(conexoes) == 2
    assert all(con.closed for con in conexoes)


def test_outro_psycopg_error_vira_erro_sql_com_nome_da_classe(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def erro_sintaxe(_sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
        raise psycopg.errors.UndefinedColumn("coluna xyz não existe")

    _instalar_connect_falso(monkeypatch, erro_sintaxe)
    executor = ExecutorPostgres(url=URL_FALSA)

    with pytest.raises(ErroSQL, match=r"UndefinedColumn.*coluna xyz"):
        executor.executar("SELECT xyz FROM diario")


def test_conexao_reaproveitada_entre_consultas(monkeypatch: pytest.MonkeyPatch) -> None:
    conexoes = _instalar_connect_falso(monkeypatch)
    executor = ExecutorPostgres(url=URL_FALSA)

    executor.executar("SELECT 1")
    executor.executar("SELECT 2")

    assert len(conexoes) == 1
    assert len(conexoes[0].cursores) == 2


def test_executar_sql_proibido_nao_abre_conexao(monkeypatch: pytest.MonkeyPatch) -> None:
    conexoes = _instalar_connect_falso(monkeypatch)
    executor = ExecutorPostgres(url=URL_FALSA)

    with pytest.raises(ConsultaBloqueada):
        executor.executar("DROP TABLE diario")

    with pytest.raises(ConsultaBloqueada):
        executor.executar("SELECT pg_sleep(5)")

    assert conexoes == []


def test_repr_nao_vaza_url_nem_senha() -> None:
    executor = ExecutorPostgres(url=URL_FALSA, schema="clima_teresina")
    texto = repr(executor)
    assert "clima_teresina" in texto
    assert "senha_super_secreta" not in texto
    assert "usuario_teste" not in texto
    assert "db.exemplo.invalid" not in texto


def test_sem_database_url_levanta_runtime_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(coleta, "carregar_env", lambda *_args, **_kwargs: None)

    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        ExecutorPostgres()


@pytest.mark.parametrize("schema", ["x; drop", "Maiuscula", "", "1abc", "a-b", "a.b"])
def test_schema_invalido_levanta_value_error(schema: str) -> None:
    with pytest.raises(ValueError, match="schema inválido"):
        ExecutorPostgres(url=URL_FALSA, schema=schema)


def test_listar_tabelas_e_colunas(monkeypatch: pytest.MonkeyPatch) -> None:
    def responder(sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
        if "information_schema.tables" in sql:
            return ["table_name"], [("anual",), ("diario",), ("leituras",), ("mensal",)]
        if "information_schema.columns" in sql and "table_name = 'diario' " in sql:
            return ["column_name", "data_type"], [("dia", "date"), ("temp_max", "real")]
        return ["column_name", "data_type"], []

    conexoes = _instalar_connect_falso(monkeypatch, responder)
    executor = ExecutorPostgres(url=URL_FALSA, schema="clima_teresina")

    assert executor.listar_tabelas() == ["anual", "diario", "leituras", "mensal"]
    assert executor.colunas("diario") == [("dia", "date"), ("temp_max", "real")]

    with pytest.raises(ErroSQL, match=r"Tabela 'nao_existe' não existe.*diario"):
        executor.colunas("nao_existe")

    sql_escape = "diario'; DROP TABLE diario; --"
    with pytest.raises(ErroSQL, match="não existe"):
        executor.colunas(sql_escape)

    consultas_cursor = [c.executados[0] for c in conexoes[0].cursores]
    assert any("table_name = 'diario''; DROP TABLE diario; --'" in s for s in consultas_cursor)


# ---------------------------------------------------------------------------
# 3. `fontes.criar_executor("neon")`
# ---------------------------------------------------------------------------


def test_criar_executor_neon_configura_schema_sem_abrir_conexao(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", URL_FALSA)
    monkeypatch.setattr(coleta, "carregar_env", lambda *_args, **_kwargs: None)
    conexoes = _instalar_connect_falso(monkeypatch)

    executor = criar_executor("neon")

    assert isinstance(executor, ExecutorPostgres)
    assert executor.schema == "clima_teresina"
    assert executor.dialeto == "PostgreSQL"
    assert conexoes == []


# ---------------------------------------------------------------------------
# 4. Integração opcional com o Neon real (somente leitura)
# ---------------------------------------------------------------------------


@pytest.mark.neon
@pytest.mark.skipif(
    not os.environ.get("DATABASE_URL"),
    reason="DATABASE_URL não definida no ambiente",
)
class TestIntegracaoNeon:
    def _executor(self, timeout_s: float = 10.0) -> ExecutorPostgres:
        return ExecutorPostgres(
            url=os.environ["DATABASE_URL"],
            schema="clima_teresina",
            timeout_s=timeout_s,
        )

    def test_listar_tabelas_e_contar_linhas(self) -> None:
        executor = self._executor()
        tabelas = executor.listar_tabelas()
        assert len(tabelas) > 0
        tabela = tabelas[0]
        r = executor.executar(f'SELECT count(*) AS total FROM "{tabela}"')
        assert r.colunas == ["total"]
        assert r.linhas[0][0] >= 0

    def test_drop_table_bloqueado(self) -> None:
        executor = self._executor()
        with pytest.raises(ConsultaBloqueada):
            executor.executar("DROP TABLE diario")

    def test_consulta_pesada_dispara_tempo_esgotado(self) -> None:
        executor = self._executor(timeout_s=0.5)
        with pytest.raises(TempoEsgotado):
            executor.executar("SELECT count(*) FROM generate_series(1, 300000000)")

    def test_dicionario_cobre_tabelas_e_colunas_do_banco(self) -> None:
        executor = self._executor()
        tabelas_banco = executor.listar_tabelas()
        tabelas_dic = carregar_dicionario("neon")["tabelas"]

        assert set(tabelas_dic) <= set(tabelas_banco), (
            f"tabelas no dicionário ausentes no banco: {set(tabelas_dic) - set(tabelas_banco)}"
        )
        for tabela in tabelas_banco:
            if tabela not in tabelas_dic:
                continue
            info = tabelas_dic[tabela]
            conhecidas = set(info.get("colunas", {})) | set(info.get("ocultas", []))
            reais = {c for c, _ in executor.colunas(tabela)}
            assert reais <= conhecidas, (
                f"{tabela}: colunas não descritas nem ocultas no dicionário: {reais - conhecidas}"
            )
