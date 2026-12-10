from datetime import date

import pytest
from sinteticos import dias_do_ano, serie_por_dia

from clima_teresina import exportar_neon, metricas
from clima_teresina.exportar_neon import TABELAS, Coluna, Tabela
from clima_teresina.processar import gravar_particoes
from clima_teresina.qualidade import conectar


@pytest.fixture
def con_duck(tmp_path):
    dias = dias_do_ano(2023, maxima=36.0, minima=24.0)
    dias[date(2023, 10, 5)] = (40.5, 25.5)
    gravar_particoes(serie_por_dia(dias), tmp_path / "horario")
    con = conectar(tmp_path / "horario")
    metricas.criar_views(con)
    return con


class CopiaFalsa:
    def __init__(self, destino):
        self.destino = destino

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def write_row(self, linha):
        self.destino.append(tuple(linha))


class CursorFalso:
    def __init__(self, con):
        self.con = con

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def copy(self, sql):
        self.con.sql.append(sql)
        return CopiaFalsa(self.con.copiadas)


class ResultadoFalso:
    def __init__(self, rowcount=0, um=None):
        self.rowcount = rowcount
        self._um = um

    def fetchone(self):
        return self._um


class ConexaoFalsa:
    def __init__(self, total=3, apagadas=0):
        self.sql, self.copiadas = [], []
        self.total, self.apagadas = total, apagadas

    def execute(self, sql, params=None):
        self.sql.append(sql)
        if sql.startswith("select count(*)"):
            return ResultadoFalso(um=(self.total,))
        if sql.startswith("delete"):
            return ResultadoFalso(rowcount=self.apagadas)
        return ResultadoFalso()

    def cursor(self):
        return CursorFalso(self)


def test_origens_batem_com_as_colunas_declaradas(con_duck):
    for tabela in TABELAS:
        dados = exportar_neon.linhas(con_duck, tabela)
        assert dados, tabela.nome
        assert all(len(linha) == len(tabela.colunas) for linha in dados)


def test_conteudo_das_tabelas(con_duck):
    diario = {t.nome: t for t in TABELAS}["diario"]
    dados = exportar_neon.linhas(con_duck, diario)
    assert len(dados) == 365
    por_dia = {linha[0]: dict(zip(diario.nomes, linha, strict=True)) for linha in dados}
    quente = por_dia[date(2023, 10, 5)]
    assert quente["temp_max"] == pytest.approx(40.5)
    assert quente["temp_min"] == pytest.approx(25.5)
    assert quente["dia_valido"] and quente["mes_valido"]

    anual = {t.nome: t for t in TABELAS}["anual"]
    (linha,) = exportar_neon.linhas(con_duck, anual)
    registro = dict(zip(anual.nomes, linha, strict=True))
    assert registro["ano"] == 2023 and registro["ano_valido"]
    assert registro["dias_40"] == 1

    mensal = {t.nome: t for t in TABELAS}["mensal"]
    assert len(exportar_neon.linhas(con_duck, mensal)) == 12


def test_colunas_divergentes_sao_detectadas(con_duck):
    errada = Tabela("x", "d", ("ano",), (Coluna("ano", "smallint", "a"),), "select ano, mes from mensal")
    with pytest.raises(ValueError, match="não batem"):
        exportar_neon.linhas(con_duck, errada)


def test_ddl_comenta_tudo_e_escapa_aspas():
    tabela = Tabela(
        "t", "tabela d'água", ("a", "b"), (Coluna("a", "int", "um"), Coluna("b", "int", "o 'b'")), ""
    )
    comandos = exportar_neon.ddl(tabela)
    assert comandos[0] == "create schema if not exists clima_teresina"
    assert "create table if not exists clima_teresina.t" in comandos[1]
    assert "primary key (a, b)" in comandos[1]
    assert "is 'tabela d''água'" in comandos[2]
    assert comandos[-1] == "comment on column clima_teresina.t.b is 'o ''b'''"
    assert len(comandos) == 3 + 2


def test_todas_as_colunas_tem_descricao():
    for tabela in TABELAS:
        assert tabela.descricao
        assert set(tabela.chave) <= set(tabela.nomes)
        assert all(c.descricao and c.tipo for c in tabela.colunas)


def test_upsert_nao_atualiza_a_chave():
    mensal = {t.nome: t for t in TABELAS}["mensal"]
    sql = exportar_neon.sql_upsert(mensal, "carga")
    assert "on conflict (ano, mes) do update set" in sql
    assert "ano = excluded.ano" not in sql and "mes = excluded.mes" not in sql
    assert "temp_max_media = excluded.temp_max_media" in sql
    apagar = exportar_neon.sql_apagar_ausentes(mensal, "carga")
    assert apagar == (
        "delete from clima_teresina.mensal where (ano, mes) not in (select ano, mes from carga)"
    )


def test_carregar_copia_as_linhas_e_so_mexe_no_schema(con_duck):
    anual = {t.nome: t for t in TABELAS}["anual"]
    dados = exportar_neon.linhas(con_duck, anual)
    con = ConexaoFalsa(total=1)
    assert exportar_neon.carregar(con, anual, dados) == 1
    assert con.copiadas == dados
    copia = next(s for s in con.sql if s.startswith("copy"))
    assert copia.startswith("copy carga_anual (ano, ano_valido,")
    assert any("on commit drop" in s for s in con.sql)
    escritas = [s for s in con.sql if s.split()[0] in ("insert", "delete", "create", "comment", "drop")]
    for s in escritas:
        assert "public." not in s
        assert "clima_teresina" in s or "carga_anual" in s


def test_exportar_sem_banco_vira_erro_curto(con_duck):
    with pytest.raises(exportar_neon.ErroExportacao, match="falha no banco"):
        exportar_neon.exportar(con_duck, "postgresql://ninguem@127.0.0.1:1/x?connect_timeout=1")
