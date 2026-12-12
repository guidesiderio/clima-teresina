"""Lógica da interface Streamlit que não depende do Streamlit (testável com pytest puro).

O app (`streamlit_app.py`) chama `criar_agente` e transforma cada `RespostaAgente` numa
mensagem serializável com `mensagem_da_resposta`, que guarda tudo o que é preciso para redesenhar
a resposta a partir do histórico (texto, SQL, tabela, passos, custo) sem rodar nada de novo.
"""

from __future__ import annotations

import datetime as dt
import math
import os
import threading
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from clima_teresina.agente.agente import MAX_PASSOS_PADRAO, Agente, Passo, RespostaAgente
from clima_teresina.agente.executor import Executor
from clima_teresina.agente.fontes import (
    BANCO_LOCAL,
    FONTE_PADRAO,
    obter_fonte,
    preparar_banco,
)
from clima_teresina.agente.fontes import criar_executor as _criar_executor_fonte
from clima_teresina.agente.llm import (
    MAX_TOKENS_SAIDA_PADRAO,
    MODELOS_PERMITIDOS,
    ClienteLLM,
    ClienteOpenAI,
    custo_usd,
)

PASTA_HORARIO = Path("data") / "processed" / "horario"

MODELOS: dict[str, str] = {
    "gpt-6.1-terra": "gpt-6.1-terra (mais preciso)",
    "gpt-6-luna": "gpt-6-luna (mais barato)",
}
VERSAO_PROMPT = "v2"
# Teto por sessão do navegador: protege a chave da API contra uso exagerado.
LIMITE_PERGUNTAS_SESSAO = int(os.environ.get("PERGUNTE_LIMITE_SESSAO", "20"))
# Teto do servidor inteiro por dia (todas as sessões somadas): recarregar a página zera o
# limite da sessão, mas não este.
TETO_DIARIO_USD = float(os.environ.get("PERGUNTE_TETO_DIARIO_USD", "0.50"))
_TOKENS_ENTRADA_PIOR_CASO = 15_000


def _reserva_por_pergunta_usd() -> float:
    """Calcula a reserva de pior caso de uma pergunta no modelo mais caro.

    Conta: `MAX_PASSOS_PADRAO` (8) chamadas, cada uma com 15 000 tokens de entrada todos
    cobrados como escrita de cache (120 000 no total) e `MAX_TOKENS_SAIDA_PADRAO` (2 500)
    tokens de saída (20 000 no total), arredondado para cima em 2 casas decimais.
    Com `gpt-6.1-terra` (1,25/1M escrita de cache, 5,00/1M saída): 0,15 + 0,10 = US$ 0,25.
    """
    entrada_total = MAX_PASSOS_PADRAO * _TOKENS_ENTRADA_PIOR_CASO
    saida_total = MAX_PASSOS_PADRAO * MAX_TOKENS_SAIDA_PADRAO
    pior_caso = max(
        custo_usd(modelo, entrada_total, 0, saida_total, escrita_cache=entrada_total)
        for modelo in MODELOS_PERMITIDOS
    )
    return math.ceil(round(pior_caso * 100, 6)) / 100


# Pior caso de uma pergunta no modelo mais caro, reservado antes de chamar o modelo e acertado
# pelo custo real depois.
RESERVA_POR_PERGUNTA_USD = _reserva_por_pergunta_usd()
MAX_CARACTERES_PERGUNTA = 300

ROTULOS_FONTE: dict[str, str] = {
    "local": "Histórico (local)",
    "neon": "Neon: histórico + coleta recente",
}

SUGESTOES_LOCAL: dict[str, str] = {
    ":material/thermostat: Mês mais quente de 2019": "Qual foi o mês mais quente de 2019?",
    ":material/water_drop: Chuva em 2018": "Quanto choveu em Teresina em 2018?",
    ":material/local_fire_department: Recorde de dias de 40 °C": (
        "Qual ano teve mais dias com máxima de 40 °C ou mais?"
    ),
    ":material/compare_arrows: Década de 2020 × anos 2000": (
        "Como a média das máximas na década de 2020 se compara com a dos anos 2000?"
    ),
    ":material/nights_stay: Noites quentes por ano": (
        "Quantas noites quentes (mínima de 25 °C ou mais) Teresina teve por ano?"
    ),
    ":material/help: Fora dos dados": "Vai chover amanhã em Teresina?",
}

SUGESTOES_NEON: dict[str, str] = {
    ":material/device_thermostat: Temperatura agora": "Qual foi a temperatura na leitura mais recente?",
    ":material/format_list_numbered: Total de leituras": (
        "Quantas leituras já foram coletadas na base recente?"
    ),
    ":material/local_fire_department: Máxima da coleta": (
        "Qual foi a maior temperatura registrada na coleta recente?"
    ),
    ":material/thermostat: Mês mais quente de 2019": (
        "Qual foi o mês mais quente de 2019 no histórico do INMET?"
    ),
    ":material/help: Fora dos dados": "Vai chover amanhã em Teresina?",
}

