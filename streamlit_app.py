"""Interface local: pergunte em português sobre o clima de Teresina.

Rode com `uv run --env-file .env streamlit run streamlit_app.py`.
"""

from __future__ import annotations

import traceback
import uuid
from pathlib import Path

import pandas as pd
import streamlit as st

from clima_teresina.agente import interface

st.set_page_config(
    page_title="Clima de Teresina — Pergunte aos dados",
    page_icon=":material/query_stats:",
    layout="centered",
)


@st.cache_resource(show_spinner="Preparando o banco local do agente...")
def executor_compartilhado(fonte: str, caminho: str = ""):
    if fonte == "local":
        alvo = Path(caminho) if caminho else interface.caminho_banco()
        interface.garantir_banco(alvo)
        return interface.criar_executor("local", alvo)
    return interface.criar_executor(fonte)


@st.cache_resource
def gasto_diario() -> interface.GastoDiario:
    return interface.GastoDiario()


def desenhar_passos(passos: list[dict], segundos: float) -> None:
    if not passos:
        return
    rotulo = f"Pensou por {segundos:.0f} s · {len(passos)} passo{'s' if len(passos) > 1 else ''}"
    with st.status(rotulo, type="compact", state="complete"):
        for passo in passos:
            estado = "error" if passo["erro"] else "complete"
            with st.status(passo["rotulo"], type="step", state=estado):
                if passo["detalhe"]:
                    st.markdown(passo["detalhe"])


def desenhar_resposta(msg: dict) -> None:
    desenhar_passos(msg["passos"], msg["segundos"])
    if msg.get("interrompido"):
        st.warning(f"O agente não terminou: {msg['interrompido']}", icon=":material/warning:")
    st.markdown(msg["conteudo"])
    if msg.get("sql"):
        with st.expander("SQL usado", icon=":material/code:"):
            st.code(msg["sql"], language="sql")
    if msg.get("tabela") and msg["tabela"]["linhas"]:
        tabela = msg["tabela"]
        df = pd.DataFrame(tabela["linhas"], columns=tabela["colunas"])
        st.dataframe(
            df,
            hide_index=True,
            key=f"tabela_{msg['id']}",
            alt=f"Resultado da consulta: {len(df)} linhas, colunas {', '.join(df.columns)}",
        )
        if tabela["truncado"]:
            st.caption("Resultado cortado no limite de linhas do executor.")
    st.caption(interface.resumo_custo(msg))


# --- Estado da sessão --------------------------------------------------------------------

mensagens: list[dict] = st.session_state.setdefault("mensagens", [])
st.session_state.setdefault("perguntas_feitas", 0)
st.session_state.setdefault("gasto_usd", 0.0)
st.session_state.setdefault("envios", 0)


def nova_conversa() -> None:
    st.session_state.mensagens = []


# --- Barra lateral -----------------------------------------------------------------------

fontes = interface.fontes_disponiveis()

with st.sidebar:
    st.header("Pergunte aos dados")
    if len(fontes) > 1:
        fonte = st.segmented_control(
            "Base de dados",
            fontes,
            format_func=interface.ROTULOS_FONTE.get,
            default=fontes[0],
            key="fonte",
            on_change=nova_conversa,
            required=True,
        )
    elif len(fontes) == 1:
        fonte = fontes[0]
        st.caption(f"Base ativa: {interface.ROTULOS_FONTE[fonte]}")
    else:
        fonte = interface.FONTE_PADRAO
    titulo, legenda_dados, sugestoes_fonte = interface.TEXTOS_FONTE[fonte]
    modelo = st.selectbox(
        "Modelo",
        list(interface.MODELOS),
        format_func=interface.MODELOS.get,
        key="modelo",
    )
    st.button(
        "Nova conversa",
        icon=":material/edit_square:",
        width="stretch",
        on_click=nova_conversa,
        disabled=not mensagens,
    )
    perguntas_usuario = [m for m in mensagens if m["papel"] == "user"]
    if perguntas_usuario:
        st.caption("Nesta conversa")
        with st.container(gap=None):
            for m in reversed(perguntas_usuario):
                st.markdown(f"- {m['conteudo']}")
    st.divider()
    st.caption(
        f"Sessão: {st.session_state.perguntas_feitas} de {interface.LIMITE_PERGUNTAS_SESSAO} "
        f"perguntas · US$ {st.session_state.gasto_usd:.4f}".replace(".", ",")
    )
    st.caption(f"{legenda_dados} Agente local com prompt {interface.VERSAO_PROMPT}.")


