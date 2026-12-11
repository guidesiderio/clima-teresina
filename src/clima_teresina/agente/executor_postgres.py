"""Executor de SQL somente leitura no Postgres do Neon (schema `clima_teresina`).

Defesa em camadas, como no executor DuckDB, mais as travas do próprio Postgres:

1. Validação: exatamente um comando SELECT (o parser do DuckDB classifica; o dialeto é
   próximo o bastante para isso) e nenhuma chamada a funções ou catálogos de sistema
   (`pg_*`, `set_config`, `dblink`, `lo_*`, `information_schema`): um SELECT ainda poderia
   derrubar conexões alheias com `pg_terminate_backend` ou ler a atividade do banco.
2. A consulta roda numa transação `READ ONLY` que sempre termina em ROLLBACK, com
   `statement_timeout` e `search_path` fixados com `SET LOCAL` (valem só nessa transação).
3. Cursor no servidor (`DECLARE ... CURSOR FOR`): o Postgres só aceita uma consulta ali, então
   `SELECT 1; DROP TABLE x` falha mesmo se passasse pela validação, e só as primeiras
   `limite_linhas + 1` linhas trafegam.
"""

from __future__ import annotations

import os
import re
import threading
import time
from typing import Any

from clima_teresina import coleta
from clima_teresina.agente.executor import ConsultaBloqueada, ErroSQL, ResultadoSQL, TempoEsgotado
from clima_teresina.agente.executor import validar_sql as validar_select

SCHEMA_PADRAO = coleta.SCHEMA
FUSO = "America/Fortaleza"

# Nomes que não podem aparecer no SQL do agente (fora de strings).
PROIBIDOS = re.compile(
    r"\b(pg_\w+|set_config|current_setting|dblink\w*|lo_\w+|information_schema|"
    r"txid_\w+|query_to_xml\w*|table_to_xml\w*|cursor_to_xml\w*)\b",
    re.IGNORECASE,
)


# Identificador com escapes Unicode (`U&"\0070g_sleep"`): o Postgres o decodifica para um
# nome proibido que a busca acima não enxerga, então qualquer `U&"` é recusado.
UNICODE_IDENT = re.compile(r'\bU&"', re.IGNORECASE)


# Tokens SQL que podem conter palavras proibidas ou delimitadores, varridos numa única
# passagem da esquerda para a direita para que um literal (ex.: `'--'`) não esconda código.
_TOKENS_SQL = re.compile(
    r"(?P<linha>--[^\n]*)"
    r"|(?P<bloco>/\*.*?\*/)"
    r"|(?P<ident>\"(?:[^\"]|\"\")*\")"
    r"|(?P<dolar>\$(?P<tag>(?:[A-Za-z_]\w*)?)\$.*?\$(?P=tag)\$)"
    r"|(?P<estring>(?<![\w$])[eE]'(?:\\.|''|[^'\\])*')"
    r"|(?P<string>'(?:[^']|'')*')",
    re.DOTALL,
)


def _sem_literais(sql: str) -> str:
    """Troca strings/dollar-quotes por `''` e comentários por espaço num único varrimento.

    Identificadores com aspas duplas permanecem no texto para que `"pg_sleep"(5)` ou
    `"pg_stat_activity"` continuem sendo bloqueados por `PROIBIDOS`.
    """

    def substituir(achado: re.Match[str]) -> str:
        if achado.group("ident") is not None:
            return achado.group(0)
        if achado.group("linha") is not None or achado.group("bloco") is not None:
            return " "
        return "''"

    return _TOKENS_SQL.sub(substituir, sql)


def validar_sql_postgres(sql: str) -> str:
    """Um único SELECT, sem funções nem catálogos de sistema; devolve o SQL limpo."""
    texto = validar_select(sql)
    limpo = _sem_literais(texto)
    if UNICODE_IDENT.search(limpo):
        raise ConsultaBloqueada(
            'Identificadores com escapes Unicode (U&"...") não são permitidos; escreva o nome '
            "da tabela ou coluna direto."
        )
    achado = PROIBIDOS.search(limpo)
    if achado:
        raise ConsultaBloqueada(
            f"A consulta usa {achado.group(1)!r}, que não é permitido. Consulte só as tabelas do esquema."
        )
    return texto