# Textos que mudam com a fonte escolhida: (título, legenda dos dados, sugestões).
TEXTOS_FONTE: dict[str, tuple[str, str, dict[str, str]]] = {
    "local": (
        "Clima de Teresina, em português",
        "Dados: estação A312 do INMET (Teresina-PI), 2004 a 2026, horário local "
        "(tabelas diario, mensal e anual).",
        SUGESTOES_LOCAL,
    ),
    "neon": (
        "Clima de Teresina, em português",
        "Dados: Neon (schema clima_teresina) — histórico do INMET (2004 a 2026) "
        "mais coleta horária recente da OpenWeatherMap.",
        SUGESTOES_NEON,
    ),
}

SUBTITULO_FONTE: dict[str, str] = {
    "local": (
        "Faça uma pergunta. O agente escreve o SQL, roda no banco DuckDB local "
        "(somente leitura) e responde com o número e a consulta usada."
    ),
    "neon": (
        "Faça uma pergunta. O agente escreve o SQL, roda no Neon "
        "(transação somente leitura) e responde com o número e a consulta usada."
    ),
}

EXEMPLO_PERGUNTA: dict[str, str] = {
    "local": "Ex.: quanto choveu em março de 2018?",
    "neon": "Ex.: qual foi a temperatura na leitura mais recente?",
}


def caminho_banco() -> Path:
    return Path(os.environ.get("PERGUNTE_BANCO", BANCO_LOCAL))


def pasta_horario() -> Path:
    return Path(os.environ.get("PERGUNTE_PASTA_HORARIO", PASTA_HORARIO))


def pode_preparar_local(pasta: Path | None = None) -> bool:
    """Indica se há Parquet horário suficiente para montar `agente.duckdb`."""
    origem = pasta if pasta is not None else pasta_horario()
    return origem.is_dir() and any(origem.glob("*/*.parquet"))


def neon_configurado() -> bool:
    """A fonte Neon só aparece se `DATABASE_URL` estiver definida no ambiente."""
    return bool((os.environ.get("DATABASE_URL") or "").strip())


def fontes_disponiveis() -> list[str]:
    """Lista as fontes prontas para uso: `local` (se existir ou puder ser preparada) e `neon`."""
    disponiveis: list[str] = []
    if caminho_banco().exists() or pode_preparar_local():
        disponiveis.append("local")
    if neon_configurado():
        disponiveis.append("neon")
    return disponiveis


def garantir_banco(
    caminho: Path | None = None,
    pasta: Path | None = None,
    preparar: Callable[..., dict[str, int]] | None = None,
) -> bool:
    """Monta `agente.duckdb` a partir do Parquet horário se faltar e os Parquets existirem.

    Devolve True se precisou preparar. Sem Parquets, não faz nada (o executor avisa para rodar
    `uv run clima-teresina preparar-agente`).
    """
    alvo = caminho if caminho is not None else caminho_banco()
    if alvo.exists():
        return False
    origem = pasta if pasta is not None else pasta_horario()
    if not pode_preparar_local(origem):
        return False
    fn = preparar_banco if preparar is None else preparar
    fn(origem, alvo)
    return True


class GastoDiario:
    """Soma o custo de todas as sessões no dia (horário do servidor), com trava de thread."""

    def __init__(
        self, teto_usd: float = TETO_DIARIO_USD, hoje: Callable[[], dt.date] = dt.date.today
    ) -> None:
        self.teto_usd = teto_usd
        self._hoje = hoje
        self._dia = hoje()
        self._gasto = 0.0
        self._trava = threading.Lock()

    def _virar_dia(self) -> None:
        if self._hoje() != self._dia:
            self._dia, self._gasto = self._hoje(), 0.0

    @property
    def gasto_usd(self) -> float:
        with self._trava:
            self._virar_dia()
            return self._gasto

    def reservar(self, maximo_usd: float = RESERVA_POR_PERGUNTA_USD) -> str | None:
        """Reserva o pior caso de uma pergunta antes de chamar o modelo (atômico).

        Devolve o motivo do bloqueio, ou None se a reserva foi feita. Checar e somar na mesma
        trava impede que várias sessões passem juntas quando o gasto está perto do teto.
        """
        with self._trava:
            self._virar_dia()
            if self._gasto + maximo_usd > self.teto_usd:
                return (
                    "O app atingiu o limite de gasto de hoje com o modelo de linguagem. "
                    "Volte amanhã ou ajuste PERGUNTE_TETO_DIARIO_USD."
                )
            self._gasto += maximo_usd
            return None

    def acertar(self, reservado_usd: float, real_usd: float) -> None:
        """Troca a reserva pelo custo real, depois da resposta."""
        with self._trava:
            self._virar_dia()
            self._gasto = max(0.0, self._gasto - reservado_usd) + real_usd


