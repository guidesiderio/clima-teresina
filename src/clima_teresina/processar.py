"""Converte os CSVs baixados em Parquet particionado por ano.

Saída: `<pasta_saida>/ano=<AAAA>/dados.parquet`, um arquivo por ano civil local
(America/Fortaleza). As três primeiras horas UTC de 1º de janeiro caem no dia 31 de dezembro
local, então cada CSV alimenta dois anos locais; por isso a partição é feita depois de juntar
todos os arquivos. Rodar de novo reescreve as partições: o processo é idempotente.
"""

from __future__ import annotations

import logging
import os
import shutil
from dataclasses import dataclass
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from clima_teresina.inmet import CODIGO_ESTACAO
from clima_teresina.parser import ESQUEMA, ErroFormato, ler_csv_inmet

log = logging.getLogger(__name__)


@dataclass
class ResumoProcessamento:
    arquivos: int
    linhas: int
    duplicadas: int
    anos: list[int]


def ler_pasta(pasta_csv: Path, estacao: str = CODIGO_ESTACAO) -> tuple[pa.Table, int, int]:
    tabelas = []
    lidas = duplicadas = 0
    for caminho in sorted(pasta_csv.glob("*.csv")):
        try:
            arquivo = ler_csv_inmet(caminho.read_bytes(), estacao=estacao)
        except ErroFormato as erro:
            raise ErroFormato(f"{caminho}: {erro}") from erro
        lidas += arquivo.linhas_lidas
        duplicadas += arquivo.linhas_duplicadas
        tabelas.append(arquivo.tabela)
        log.info("%s: %d linhas", caminho.name, arquivo.tabela.num_rows)
    if not tabelas:
        return ESQUEMA.empty_table(), 0, 0
    tabela = pa.concat_tables(tabelas).sort_by("data_hora_utc")
    # Arquivos vizinhos não se sobrepõem hoje, mas se um dia isso ocorrer fica a primeira linha.
    indices = _primeiras_ocorrencias(tabela.column("data_hora_utc"))
    if len(indices) < tabela.num_rows:
        duplicadas += tabela.num_rows - len(indices)
        tabela = tabela.take(indices)
    return tabela, lidas, duplicadas


def _primeiras_ocorrencias(coluna: pa.ChunkedArray) -> list[int]:
    vistos: set = set()
    indices: list[int] = []
    for i, valor in enumerate(coluna.to_pylist()):
        if valor not in vistos:
            vistos.add(valor)
            indices.append(i)
    return indices


def gravar_particoes(tabela: pa.Table, pasta_saida: Path) -> list[int]:
    """Grava uma partição por ano local, trocando a pasta inteira de forma atômica."""
    anos_coluna = pc.year(tabela.column("data_local"))
    anos = sorted(set(anos_coluna.to_pylist()))
    temporaria = pasta_saida.with_name(pasta_saida.name + ".tmp")
    if temporaria.exists():
        shutil.rmtree(temporaria)
    for ano in anos:
        parte = tabela.filter(pc.equal(anos_coluna, ano))
        destino = temporaria / f"ano={ano}"
        destino.mkdir(parents=True)
        pq.write_table(parte, destino / "dados.parquet", compression="zstd")
    antiga = pasta_saida.with_name(pasta_saida.name + ".old")
    if antiga.exists():
        shutil.rmtree(antiga)
    if pasta_saida.exists():
        os.replace(pasta_saida, antiga)
    try:
        os.replace(temporaria, pasta_saida)
    except OSError:
        # devolve a versão anterior para não ficar sem dados (comum no Windows com arquivo aberto)
        if antiga.exists() and not pasta_saida.exists():
            os.replace(antiga, pasta_saida)
        raise
    if antiga.exists():
        shutil.rmtree(antiga)
    return anos


def processar(pasta_csv: Path, pasta_saida: Path) -> ResumoProcessamento:
    arquivos = sorted(pasta_csv.glob("*.csv"))
    tabela, _, duplicadas = ler_pasta(pasta_csv)
    if tabela.num_rows == 0:
        raise FileNotFoundError(f"Nenhum CSV em {pasta_csv}; rode `clima-teresina baixar` antes")
    anos = gravar_particoes(tabela, pasta_saida)
    return ResumoProcessamento(len(arquivos), tabela.num_rows, duplicadas, anos)
