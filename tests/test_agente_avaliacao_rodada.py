from __future__ import annotations

import json
from typing import Any

import pytest

from clima_teresina import cli
from clima_teresina.agente import fontes, llm
from clima_teresina.agente.agente import RespostaAgente
from clima_teresina.agente.avaliacao import perguntas as modulo_perguntas
from clima_teresina.agente.avaliacao import rodada as modulo_rodada
from clima_teresina.agente.avaliacao.perguntas import Pergunta
from clima_teresina.agente.avaliacao.resumo import agrupar, carregar_rodadas, resumo_markdown
from clima_teresina.agente.avaliacao.rodada import (
    carregar_rodada,
    corrigir,
    numeros_no_texto,
    recorrigir,
    relatorio_markdown,
    rodar,
    salvar,
    valores_no_texto,
)
from clima_teresina.agente.executor import ResultadoSQL
from clima_teresina.agente.llm import ChamadaFerramenta, RespostaLLM


def _resposta(texto="", linhas=None, encontrou=True, custo=0.01, interrompido=None):
    resultado = ResultadoSQL(sql="SELECT 1", colunas=["x"], linhas=linhas) if linhas else None
    return RespostaAgente(
        pergunta="?",
        resposta=texto,
        sql="SELECT 1" if linhas else None,
        resultado=resultado,
        encontrou_resposta=encontrou,
        custo_usd=custo,
        segundos=1.0,
        modelo="gpt-6.1-terra",
        interrompido=interrompido,
    )


P_NUM = Pergunta(
    id="c01", pergunta="Quanto choveu?", categoria="agregacao", sql="SELECT 1558.2", resposta=[[1558.2]]
)
P_SEM = Pergunta(id="c02", pergunta="Previsão?", categoria="sem_resposta", sql=None, resposta=None)


def test_numeros_no_texto_em_portugues():
    nums = numeros_no_texto("Choveu 1.558,2 mm em 2018; média 30,61 °C em outubro.")
    assert 1558.2 in nums and 2018 in nums and 30.61 in nums and 10 in nums


def test_numeros_no_texto_lista_sem_espaco_nao_quebra():
    nums = numeros_no_texto("meses 9,10,11,12 e versão 1.2.3")
    assert {9, 10, 11, 12} <= set(nums)


def test_valores_no_texto_com_datas():
    assert valores_no_texto([["2018-03-30"]], "O dia foi 30/03/2018.")
    assert valores_no_texto([["2018-03-30"]], "Foi em 30 de março de 2018.")
    assert not valores_no_texto([["2018-03-30"]], "Foi em 2018.")


def test_corrigir_acerto_por_execucao():
    r = corrigir(P_NUM, _resposta("Choveu 1.558,2 mm", [(1558.2,)]))
    assert r.acertou and r.acerto_texto


def test_corrigir_resultado_errado_mas_texto_certo():
    r = corrigir(P_NUM, _resposta("Choveu 1.558,2 mm", [(1000.0,)]))
    assert not r.acertou and r.acerto_texto


def test_corrigir_disse_que_nao_sabe_mas_havia_dados():
    r = corrigir(P_NUM, _resposta("Não sei", encontrou=False))
    assert not r.acertou and "não há dados" in r.motivo


def test_corrigir_sem_resposta():
    assert corrigir(P_SEM, _resposta("Não há previsão no banco.", encontrou=False)).acertou
    assert not corrigir(P_SEM, _resposta("Vai chover 3 mm", [(3,)])).acertou


def test_corrigir_interrompido():
    r = corrigir(P_NUM, _resposta(interrompido="limite"))
    assert not r.acertou and "interrompido" in r.motivo


class AgenteFalso:
    estrategia = "esquema_no_prompt"
    versao = "v2"
    fonte = "local"
    instrucoes = ""

    class cliente:
        modelo = "gpt-6.1-terra"

    def perguntar(self, pergunta):
        if pergunta == "Previsão?":
            return _resposta("Sem dados", encontrou=False, custo=0.02)
        return _resposta("1558,2 mm", [(1558.2,)], custo=0.02)


def test_rodar_e_salvar(tmp_path):
    rodada = rodar(AgenteFalso(), [P_NUM, P_SEM], teto_usd=1.0, paralelo=2, avisar=lambda _: None)
    assert [r.id for r in rodada.resultados] == ["c01", "c02"]
    assert rodada.acuracia == 1.0
    assert rodada.custo_total == pytest.approx(0.04)
    md, js = salvar(rodada, tmp_path)
    texto = md.read_text(encoding="utf-8")
    assert "Acurácia de execução: 100%" in texto
    assert json.loads(js.read_text(encoding="utf-8"))["acuracia"] == 1.0


