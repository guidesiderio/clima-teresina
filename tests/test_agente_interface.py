from __future__ import annotations

import datetime as dt
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from clima_teresina import coleta
from clima_teresina.agente import interface
from clima_teresina.agente.agente import Agente, Passo, RespostaAgente
from clima_teresina.agente.executor import ExecutorDuckDB, ResultadoSQL
from clima_teresina.agente.llm import MODELOS_PERMITIDOS, ChamadaFerramenta, RespostaLLM, custo_usd

APP = str(Path(__file__).resolve().parents[1] / "streamlit_app.py")
SQL = "SELECT count(*) AS dias FROM diario"


class ModeloRoteirizado:
    modelo = "gpt-6.1-terra"

    def __init__(self) -> None:
        self.roteiro = [
            RespostaLLM(
                "r1",
                [ChamadaFerramenta("executar_sql", {"plano": "contar dias", "sql": SQL}, "c1")],
            ),
            RespostaLLM(
                "r2",
                [
                    ChamadaFerramenta(
                        "responder",
                        {"resposta": "Há dias medidos no histórico.", "sql": SQL, "encontrou_resposta": True},
                        "c2",
                    )
                ],
                tokens_entrada=100,
                tokens_saida=10,
            ),
        ]

    def responder(self, instrucoes, entrada, ferramentas, anterior=None):
        return self.roteiro.pop(0)


@pytest.fixture(autouse=True)
def _ambiente_isolado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Isola variáveis de ambiente e impede leitura do `.env` nos testes da interface."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("PERGUNTE_BANCO", str(tmp_path / "nao_existe.duckdb"))
    monkeypatch.setenv("PERGUNTE_PASTA_HORARIO", str(tmp_path / "sem_horario"))
    monkeypatch.setattr(coleta, "carregar_env", lambda *_args, **_kwargs: None)


def _app() -> AppTest:
    return AppTest.from_file(APP, default_timeout=30)


def test_validar_pergunta():
    assert interface.validar_pergunta("   ", 0) == "Escreva uma pergunta."
    assert "longa demais" in (interface.validar_pergunta("x" * 301, 0) or "")
    assert "Limite" in (interface.validar_pergunta("Quanto choveu?", interface.LIMITE_PERGUNTAS_SESSAO) or "")
    assert interface.validar_pergunta("Quanto choveu em 2018?", 0) is None


def test_descrever_passo_tipos():
    erro_sql = interface.descrever_passo(
        Passo("ferramenta", "executar_sql", {"plano": "contar", "sql": "SELEC"}, "ERRO: sintaxe", True)
    )
    assert erro_sql["rotulo"] == "Erro no SQL: contar"
    assert erro_sql["erro"] is True
    assert "```sql" in erro_sql["detalhe"] and "ERRO: sintaxe" in erro_sql["detalhe"]

    ok_sql = interface.descrever_passo(
        Passo("ferramenta", "executar_sql", {"plano": "contar", "sql": SQL}, "| dias |")
    )
    assert ok_sql["rotulo"] == "contar" and ok_sql["erro"] is False

    recusa = interface.descrever_passo(Passo("ferramenta", "responder", {}, "SQL inválido", True))
    assert recusa["rotulo"] == "Verificação recusou a resposta" and recusa["erro"] is True

    pronto = interface.descrever_passo(Passo("ferramenta", "responder", {}))
    assert pronto == {"rotulo": "Resposta pronta", "detalhe": "", "erro": False}

    esquema = interface.descrever_passo(
        Passo("ferramenta", "descrever_tabela", {"tabela": "diario"}, "colunas...")
    )
    assert esquema["rotulo"] == "Leu o esquema diario" and "colunas..." in esquema["detalhe"]

    generico = interface.descrever_passo(Passo("texto", "outro", {}, "detalhe", False))
    assert generico == {"rotulo": "outro", "detalhe": "detalhe", "erro": False}


