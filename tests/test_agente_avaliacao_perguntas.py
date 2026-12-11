from __future__ import annotations

import collections
import re
import shutil

import pytest
import yaml

from clima_teresina.agente.avaliacao.perguntas import (
    ARQUIVO_PERGUNTAS,
    CATEGORIAS,
    carregar_perguntas,
    filtrar_por_fonte,
    recalcular_respostas,
)
from clima_teresina.agente.avaliacao.referencias import atualizar_respostas, validar_estrutura
from clima_teresina.agente.executor import ExecutorDuckDB, validar_sql
from clima_teresina.agente.executor_postgres import validar_sql_postgres
from clima_teresina.agente.fontes import BANCO_LOCAL


def test_arquivo_de_perguntas_bem_formado():
    dados = yaml.safe_load(ARQUIVO_PERGUNTAS.read_text(encoding="utf-8"))
    assert validar_estrutura(dados) == []
    perguntas = carregar_perguntas()
    assert 50 <= len(perguntas) <= 54
    assert "horario" not in CATEGORIAS
    ids = [p.id for p in perguntas]
    assert len(ids) == len(set(ids))
    assert all(re.fullmatch(r"[cn]\d{2}", i) for i in ids)
    categorias = collections.Counter(p.categoria for p in perguntas)
    assert categorias["sem_resposta"] >= 4
    assert categorias["ambigua"] >= 3
    assert categorias["lacunas"] >= 2
    assert any(p.fonte == "neon" for p in perguntas)
    assert any(p.fonte is None for p in perguntas)


def test_toda_pergunta_com_sql_tem_resposta_e_sql_valido():
    for p in carregar_perguntas():
        if p.sem_resposta:
            assert p.sql is None and p.resposta is None
            continue
        assert p.sql, f"{p.id} sem SQL"
        validar_sql(p.sql)
        validar_sql_postgres(p.sql)
        for alternativo in p.sql_alternativos:
            validar_sql(alternativo)
            validar_sql_postgres(alternativo)
        if p.fonte == "neon":
            assert p.resposta == []
            continue
        assert p.resposta, f"{p.id} sem resposta calculada"
        assert len(p.respostas_alternativas) == len(p.sql_alternativos)


def test_nenhuma_pergunta_cita_justica_ou_processos():
    proibidos = re.compile(r"\b(justiç\w*|justic\w*|processo\w*|tj[\s-]?pi|tribunal|comarca\w*)\b", re.I)
    for p in carregar_perguntas():
        for texto in (p.pergunta, p.sql or "", p.observacao):
            assert not proibidos.search(texto), f"{p.id} menciona termo fora do domínio: {texto!r}"


def test_validar_estrutura_aponta_erros():
    dados = {
        "perguntas": [
            {"id": "a", "pergunta": "x", "categoria": "horario", "sql": "SELECT 1"},
            {"id": "a", "pergunta": "y", "categoria": "sem_resposta", "sql": "SELECT 1"},
            {"id": "b", "pergunta": "", "categoria": "agregacao"},
            {"id": "c", "pergunta": "z", "categoria": "agregacao", "sql": "SELECT 1", "fonte": "invalida"},
        ]
    }
    erros = validar_estrutura(dados)
    assert any("categoria inválida" in e for e in erros)
    assert any("id repetido" in e for e in erros)
    assert any("não deve ter SQL" in e for e in erros)
    assert any("falta o SQL" in e for e in erros)
    assert any("sem texto" in e for e in erros)
    assert any("fonte inválida" in e for e in erros)


def test_filtrar_por_fonte_pula_so_neon_no_local():
    perguntas = carregar_perguntas()
    aplicaveis_local, puladas_local = filtrar_por_fonte(perguntas, "local")
    aplicaveis_neon, puladas_neon = filtrar_por_fonte(perguntas, "neon")
    assert puladas_local and all(p.fonte == "neon" for p in puladas_local)
    assert all(p.fonte != "neon" for p in aplicaveis_local)
    assert len(aplicaveis_local) + len(puladas_local) == len(perguntas)
    assert puladas_neon == []
    assert len(aplicaveis_neon) == len(perguntas)


def test_atualizar_respostas_grava_preserva_cabecalho_e_pula_neon(banco_agente_mini, tmp_path):
    arquivo = tmp_path / "perguntas.yaml"
    arquivo.write_text(
        "# cabeçalho\n\nperguntas:\n"
        "- id: c01\n  pergunta: Quantos anos há?\n  categoria: agregacao\n"
        "  sql: SELECT count(*) FROM anual\n"
        "- id: c02\n  pergunta: Previsão?\n  categoria: sem_resposta\n  sql: null\n"
        "- id: n01\n  pergunta: Leitura recente?\n  categoria: agregacao\n"
        "  fonte: neon\n  sql: SELECT temperatura_c FROM leituras LIMIT 1\n  resposta: []\n",
        encoding="utf-8",
    )
    executor = ExecutorDuckDB(banco_agente_mini)
    try:
        esperado = executor.executar("SELECT count(*) FROM anual").linhas[0][0]
        assert atualizar_respostas(executor, arquivo, fonte="local") == []
        texto = arquivo.read_text(encoding="utf-8")
        assert texto.startswith("# cabeçalho")
        carregadas = carregar_perguntas(arquivo)
        assert carregadas[0].resposta == [[esperado]]
        assert carregadas[1].resposta is None
        assert carregadas[2].resposta == []
        # Conferir sem gravar acusa divergência quando a resposta gravada está errada.
        arquivo.write_text(texto.replace(f"- [{esperado}]", f"- [{esperado + 1}]"), encoding="utf-8")
        divergencias = atualizar_respostas(executor, arquivo, gravar=False, fonte="local")
        assert divergencias and "c01" in divergencias[0]
    finally:
        executor.fechar()


def test_recalcular_respostas_atualiza_em_memoria(banco_agente_mini):
    executor = ExecutorDuckDB(banco_agente_mini)
    try:
        esperado = executor.executar("SELECT count(*) FROM anual").linhas[0][0]
        perguntas = [
            carregar_perguntas()[0],
        ]
        perguntas[0].sql = "SELECT count(*) FROM anual"
        perguntas[0].resposta = [[999]]
        mudaram = recalcular_respostas(perguntas, executor)
        assert mudaram == [perguntas[0].id]
        assert perguntas[0].resposta == [[esperado]]
        assert recalcular_respostas(perguntas, executor) == []
    finally:
        executor.fechar()


def test_respostas_gravadas_conferem_com_o_banco_local_real(tmp_path):
    if not BANCO_LOCAL.exists():
        pytest.skip("Banco local data/processed/agente.duckdb ausente neste ambiente")
    copia = tmp_path / "perguntas.yaml"
    shutil.copy(ARQUIVO_PERGUNTAS, copia)
    executor = ExecutorDuckDB(BANCO_LOCAL)
    try:
        assert atualizar_respostas(executor, copia, gravar=False, fonte="local") == []
    finally:
        executor.fechar()
