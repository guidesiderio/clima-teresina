from __future__ import annotations

from clima_teresina import coleta, exportar_neon
from clima_teresina.agente.dicionario import (
    carregar_dicionario,
    contexto_fonte,
    descrever_esquema,
    dicionario_markdown,
    tabelas_da_fonte,
)
from clima_teresina.agente.executor import ExecutorDuckDB, validar_sql
from clima_teresina.agente.executor_postgres import validar_sql_postgres


def test_toda_coluna_do_banco_local_tem_descricao_e_bate_com_exportar_neon(banco_agente_mini):
    executor = ExecutorDuckDB(banco_agente_mini)
    try:
        tabelas_dic = tabelas_da_fonte("local")
        assert set(tabelas_dic) == {"diario", "mensal", "anual"}
        assert "leituras" not in tabelas_dic

        por_nome = {t.nome: t for t in exportar_neon.TABELAS}
        assert set(executor.listar_tabelas()) == set(por_nome)

        for tabela in executor.listar_tabelas():
            assert tabela in tabelas_dic, f"tabela {tabela} sem descrição"
            descritas = set(tabelas_dic[tabela]["colunas"])
            reais = {c for c, _ in executor.colunas(tabela)}
            esperadas = set(por_nome[tabela].nomes)
            assert reais == esperadas == descritas, (
                f"{tabela}: banco={reais}, exportar_neon={esperadas}, dicionario={descritas}"
            )
    finally:
        executor.fechar()


def test_dicionario_neon_inclui_leituras_e_cobre_colunas_da_coleta():
    tabelas_neon = tabelas_da_fonte("neon")
    assert set(tabelas_neon) == {"diario", "mensal", "anual", "leituras"}
    info_leituras = tabelas_neon["leituras"]
    assert info_leituras["fontes"] == ["neon"]
    conhecidas = set(info_leituras["colunas"]) | set(info_leituras["ocultas"])
    esperadas = set(coleta.COLUNAS) | {"carregado_em"}
    assert conhecidas == esperadas


def test_descricao_do_esquema_ignora_leituras_no_local_e_tem_exemplos(banco_agente_mini):
    executor = ExecutorDuckDB(banco_agente_mini)
    try:
        texto = descrever_esquema(executor, ["diario", "leituras"], fonte="local")
        assert "## Tabela diario" in texto
        assert "## Tabela leituras" not in texto
        assert "temp_max (" in texto
        assert "Temperatura máxima do dia" in texto
        assert "Valores: de " in texto
    finally:
        executor.fechar()


def test_contexto_por_fonte_e_exemplos_sql_validos():
    dic = carregar_dicionario("local")
    ctx_local_v1 = contexto_fonte("v1", "local")
    ctx_local_v2 = contexto_fonte("v2", "local")
    ctx_neon_v2 = contexto_fonte("v2", "neon")

    assert "Teresina" in ctx_local_v1
    assert "chuva_mm >= 1" in ctx_local_v1
    assert "temp_media" in ctx_local_v1
    assert "dia_valido" in ctx_local_v1
    assert "DuckDB" in ctx_local_v1
    assert "PostgreSQL" not in ctx_local_v1
    assert "Exemplos resolvidos" not in ctx_local_v1
    assert "Exemplos resolvidos" in ctx_local_v2

    assert "PostgreSQL" in ctx_neon_v2
    assert "leituras" in ctx_neon_v2
    assert "Exemplos resolvidos" in ctx_neon_v2

    for ex in dic["exemplos_v2_por_fonte"]["local"]:
        validar_sql(ex["sql"])
    for ex in dic["exemplos_v2_por_fonte"]["neon"]:
        validar_sql_postgres(ex["sql"])


def test_markdown_do_dicionario(banco_agente_mini):
    executor = ExecutorDuckDB(banco_agente_mini)
    try:
        md = dicionario_markdown(executor, fonte="local")
        assert md.startswith("# Dicionário de dados")
        assert "| `horas_com_temperatura` |" in md
        assert "## `leituras`" not in md
    finally:
        executor.fechar()