def test_mensagem_da_resposta_e_resumo_custo():
    r = RespostaAgente(
        pergunta="Quantos dias há?",
        resposta="Há 2 dias.",
        sql=SQL,
        resultado=ResultadoSQL(SQL, ["dias"], [(2,)]),
        encontrou_resposta=True,
        passos=[
            Passo("ferramenta", "executar_sql", {"plano": "contar", "sql": "SELEC"}, "ERRO: x", True),
            Passo("ferramenta", "executar_sql", {"plano": "contar", "sql": SQL}, "| dias |"),
            Passo("ferramenta", "responder", {}),
        ],
        tokens_entrada=100,
        tokens_saida=10,
        custo_usd=0.0012,
        segundos=3.21,
        modelo="gpt-6.1-terra",
        erros_sql=1,
    )
    m = interface.mensagem_da_resposta(r)
    assert m["papel"] == "assistant" and m["conteudo"] == "Há 2 dias."
    assert m["tabela"] == {"colunas": ["dias"], "linhas": [[2]], "truncado": False}
    assert [p["rotulo"] for p in m["passos"]] == ["Erro no SQL: contar", "contar", "Resposta pronta"]
    assert m["passos"][0]["erro"] and "```sql" in m["passos"][1]["detalhe"]

    resumo = interface.resumo_custo(m)
    assert "gpt-6.1-terra" in resumo
    assert "3,2 s" in resumo
    assert "110 tokens" in resumo
    assert "US$ 0,0012" in resumo
    assert "1 erro de SQL no caminho" in resumo

    m["erros_sql"] = 2
    assert "2 erros de SQL no caminho" in interface.resumo_custo(m)


def test_gasto_diario_reserva_acerta_e_zera_no_dia_seguinte():
    dia = [dt.date(2026, 12, 10)]
    gasto = interface.GastoDiario(teto_usd=0.10, hoje=lambda: dia[0])
    assert gasto.reservar(0.07) is None
    bloqueio = gasto.reservar(0.07)  # 0,14 passaria do teto
    assert bloqueio is not None and "limite de gasto" in bloqueio
    gasto.acertar(0.07, 0.002)  # custo real bem menor que a reserva
    assert gasto.gasto_usd == pytest.approx(0.002)
    assert gasto.reservar(0.07) is None
    dia[0] = dt.date(2026, 12, 11)
    assert gasto.gasto_usd == 0.0


def test_gasto_diario_reservas_simultaneas_nao_furam_o_teto():
    gasto = interface.GastoDiario(teto_usd=0.50)
    with ThreadPoolExecutor(16) as pool:
        motivos = list(pool.map(lambda _: gasto.reservar(0.07), range(40)))
    aceitas = sum(m is None for m in motivos)
    assert aceitas == 7  # 7 x 0,07 = 0,49
    assert gasto.gasto_usd <= 0.50


def test_reserva_por_pergunta_cobre_pior_caso_de_todos_os_modelos():
    assert tuple(interface.MODELOS) == MODELOS_PERMITIDOS
    assert interface.RESERVA_POR_PERGUNTA_USD == 0.25
    entrada_pior_caso = 8 * 15_000
    saida_pior_caso = 8 * 2_500
    for modelo in MODELOS_PERMITIDOS:
        pior_caso = custo_usd(modelo, entrada_pior_caso, 0, saida_pior_caso, escrita_cache=entrada_pior_caso)
        assert pior_caso <= interface.RESERVA_POR_PERGUNTA_USD


def test_texto_interrupcao_nao_mostra_mensagem_crua_da_api():
    cru = "AuthenticationError: Error code: 401 - Incorrect API key provided: sk-proj-***abcd"
    texto = interface.texto_interrupcao(cru)
    assert texto is not None and "sk-" not in texto and "AuthenticationError" in texto
    assert interface.texto_interrupcao("limite de 8 passos atingido") == "limite de 8 passos atingido"
    assert interface.texto_interrupcao(None) is None