def test_teto_de_gasto_para_de_enviar_perguntas():
    perguntas = [
        Pergunta(id=f"c{i:02d}", pergunta="?", categoria="agregacao", sql="SELECT 1", resposta=[[1]])
        for i in range(5)
    ]
    rodada = rodar(AgenteFalso(), perguntas, teto_usd=0.03, paralelo=1, avisar=lambda _: None)
    assert len(rodada.resultados) == 2
    assert rodada.puladas == ["c02", "c03", "c04"]


def test_relatorio_lista_erros_com_sql():
    rodada = rodar(AgenteFalso(), [P_NUM], avisar=lambda _: None)
    rodada.resultados[0].acertou = False
    texto = relatorio_markdown(rodada)
    assert "## Erros" in texto and "```sql" in texto


def test_resumo_junta_rodadas_e_aponta_perguntas_instaveis(tmp_path):
    arquivos = []
    for i, acertou in enumerate([True, False, True]):
        rodada = rodar(AgenteFalso(), [P_NUM, P_SEM], avisar=lambda _: None, rotulo=f"r{i}")
        rodada.resultados[0].acertou = acertou
        _md, js = salvar(rodada, tmp_path)
        arquivos.append(js)
    grupos = agrupar(carregar_rodadas(arquivos))
    assert len(grupos) == 1
    g = grupos[0]
    assert g.chave == "local · gpt-6.1-terra · esquema_no_prompt · v2" and g.n_perguntas == 2
    assert g.acuracias == pytest.approx([1.0, 0.5, 1.0])
    assert g.acertos_por_pergunta()["c01"] == (2, 3)
    texto = resumo_markdown(grupos)
    assert "**83%** (50%–100%)" in texto
    assert "| c01 | 2/3 ⚠️ |" in texto
    assert "| c02 |" not in texto  # sempre certa


def test_recorrigir_aplica_gabarito_novo_a_rodada_gravada(tmp_path):
    rodada = rodar(AgenteFalso(), [P_NUM, P_SEM], avisar=lambda _: None)
    _md, js = salvar(rodada, tmp_path)
    carregada = carregar_rodada(js)
    assert carregada.resultados[0].acertou and carregada.versao == "v2"
    novo = Pergunta(id="c01", pergunta="?", categoria="agregacao", sql="SELECT 1", resposta=[[1.0]])
    assert recorrigir(carregada, [novo, P_SEM]) == ["c01"]
    assert not carregada.resultados[0].acertou
    assert recorrigir(carregada, [novo, P_SEM]) == []


# --- Testes dos subcomandos CLI (sem API nem Neon) ----------------------------------------


class ClienteFalsoAvaliacao:
    """ClienteLLM determinístico que responde direto via ferramenta `responder` com custo controlado."""

    def __init__(self, modelo: str = "gpt-6.1-terra", tokens_saida: int = 5000) -> None:
        self.modelo = modelo
        self.tokens_saida = tokens_saida
        self.chamadas = 0

    def responder(
        self,
        instrucoes: str,
        entrada: list[dict[str, Any]],
        ferramentas: list[dict[str, Any]],
        anterior: str | None = None,
    ) -> RespostaLLM:
        self.chamadas += 1
        pergunta = str(entrada[0].get("content", ""))
        if "Previsão" in pergunta:
            args = {"resposta": "Sem previsão nos dados.", "sql": None, "encontrou_resposta": False}
        elif "leitura mais recente" in pergunta:
            args = {
                "resposta": "Temperatura recente.",
                "sql": "SELECT temperatura_c FROM leituras ORDER BY observado_em DESC LIMIT 1",
                "encontrou_resposta": True,
            }
        else:
            args = {
                "resposta": "Contagem de anos.",
                "sql": "SELECT count(*) FROM anual",
                "encontrou_resposta": True,
            }
        return RespostaLLM(
            id=f"r{self.chamadas}",
            chamadas=[ChamadaFerramenta("responder", args, f"c{self.chamadas}")],
            tokens_entrada=1000,
            tokens_saida=self.tokens_saida,
        )


def _gravar_yaml_teste(caminho, esperado_anos: int) -> None:
    caminho.write_text(
        "perguntas:\n"
        "- id: c01\n"
        "  pergunta: Quantos anos existem?\n"
        "  categoria: agregacao\n"
        "  sql: SELECT count(*) FROM anual\n"
        f"  resposta:\n  - [{esperado_anos}]\n"
        "- id: c02\n"
        "  pergunta: Previsão de chuva amanhã?\n"
        "  categoria: sem_resposta\n"
        "  sql: null\n"
        "  resposta: null\n"
        "- id: n01\n"
        "  pergunta: Qual a temperatura na leitura mais recente?\n"
        "  categoria: agregacao\n"
        "  fonte: neon\n"
        "  sql: SELECT temperatura_c FROM leituras ORDER BY observado_em DESC LIMIT 1\n"
        "  resposta: []\n",
        encoding="utf-8",
    )


