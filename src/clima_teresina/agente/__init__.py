"""Agente texto → SQL sobre os dados do clima de Teresina.

O núcleo deste subpacote veio do antigo projeto pergunte-aos-dados e consulta duas fontes
com o mesmo esquema (`diario`, `mensal` e `anual`, mais `leituras` no Neon): o banco DuckDB
local em `data/processed/agente.duckdb` e o schema `clima_teresina` no Postgres do Neon.
"""

from __future__ import annotations

from importlib import import_module
from typing import Any

_EXPORTS: dict[str, tuple[str, str]] = {
    "Agente": ("clima_teresina.agente.agente", "Agente"),
    "Passo": ("clima_teresina.agente.agente", "Passo"),
    "RespostaAgente": ("clima_teresina.agente.agente", "RespostaAgente"),
    "resposta_em_json": ("clima_teresina.agente.agente", "resposta_em_json"),
    "ConsultaBloqueada": ("clima_teresina.agente.executor", "ConsultaBloqueada"),
    "ErroSQL": ("clima_teresina.agente.executor", "ErroSQL"),
    "Executor": ("clima_teresina.agente.executor", "Executor"),
    "ExecutorDuckDB": ("clima_teresina.agente.executor", "ExecutorDuckDB"),
    "ResultadoSQL": ("clima_teresina.agente.executor", "ResultadoSQL"),
    "TempoEsgotado": ("clima_teresina.agente.executor", "TempoEsgotado"),
    "ExecutorPostgres": ("clima_teresina.agente.executor_postgres", "ExecutorPostgres"),
    "BANCO_LOCAL": ("clima_teresina.agente.fontes", "BANCO_LOCAL"),
    "FONTE_PADRAO": ("clima_teresina.agente.fontes", "FONTE_PADRAO"),
    "FONTES": ("clima_teresina.agente.fontes", "FONTES"),
    "Fonte": ("clima_teresina.agente.fontes", "Fonte"),
    "criar_executor": ("clima_teresina.agente.fontes", "criar_executor"),
    "obter_fonte": ("clima_teresina.agente.fontes", "obter_fonte"),
    "preparar_banco": ("clima_teresina.agente.fontes", "preparar_banco"),
    "MODELO_PADRAO": ("clima_teresina.agente.llm", "MODELO_PADRAO"),
    "MODELOS_PERMITIDOS": ("clima_teresina.agente.llm", "MODELOS_PERMITIDOS"),
    "ChamadaFerramenta": ("clima_teresina.agente.llm", "ChamadaFerramenta"),
    "ClienteLLM": ("clima_teresina.agente.llm", "ClienteLLM"),
    "ClienteOpenAI": ("clima_teresina.agente.llm", "ClienteOpenAI"),
    "RespostaLLM": ("clima_teresina.agente.llm", "RespostaLLM"),
    "custo_usd": ("clima_teresina.agente.llm", "custo_usd"),
}

__all__ = [
    "BANCO_LOCAL",
    "FONTES",
    "FONTE_PADRAO",
    "MODELOS_PERMITIDOS",
    "MODELO_PADRAO",
    "Agente",
    "ChamadaFerramenta",
    "ClienteLLM",
    "ClienteOpenAI",
    "ConsultaBloqueada",
    "ErroSQL",
    "Executor",
    "ExecutorDuckDB",
    "ExecutorPostgres",
    "Fonte",
    "Passo",
    "RespostaAgente",
    "RespostaLLM",
    "ResultadoSQL",
    "TempoEsgotado",
    "criar_executor",
    "custo_usd",
    "obter_fonte",
    "preparar_banco",
    "resposta_em_json",
]


def __getattr__(name: str) -> Any:
    if name in _EXPORTS:
        modulo, atributo = _EXPORTS[name]
        valor = getattr(import_module(modulo), atributo)
        globals()[name] = valor
        return valor
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