def test_fontes_disponiveis_com_e_sem_database_url(banco_agente_mini, tmp_path, monkeypatch):
    # Nem banco local, nem Parquets, nem DATABASE_URL.
    assert interface.fontes_disponiveis() == []

    # Apenas DATABASE_URL -> somente neon.
    monkeypatch.setenv("DATABASE_URL", "postgresql://teste:teste@127.0.0.1:1/teste")
    assert interface.fontes_disponiveis() == ["neon"]

    # Banco local existe + DATABASE_URL -> ambas, com local primeiro.
    monkeypatch.setenv("PERGUNTE_BANCO", str(banco_agente_mini))
    assert interface.fontes_disponiveis() == ["local", "neon"]

    # Banco local existe, sem DATABASE_URL -> somente local.
    monkeypatch.delenv("DATABASE_URL")
    assert interface.fontes_disponiveis() == ["local"]

    # Sem banco local, mas há Parquet horário pronto para preparar -> local aparece.
    monkeypatch.setenv("PERGUNTE_BANCO", str(tmp_path / "ainda_nao_existe.duckdb"))
    pasta = tmp_path / "horario"
    (pasta / "ano=2023").mkdir(parents=True)
    (pasta / "ano=2023" / "dados.parquet").write_bytes(b"")
    monkeypatch.setenv("PERGUNTE_PASTA_HORARIO", str(pasta))
    assert interface.fontes_disponiveis() == ["local"]


def test_garantir_banco_prepara_quando_ha_parquet(tmp_path):
    chamadas: list[tuple[Path, Path]] = []

    def preparar_falso(pasta: Path, destino: Path) -> dict[str, int]:
        chamadas.append((pasta, destino))
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(b"ok")
        return {"diario": 1, "mensal": 1, "anual": 1}

    alvo = tmp_path / "sub" / "agente.duckdb"
    pasta_vazia = tmp_path / "vazia"
    pasta_vazia.mkdir()
    assert interface.garantir_banco(alvo, pasta_vazia, preparar_falso) is False
    assert chamadas == []

    pasta_ok = tmp_path / "horario"
    (pasta_ok / "ano=2023").mkdir(parents=True)
    (pasta_ok / "ano=2023" / "dados.parquet").write_bytes(b"")
    assert interface.garantir_banco(alvo, pasta_ok, preparar_falso) is True
    assert chamadas == [(pasta_ok, alvo)]
    # Já existe: não prepara de novo.
    assert interface.garantir_banco(alvo, pasta_ok, preparar_falso) is False
    assert len(chamadas) == 1


def test_sugestoes_e_textos_nao_citam_justica_nem_tabela_horaria():
    todos_textos = [
        *interface.SUGESTOES_LOCAL.keys(),
        *interface.SUGESTOES_LOCAL.values(),
        *interface.SUGESTOES_NEON.keys(),
        *interface.SUGESTOES_NEON.values(),
        *interface.ROTULOS_FONTE.values(),
        *interface.SUBTITULO_FONTE.values(),
        *interface.EXEMPLO_PERGUNTA.values(),
        *(t for titulo, legenda, _ in interface.TEXTOS_FONTE.values() for t in (titulo, legenda)),
    ]
    junto = " ".join(todos_textos).casefold()
    for proibido in ("justiç", "justic", "processo", "tjpi", "datajud", "hora mais quente"):
        assert proibido not in junto

    # Rótulos de modelos sem percentuais antigos de avaliação.
    for rotulo in interface.MODELOS.values():
        assert "%" not in rotulo

    # Sugestões do Neon mencionam coleta/leituras recentes e histórico.
    texto_neon = " ".join(interface.SUGESTOES_NEON.values()).casefold()
    assert "leitura" in texto_neon and "coleta" in texto_neon
    assert "histórico" in texto_neon or "inmet" in texto_neon


# --- Testes de fumaça da interface Streamlit (sem rede nem API) --------------------------


def test_app_abre_com_banco_sintetico_e_sugestoes(banco_agente_mini, monkeypatch):
    monkeypatch.setenv("PERGUNTE_BANCO", str(banco_agente_mini))
    at = _app().run()
    assert not at.exception
    assert at.title[0].value == "Clima de Teresina, em português"
    assert len(at.pills) == 1 and len(at.chat_input) == 1
    assert next(iter(interface.SUGESTOES_LOCAL)) in at.pills[0].options


def test_app_sem_banco_mostra_comando_preparar_agente():
    at = _app().run()
    assert not at.exception
    assert at.error and "uv run clima-teresina preparar-agente" in at.error[0].value