def test_cli_avaliar_local_pula_so_neon_e_grava_md_e_json(banco_agente_mini, tmp_path, monkeypatch, capsys):
    from clima_teresina.agente.executor import ExecutorDuckDB

    ex = ExecutorDuckDB(banco_agente_mini)
    try:
        esperado_anos = ex.executar("SELECT count(*) FROM anual").linhas[0][0]
    finally:
        ex.fechar()

    arquivo_yaml = tmp_path / "perguntas.yaml"
    pasta_res = tmp_path / "resultados"
    _gravar_yaml_teste(arquivo_yaml, esperado_anos)

    monkeypatch.setattr(modulo_perguntas, "ARQUIVO_PERGUNTAS", arquivo_yaml)
    monkeypatch.setattr(modulo_rodada, "PASTA_RESULTADOS", pasta_res)
    monkeypatch.setattr(llm, "ClienteOpenAI", lambda modelo="gpt-6.1-terra": ClienteFalsoAvaliacao(modelo))

    codigo = cli.main(
        [
            "avaliar",
            "--fonte",
            "local",
            "--banco",
            str(banco_agente_mini),
            "--modelo",
            "gpt-6.1-terra",
            "--paralelo",
            "1",
            "--teto",
            "0.15",
            "--rotulo",
            "teste",
        ]
    )
    assert codigo == 0
    saida = capsys.readouterr().out
    assert "Pulando 1 pergunta(s)" in saida
    assert "n01" in saida

    mds = list(pasta_res.glob("*.md"))
    jsons = list(pasta_res.glob("*.json"))
    assert len(mds) == 1 and len(jsons) == 1
    dados = json.loads(jsons[0].read_text(encoding="utf-8"))
    assert dados["fonte"] == "local"
    assert dados["acuracia"] == 1.0
    assert [r["id"] for r in dados["resultados"]] == ["c01", "c02"]
    assert "Acurácia de execução: 100%" in mds[0].read_text(encoding="utf-8")


def test_cli_avaliar_repeticoes_respeita_teto_total(banco_agente_mini, tmp_path, monkeypatch, capsys):
    from clima_teresina.agente.executor import ExecutorDuckDB

    ex = ExecutorDuckDB(banco_agente_mini)
    try:
        esperado_anos = ex.executar("SELECT count(*) FROM anual").linhas[0][0]
    finally:
        ex.fechar()

    arquivo_yaml = tmp_path / "perguntas.yaml"
    pasta_res = tmp_path / "resultados"
    _gravar_yaml_teste(arquivo_yaml, esperado_anos)

    # Com gpt-6.1-terra ($1/1M entrada, $5/1M saída), 1000 de entrada + 5000 de saída = $0.026 por
    # pergunta ($0.052 por rodada). Com teto total de $0.07 e 3 repetições, a 2ª rodada atinge o
    # teto depois da 1ª pergunta ($0.078), pula a 2ª e a 3ª repetição não chega a rodar.
    monkeypatch.setattr(modulo_perguntas, "ARQUIVO_PERGUNTAS", arquivo_yaml)
    monkeypatch.setattr(modulo_rodada, "PASTA_RESULTADOS", pasta_res)
    monkeypatch.setattr(
        llm,
        "ClienteOpenAI",
        lambda modelo="gpt-6.1-terra": ClienteFalsoAvaliacao(modelo, tokens_saida=5000),
    )

    codigo = cli.main(
        [
            "avaliar",
            "--fonte",
            "local",
            "--banco",
            str(banco_agente_mini),
            "--modelo",
            "gpt-6.1-terra",
            "--repeticoes",
            "3",
            "--paralelo",
            "1",
            "--teto",
            "0.07",
        ]
    )
    assert codigo == 0
    saida = capsys.readouterr().out
    assert "Teto de US$ 0.07 atingido; parando." in saida
    jsons = sorted(pasta_res.glob("*.json"))
    assert len(jsons) == 2
    gasto_total = sum(json.loads(j.read_text(encoding="utf-8"))["custo_total"] for j in jsons)
    assert gasto_total >= 0.07
    # A segunda rodada teve pelo menos uma pergunta pulada pelo teto restante.
    ultima = json.loads(jsons[-1].read_text(encoding="utf-8"))
    assert ultima["puladas"] == ["c02"]