def texto_interrupcao(motivo: str | None) -> str | None:
    """Versão do motivo de interrupção que pode ir para a tela.

    Falhas da API trazem a mensagem crua do SDK (que pode citar parte da chave); na tela fica
    só o tipo do erro.
    """
    if motivo is None or motivo.startswith("limite de"):
        return motivo
    tipo = motivo.split(":", 1)[0].strip()
    return f"falha ao consultar o modelo de linguagem ({tipo})"


def criar_cliente(modelo: str) -> ClienteLLM:
    return ClienteOpenAI(modelo=modelo)


def criar_executor(fonte: str = FONTE_PADRAO, caminho: str | Path | None = None) -> Executor:
    obter_fonte(fonte)
    if fonte == "local":
        return _criar_executor_fonte("local", caminho or caminho_banco())
    return _criar_executor_fonte(fonte)


def criar_agente(modelo: str, executor: Executor, fonte: str = FONTE_PADRAO) -> Agente:
    return Agente(criar_cliente(modelo), executor, versao=VERSAO_PROMPT, fonte=fonte)


def validar_pergunta(texto: str, perguntas_feitas: int) -> str | None:
    """Devolve o motivo para recusar a pergunta, ou None se ela pode ir ao modelo."""
    if not texto.strip():
        return "Escreva uma pergunta."
    if len(texto) > MAX_CARACTERES_PERGUNTA:
        return f"Pergunta longa demais (máximo de {MAX_CARACTERES_PERGUNTA} caracteres)."
    if perguntas_feitas >= LIMITE_PERGUNTAS_SESSAO:
        return (
            f"Limite de {LIMITE_PERGUNTAS_SESSAO} perguntas por sessão atingido. "
            "Recarregue a página mais tarde."
        )
    return None


def descrever_passo(passo: Passo) -> dict[str, Any]:
    """Rótulo e detalhe (Markdown) de um passo do agente, para a linha do tempo."""
    args = passo.argumentos
    if passo.nome == "executar_sql":
        plano = args.get("plano") or "Consulta"
        detalhe = f"```sql\n{str(args.get('sql', '')).strip()}\n```"
        if passo.erro:
            return {
                "rotulo": f"Erro no SQL: {plano}",
                "detalhe": f"{detalhe}\n\n{passo.saida}",
                "erro": True,
            }
        return {"rotulo": plano, "detalhe": f"{detalhe}\n\n{passo.saida}", "erro": False}
    if passo.nome == "responder":
        if passo.erro:
            return {
                "rotulo": "Verificação recusou a resposta",
                "detalhe": passo.saida,
                "erro": True,
            }
        return {"rotulo": "Resposta pronta", "detalhe": "", "erro": False}
    if passo.nome in ("listar_tabelas", "descrever_tabela"):
        alvo = args.get("tabela", "")
        return {
            "rotulo": f"Leu o esquema {alvo}".strip(),
            "detalhe": f"```\n{passo.saida[:1500]}\n```",
            "erro": passo.erro,
        }
    return {"rotulo": passo.nome, "detalhe": passo.saida, "erro": passo.erro}


def mensagem_da_resposta(r: RespostaAgente) -> dict[str, Any]:
    """Mensagem do assistente guardada no histórico da sessão."""
    tabela = None
    if r.resultado is not None:
        tabela = {
            "colunas": list(r.resultado.colunas),
            "linhas": [list(linha) for linha in r.resultado.linhas],
            "truncado": r.resultado.truncado,
        }
    return {
        "id": uuid.uuid4().hex,
        "papel": "assistant",
        "conteudo": r.resposta or "(sem resposta)",
        "sql": r.sql,
        "tabela": tabela,
        "encontrou_resposta": r.encontrou_resposta,
        "passos": [descrever_passo(p) for p in r.passos if p.nome != "mensagem"],
        "segundos": round(r.segundos, 1),
        "custo_usd": r.custo_usd,
        "tokens": r.tokens_entrada + r.tokens_saida,
        "modelo": r.modelo,
        "erros_sql": r.erros_sql,
        "interrompido": texto_interrupcao(r.interrompido),
    }


def resumo_custo(mensagem: dict[str, Any]) -> str:
    partes = [
        mensagem["modelo"],
        f"{mensagem['segundos']:.1f} s".replace(".", ","),
        f"{mensagem['tokens']} tokens",
        f"US$ {mensagem['custo_usd']:.4f}".replace(".", ","),
    ]
    if mensagem.get("erros_sql"):
        n = mensagem["erros_sql"]
        partes.append(f"{n} erro{'s' if n > 1 else ''} de SQL no caminho")
    return " · ".join(partes)