def test_app_troca_para_fonte_neon_quando_database_url_definida(banco_agente_mini, monkeypatch):
    monkeypatch.setenv("PERGUNTE_BANCO", str(banco_agente_mini))
    monkeypatch.setenv("DATABASE_URL", "postgresql://teste:teste@127.0.0.1:1/teste")
    recebidas: list[tuple[str, str]] = []

    def agente_falso(modelo, executor, fonte="local"):
        recebidas.append((fonte, executor.dialeto))
        raise RuntimeError("OPENAI_API_KEY não definida (coloque no .env).")

    with patch("clima_teresina.agente.interface.criar_agente", agente_falso):
        at = _app().run()
        assert not at.exception
        assert next(iter(interface.SUGESTOES_LOCAL)) in at.pills[0].options
        at.segmented_control(key="fonte").set_value("neon").run()
        assert not at.exception
        assert next(iter(interface.SUGESTOES_NEON)) in at.pills[0].options
        at.chat_input[0].set_value("Qual foi a temperatura na leitura mais recente?").run()
    assert recebidas == [("neon", "PostgreSQL")]


def test_app_responde_com_sql_e_tabela(banco_agente_mini, monkeypatch):
    monkeypatch.setenv("PERGUNTE_BANCO", str(banco_agente_mini))

    def agente_falso(modelo, executor, fonte="local"):
        return Agente(ModeloRoteirizado(), ExecutorDuckDB(banco_agente_mini), versao="v2", fonte=fonte)

    with patch("clima_teresina.agente.interface.criar_agente", agente_falso):
        at = _app().run()
        at.chat_input[0].set_value("Quantos dias há?").run()
    assert not at.exception
    assert any("Há dias medidos no histórico." in m.value for m in at.markdown)
    assert at.code[0].value == SQL
    ex = ExecutorDuckDB(banco_agente_mini)
    try:
        esperado = ex.executar(SQL).linhas[0][0]
    finally:
        ex.fechar()
    assert at.dataframe[0].value["dias"].tolist() == [esperado]
    assert at.session_state["perguntas_feitas"] == 1
    assert len(at.pills) == 0  # sugestões somem depois da primeira pergunta


def test_app_respeita_teto_diario(banco_agente_mini, monkeypatch):
    monkeypatch.setenv("PERGUNTE_BANCO", str(banco_agente_mini))

    def agente_falso(modelo, executor, fonte="local"):
        return Agente(ModeloRoteirizado(), ExecutorDuckDB(banco_agente_mini), versao="v2", fonte=fonte)

    with (
        patch("clima_teresina.agente.interface.criar_agente", agente_falso),
        patch.object(interface.GastoDiario, "reservar", lambda self, m=0: "Teto diário"),
    ):
        at = _app().run()
        at.chat_input[0].set_value("Quanto choveu?").run()
    assert not at.exception
    assert at.warning and "Teto diário" in at.warning[0].value
    assert at.session_state["perguntas_feitas"] == 0
    assert at.session_state["mensagens"] == []


def test_app_sugestao_recusada_nao_e_reenviada(banco_agente_mini, monkeypatch):
    monkeypatch.setenv("PERGUNTE_BANCO", str(banco_agente_mini))
    chamadas: list[str] = []

    def sem_chave(modelo, executor, fonte="local"):
        chamadas.append(modelo)
        raise RuntimeError("OPENAI_API_KEY não definida (coloque no .env).")

    with patch("clima_teresina.agente.interface.criar_agente", sem_chave):
        at = _app().run()
        at.pills[0].set_value(next(iter(interface.SUGESTOES_LOCAL))).run()
        assert at.error and "OPENAI_API_KEY" in at.error[0].value
        at.run()  # um rerun qualquer (ex.: trocar o modelo) não reenvia a sugestão
    assert len(chamadas) == 1
    assert not at.error and len(at.pills) == 1


@pytest.mark.parametrize("feitas", [interface.LIMITE_PERGUNTAS_SESSAO])
def test_app_respeita_limite_da_sessao(banco_agente_mini, monkeypatch, feitas):
    monkeypatch.setenv("PERGUNTE_BANCO", str(banco_agente_mini))
    at = _app()
    at.session_state["perguntas_feitas"] = feitas
    at.run()
    at.chat_input[0].set_value("Quanto choveu?").run()
    assert not at.exception
    assert at.warning and "Limite" in at.warning[0].value