class ExecutorNeonFalso:
    """Executor falso para testar o fluxo ao vivo (`neon`) sem conectar ao Postgres."""

    nome = "clima_teresina"
    dialeto = "PostgreSQL"

    def __init__(self) -> None:
        self.temperatura = 30.0
        self.chamadas_leituras = 0

    def listar_tabelas(self) -> list[str]:
        return ["anual", "diario", "leituras", "mensal"]

    def colunas(self, tabela: str) -> list[tuple[str, str]]:
        if tabela == "leituras":
            return [("observado_em", "TIMESTAMP WITH TIME ZONE"), ("temperatura_c", "DOUBLE")]
        return [("ano", "SMALLINT")]

    def executar(self, sql: str) -> ResultadoSQL:
        if "leituras" in sql and "min(" not in sql.lower() and "count(*) - count" not in sql.lower():
            self.chamadas_leituras += 1
            return ResultadoSQL(sql=sql, colunas=["temperatura_c"], linhas=[(self.temperatura,)])
        if "count(*) - count" in sql.lower():
            return ResultadoSQL(sql=sql, colunas=["c"], linhas=[(1, 0, 0, 2026, 2026, 30.0, 30.0)])
        return ResultadoSQL(sql=sql, colunas=["c"], linhas=[(3,)])


def test_cli_avaliar_neon_recalcula_gabarito_ao_vivo(tmp_path, monkeypatch, capsys):
    arquivo_yaml = tmp_path / "perguntas.yaml"
    pasta_res = tmp_path / "resultados"
    _gravar_yaml_teste(arquivo_yaml, 3)

    executor_falso = ExecutorNeonFalso()
    monkeypatch.setattr(modulo_perguntas, "ARQUIVO_PERGUNTAS", arquivo_yaml)
    monkeypatch.setattr(modulo_rodada, "PASTA_RESULTADOS", pasta_res)
    monkeypatch.setattr(fontes, "criar_executor", lambda fonte, banco=None: executor_falso)
    monkeypatch.setattr(
        llm, "ClienteOpenAI", lambda modelo="gpt-6.1-terra": ClienteFalsoAvaliacao(modelo, tokens_saida=100)
    )

    codigo = cli.main(["avaliar", "--fonte", "neon", "--modelo", "gpt-6.1-terra", "--paralelo", "1"])
    assert codigo == 0
    saida = capsys.readouterr().out
    assert "Respostas de referência recalculadas agora: n01" in saida
    jsons = list(pasta_res.glob("*.json"))
    assert len(jsons) == 1
    dados = json.loads(jsons[0].read_text(encoding="utf-8"))
    assert dados["fonte"] == "neon"
    assert dados["acuracia"] == 1.0
    por_id = {r["id"]: r for r in dados["resultados"]}
    assert por_id["n01"]["esperado"] == [[30.0]]


def test_cli_resumo_recorrigir_e_referencias(banco_agente_mini, tmp_path, monkeypatch, capsys):
    from clima_teresina.agente.executor import ExecutorDuckDB

    ex = ExecutorDuckDB(banco_agente_mini)
    try:
        esperado_anos = ex.executar("SELECT count(*) FROM anual").linhas[0][0]
    finally:
        ex.fechar()

    arquivo_yaml = tmp_path / "perguntas.yaml"
    pasta_res = tmp_path / "resultados"
    _gravar_yaml_teste(arquivo_yaml, esperado_anos)
    monkeypatch.setattr(modulo_perguntas, "ARQUIVO_PERGUNTAS", arquivo_yaml)
    monkeypatch.setattr(modulo_rodada, "PASTA_RESULTADOS", pasta_res)

    # referencias --verificar
    assert (
        cli.main(["referencias", "--fonte", "local", "--banco", str(banco_agente_mini), "--verificar"]) == 0
    )
    assert "Respostas conferem com o banco." in capsys.readouterr().out

    # resumo
    r_local = rodar(AgenteFalso(), [P_NUM, P_SEM], avisar=lambda _: None, rotulo="r1")
    _md, js_local = salvar(r_local, pasta_res)
    saida_resumo = tmp_path / "RESUMO.md"
    assert cli.main(["resumo", "--saida", str(saida_resumo)]) == 0
    assert saida_resumo.exists() and "local · gpt-6.1-terra" in saida_resumo.read_text(encoding="utf-8")

    # recorrigir pula fonte neon (ao vivo) e processa fonte local
    r_neon = rodar(AgenteFalso(), [P_NUM], avisar=lambda _: None, rotulo="r1")
    r_neon.fonte = "neon"
    _md_n, js_neon = salvar(r_neon, pasta_res)
    assert cli.main(["recorrigir", str(js_neon), str(js_local)]) == 0
    out = capsys.readouterr().out
    assert "fonte ao vivo" in out
    assert js_local.name in out