# --- Corpo -------------------------------------------------------------------------------

st.title(titulo)
st.caption(interface.SUBTITULO_FONTE[fonte])

if not fontes:
    st.error(
        f"Banco local ({interface.caminho_banco()}) não encontrado. "
        "Rode `uv run clima-teresina preparar-agente` para criá-lo "
        "(ou defina `DATABASE_URL` no ambiente para consultar o Neon).",
        icon=":material/database:",
    )
    st.stop()

try:
    caminho = str(interface.caminho_banco()) if fonte == "local" else ""
    executor = executor_compartilhado(fonte, caminho)
except (FileNotFoundError, RuntimeError) as erro:
    st.error(f"{erro}", icon=":material/database:")
    st.stop()
except Exception:
    traceback.print_exc()  # detalhes só no log do servidor
    st.error(
        "Não foi possível preparar ou abrir a base local agora. "
        "Rode `uv run clima-teresina preparar-agente`.",
        icon=":material/database:",
    )
    st.stop()

pergunta = st.chat_input(
    interface.EXEMPLO_PERGUNTA[fonte],
    max_chars=interface.MAX_CARACTERES_PERGUNTA,
    submit_mode="disable",
)

if not mensagens and not pergunta:
    sugestoes = st.empty()
    escolhida = sugestoes.pills(
        "Experimente",
        list(sugestoes_fonte),
        key=f"sugestao_{fonte}_{st.session_state.envios}",
    )
    if escolhida:
        pergunta = sugestoes_fonte[escolhida]
        sugestoes.empty()

for msg in mensagens:
    with st.chat_message(msg["papel"]):
        if msg["papel"] == "user":
            st.markdown(msg["conteudo"])
        else:
            desenhar_resposta(msg)

if pergunta:
    # Uma sugestão recusada não pode ficar marcada e ser reenviada no próximo rerun.
    st.session_state.envios += 1
    with st.chat_message("user"):
        st.markdown(pergunta)

    with st.chat_message("assistant"):
        motivo = interface.validar_pergunta(pergunta, st.session_state.perguntas_feitas)
        if motivo:
            st.warning(motivo, icon=":material/block:")
            st.stop()
        try:
            agente = interface.criar_agente(modelo, executor, fonte)
        except RuntimeError as erro:  # sem OPENAI_API_KEY
            st.error(str(erro), icon=":material/key:")
            st.stop()
        motivo = gasto_diario().reservar()
        if motivo:
            st.warning(motivo, icon=":material/block:")
            st.stop()
        # Conta antes de chamar o modelo: se a sessão for interrompida (troca de modelo,
        # aba fechada), a pergunta já entrou no limite.
        # Se algo falhar antes do acerto, a reserva fica contada como gasto (lado seguro).
        st.session_state.perguntas_feitas += 1
        with st.status(":shimmer[Consultando os dados]", type="compact"):
            resposta = agente.perguntar(pergunta)
            # Contabiliza antes de qualquer outra chamada st.*, onde um rerun pendente
            # interromperia o script e a resposta (já paga) se perderia.
            gasto_diario().acertar(interface.RESERVA_POR_PERGUNTA_USD, resposta.custo_usd)
            st.session_state.gasto_usd += resposta.custo_usd
            mensagens.append({"id": uuid.uuid4().hex, "papel": "user", "conteudo": pergunta})
            mensagens.append(interface.mensagem_da_resposta(resposta))
    st.rerun()
