"""Camada fina sobre o modelo de linguagem, para poder trocar o real por um simulado nos testes.

Usa a Responses API da OpenAI com ferramentas (function calling). O histórico fica no servidor
e cada passo continua do anterior com `previous_response_id`.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Protocol

# Preço em dólares por milhão de tokens (entrada, leitura de cache, escrita de cache, saída).
# Fonte: páginas dos modelos em developers.openai.com/api/docs/models (conferido em 2026-12-12).
PRECOS_USD_POR_MILHAO: dict[str, tuple[float, float, float, float]] = {
    "gpt-6.1-terra": (1.00, 0.05, 1.25, 5.00),
    "gpt-6-luna": (0.10, 0.01, 0.125, 0.50),
}
MODELOS_PERMITIDOS: tuple[str, ...] = tuple(PRECOS_USD_POR_MILHAO)
MODELO_PADRAO = "gpt-6.1-terra"
MAX_TOKENS_SAIDA_PADRAO = 2500


@dataclass
class ChamadaFerramenta:
    nome: str
    argumentos: dict[str, Any]
    call_id: str


@dataclass
class RespostaLLM:
    id: str
    chamadas: list[ChamadaFerramenta] = field(default_factory=list)
    texto: str = ""
    tokens_entrada: int = 0
    tokens_entrada_cache: int = 0
    tokens_entrada_escrita_cache: int = 0
    tokens_saida: int = 0


class ClienteLLM(Protocol):
    modelo: str

    def responder(
        self,
        instrucoes: str,
        entrada: list[dict[str, Any]],
        ferramentas: list[dict[str, Any]],
        anterior: str | None = None,
    ) -> RespostaLLM: ...


ARGUMENTOS_INVALIDOS = "_argumentos_invalidos"


def ler_argumentos(texto: str | None) -> dict[str, Any]:
    """JSON dos argumentos de uma chamada; se vier cortado ou malformado, marca em vez de falhar.

    Falhar aqui perderia a contagem de tokens de uma chamada que já foi cobrada.
    """
    try:
        argumentos = json.loads(texto or "{}")
    except json.JSONDecodeError:
        return {ARGUMENTOS_INVALIDOS: True}
    return argumentos if isinstance(argumentos, dict) else {ARGUMENTOS_INVALIDOS: True}


def custo_usd(
    modelo: str,
    entrada: int,
    entrada_cache: int,
    saida: int,
    escrita_cache: int = 0,
) -> float:
    preco = PRECOS_USD_POR_MILHAO.get(modelo)
    if preco is None:
        return 0.0
    sem_cache = max(entrada - entrada_cache - escrita_cache, 0)
    return (
        sem_cache * preco[0] + entrada_cache * preco[1] + escrita_cache * preco[2] + saida * preco[3]
    ) / 1_000_000


class ClienteOpenAI:
    """Cliente real. Lê `OPENAI_API_KEY` do ambiente (ou do `.env`)."""

    def __init__(
        self,
        modelo: str = MODELO_PADRAO,
        esforco: str = "low",
        max_tokens_saida: int = MAX_TOKENS_SAIDA_PADRAO,
        timeout_s: float = 60.0,
    ) -> None:
        if modelo not in MODELOS_PERMITIDOS:
            raise ValueError(f"Modelo não permitido: {modelo!r}. Use {MODELOS_PERMITIDOS}.")
        from openai import OpenAI

        from clima_teresina import coleta

        coleta.carregar_env()
        if not (os.environ.get("OPENAI_API_KEY") or "").strip():
            raise RuntimeError("OPENAI_API_KEY não definida (coloque no .env).")
        self.modelo = modelo
        self.esforco = esforco
        self.max_tokens_saida = max_tokens_saida
        self._cliente = OpenAI(timeout=timeout_s, max_retries=2)

    def responder(
        self,
        instrucoes: str,
        entrada: list[dict[str, Any]],
        ferramentas: list[dict[str, Any]],
        anterior: str | None = None,
    ) -> RespostaLLM:
        parametros: dict[str, Any] = {
            "model": self.modelo,
            "instructions": instrucoes,
            "input": entrada,
            "tools": ferramentas,
            "max_output_tokens": self.max_tokens_saida,
            "reasoning": {"effort": self.esforco},
        }
        if anterior:
            parametros["previous_response_id"] = anterior
        resposta = self._cliente.responses.create(**parametros)
        chamadas = [
            ChamadaFerramenta(nome=item.name, argumentos=ler_argumentos(item.arguments), call_id=item.call_id)
            for item in resposta.output
            if item.type == "function_call"
        ]
        uso = resposta.usage
        detalhes = getattr(uso, "input_tokens_details", None) if uso else None
        return RespostaLLM(
            id=resposta.id,
            chamadas=chamadas,
            texto=resposta.output_text or "",
            tokens_entrada=uso.input_tokens if uso else 0,
            tokens_entrada_cache=(getattr(detalhes, "cached_tokens", 0) or 0) if detalhes else 0,
            tokens_entrada_escrita_cache=(getattr(detalhes, "cache_write_tokens", 0) or 0) if detalhes else 0,
            tokens_saida=uso.output_tokens if uso else 0,
        )
