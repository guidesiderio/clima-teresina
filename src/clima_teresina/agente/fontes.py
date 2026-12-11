"""Fontes de dados que o agente sabe consultar e preparo do banco DuckDB local.

Há duas fontes com o mesmo esquema de histórico (`diario`, `mensal` e `anual`):

- `local` (padrão): arquivo DuckDB `data/processed/agente.duckdb`, montado a partir do
  Parquet horário pelos mesmos SELECTs de `exportar_neon.TABELAS`.
- `neon`: schema `clima_teresina` no Postgres do Neon (via `DATABASE_URL`), que além das
  três tabelas do histórico tem `leituras` (coleta contínua da OpenWeatherMap).
"""

from __future__ import annotations

import os
import uuid
from dataclasses import dataclass
from pathlib import Path

from clima_teresina import coleta, exportar_neon, metricas, qualidade
from clima_teresina.agente.executor import Executor

BANCO_LOCAL = Path("data") / "processed" / "agente.duckdb"


@dataclass(frozen=True)
class Fonte:
    nome: str
    titulo: str
    banco: Path | None  # arquivo DuckDB; None na fonte Postgres (usa DATABASE_URL)
    comando_preparo: str
    tipo: str = "duckdb"  # "duckdb" ou "postgres"
    schema: str = ""  # schema lido na fonte Postgres


FONTES: dict[str, Fonte] = {
    "local": Fonte(
        nome="local",
        titulo="Clima de Teresina local (DuckDB, histórico INMET)",
        banco=BANCO_LOCAL,
        comando_preparo="uv run clima-teresina preparar-agente",
    ),
    "neon": Fonte(
        nome="neon",
        titulo="Clima de Teresina no Neon (histórico INMET e coleta horária)",
        banco=None,
        comando_preparo="defina DATABASE_URL no .env",
        tipo="postgres",
        schema=coleta.SCHEMA,
    ),
}
FONTE_PADRAO = "local"


def obter_fonte(nome: str = FONTE_PADRAO) -> Fonte:
    try:
        return FONTES[nome]
    except KeyError:
        raise ValueError(f"Fonte desconhecida: {nome}. Use {tuple(FONTES)}.") from None


def criar_executor(nome: str = FONTE_PADRAO, banco: str | Path | None = None) -> Executor:
    """Executor somente leitura da fonte: DuckDB local ou Postgres do Neon."""
    fonte = obter_fonte(nome)
    if fonte.tipo == "postgres":
        from clima_teresina.agente.executor_postgres import ExecutorPostgres

        return ExecutorPostgres(schema=fonte.schema, nome=fonte.schema)
    from clima_teresina.agente.executor import ExecutorDuckDB

    caminho = Path(banco) if banco else fonte.banco
    if caminho is None or not caminho.exists():
        raise FileNotFoundError(f"Banco {caminho} não existe. Rode `{fonte.comando_preparo}`.")
    return ExecutorDuckDB(caminho)


def preparar_banco(pasta_horario: Path | str, destino: Path | str = BANCO_LOCAL) -> dict[str, int]:
    """Monta `agente.duckdb` a partir do Parquet horário usando os SELECTs de `exportar_neon`.

    Grava primeiro num arquivo temporário na mesma pasta e renomeia ao final, para não deixar
    um banco pela metade se algo falhar. Devolve o total de linhas por tabela.
    """
    pasta = Path(pasta_horario)
    if not list(pasta.glob("*/*.parquet")):
        raise FileNotFoundError(f"Nenhum Parquet em {pasta}; rode `uv run clima-teresina processar` antes.")
    caminho = Path(destino)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(f".{caminho.stem}.{uuid.uuid4().hex[:8]}.tmp.duckdb")
    con = qualidade.conectar(pasta)
    totais: dict[str, int] = {}
    try:
        metricas.criar_views(con)
        caminho_sql = temporario.as_posix().replace("'", "''")
        con.execute(f"ATTACH '{caminho_sql}' AS destino")
        for tabela in exportar_neon.TABELAS:
            con.execute(f"CREATE TABLE destino.{tabela.nome} AS {tabela.origem}")
            obtidas = [
                linha[0]
                for linha in con.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_catalog = 'destino' AND table_schema = 'main' "
                    f"AND table_name = '{tabela.nome}' ORDER BY ordinal_position"
                ).fetchall()
            ]
            if obtidas != tabela.nomes:
                raise ValueError(f"colunas de {tabela.nome} não batem: {obtidas} != {tabela.nomes}")
            totais[tabela.nome] = int(
                con.execute(f"SELECT count(*) FROM destino.{tabela.nome}").fetchone()[0]
            )
        con.execute("CHECKPOINT destino")
        con.execute("DETACH destino")
    except Exception:
        con.close()
        for sobra in (temporario, temporario.with_name(temporario.name + ".wal")):
            if sobra.exists():
                sobra.unlink()
        raise
    con.close()
    os.replace(temporario, caminho)
    return totais