class ExecutorPostgres:
    """Executa SELECTs num schema do Postgres, sempre em transação somente leitura."""

    dialeto = "PostgreSQL"

    def __init__(
        self,
        url: str | None = None,
        schema: str = SCHEMA_PADRAO,
        limite_linhas: int = 200,
        timeout_s: float = 10.0,
        nome: str = SCHEMA_PADRAO,
    ) -> None:
        if url is None:
            coleta.carregar_env()
            url = (os.environ.get("DATABASE_URL") or "").strip()
        if not url:
            raise RuntimeError("DATABASE_URL não definida (coloque no .env).")
        if not re.fullmatch(r"[a-z_][a-z0-9_]*", schema):
            raise ValueError(f"Nome de schema inválido: {schema!r}")
        self._url = url
        self.schema = schema
        self.limite_linhas = limite_linhas
        self.timeout_s = timeout_s
        self.nome = nome
        self._conexao: Any = None
        # Uma conexão só, reaproveitada (abrir uma no Neon custa centenas de ms).
        self._trava = threading.Lock()

    def __repr__(self) -> str:  # nunca mostra a URL, que tem a senha
        return f"ExecutorPostgres(schema={self.schema!r})"

    def _conectar(self) -> Any:
        import psycopg

        if self._conexao is None or self._conexao.closed or self._conexao.broken:
            # autocommit: a transação é aberta à mão, junto com as travas, numa ida e volta.
            self._conexao = psycopg.connect(
                self._url, autocommit=True, connect_timeout=20, application_name=self.nome
            )
        return self._conexao

    def _rodar(self, texto: str, limite_linhas: int) -> tuple[list[str], list[tuple[Any, ...]]]:
        """Roda o SQL (já validado) numa transação somente leitura e desfaz tudo no fim.

        `SET LOCAL` (e não `SET`) porque a URL do Neon costuma passar pelo pgbouncer em modo
        transação: uma configuração de sessão poderia não valer na transação seguinte.
        """
        import psycopg

        timeout_ms = int(self.timeout_s * 1000)
        abertura = (
            "BEGIN READ ONLY; "
            f"SET LOCAL statement_timeout = {timeout_ms}; "
            f"SET LOCAL search_path = {self.schema}; "
            f"SET LOCAL TimeZone = '{FUSO}'"
        )
        for tentativa in (1, 2):  # a conexão ociosa pode ter caído (o Neon suspende)
            con = self._conectar()
            try:
                con.execute(abertura)
                cur = con.cursor(name="consulta_agente")
                try:
                    cur.execute(texto)
                    linhas = cur.fetchmany(limite_linhas + 1)
                    colunas = [d.name for d in cur.description or []]
                finally:
                    self._desfazer(con)
                    cur.close()  # o ROLLBACK já fechou o cursor no servidor
                return colunas, linhas
            except psycopg.errors.QueryCanceled as erro:
                raise TempoEsgotado(
                    f"A consulta passou de {self.timeout_s:g} s e foi interrompida."
                ) from erro
            except psycopg.OperationalError:
                self._fechar()
                if tentativa == 2:
                    raise ErroSQL("Sem conexão com o banco Neon; tente de novo.") from None
            except psycopg.Error as erro:
                mensagem = (getattr(erro.diag, "message_primary", None) or str(erro)).strip()
                raise ErroSQL(f"{type(erro).__name__}: {mensagem}") from erro
        raise AssertionError("inalcançável")

    @staticmethod
    def _desfazer(con: Any) -> None:
        import psycopg

        if con.closed:
            return
        try:
            con.execute("ROLLBACK")
        except psycopg.Error:
            con.close()  # sem saber o estado da transação, melhor abrir outra conexão

    def fechar(self) -> None:
        with self._trava:
            self._fechar()

    def _fechar(self) -> None:
        try:
            if self._conexao is not None:
                self._conexao.close()
        finally:
            self._conexao = None

    def executar(self, sql: str) -> ResultadoSQL:
        texto = validar_sql_postgres(sql)
        return self._resultado(texto, self.limite_linhas)

    def _resultado(self, texto: str, limite_linhas: int) -> ResultadoSQL:
        inicio = time.perf_counter()
        with self._trava:
            colunas, linhas = self._rodar(texto, limite_linhas)
        truncado = len(linhas) > limite_linhas
        avisos = []
        if truncado:
            linhas = linhas[:limite_linhas]
            avisos.append(f"Resultado cortado em {limite_linhas} linhas; agregue ou filtre mais.")
        return ResultadoSQL(
            sql=texto,
            colunas=colunas,
            linhas=[tuple(linha) for linha in linhas],
            truncado=truncado,
            segundos=time.perf_counter() - inicio,
            avisos=avisos,
        )

    # Consultas internas ao catálogo: não passam pela validação (que proíbe
    # information_schema), mas rodam com as mesmas travas.

    def listar_tabelas(self) -> list[str]:
        r = self._resultado(
            "SELECT table_name FROM information_schema.tables "
            f"WHERE table_schema = '{self.schema}' ORDER BY table_name",
            max(self.limite_linhas, 1000),
        )
        return [linha[0] for linha in r.linhas]

    def colunas(self, tabela: str) -> list[tuple[str, str]]:
        """Lista (coluna, tipo) de uma tabela existente."""
        nome = tabela.replace("'", "''")
        r = self._resultado(
            "SELECT column_name, data_type FROM information_schema.columns "
            f"WHERE table_schema = '{self.schema}' AND table_name = '{nome}' "
            "ORDER BY ordinal_position",
            max(self.limite_linhas, 1000),
        )
        if not r.linhas:
            raise ErroSQL(f"Tabela {tabela!r} não existe. Tabelas: {self.listar_tabelas()}")
        return [(c, t) for c, t in r.linhas]
