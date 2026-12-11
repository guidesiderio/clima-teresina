"""Agente texto → SQL sobre os dados do clima de Teresina.

O núcleo deste subpacote veio do antigo projeto pergunte-aos-dados e consulta duas fontes
com o mesmo esquema (`diario`, `mensal` e `anual`, mais `leituras` no Neon): o banco DuckDB
local em `data/processed/agente.duckdb` e o schema `clima_teresina` no Postgres do Neon.
"""

from clima_teresina.agente.agente import Agente, Passo, RespostaAgente, resposta_em_json
from clima_teresina.agente.executor import (
    ConsultaBloqueada,
    ErroSQL,
    Executor,
    ExecutorDuckDB,
    ResultadoSQL,
    TempoEsgotado,
)
from clima_teresina.agente.executor_postgres import ExecutorPostgres
from clima_teresina.agente.fontes import (
    BANCO_LOCAL,
    FONTE_PADRAO,
    FONTES,
    Fonte,
    criar_executor,
    obter_fonte,
    preparar_banco,
)
from clima_teresina.agente.llm import (
    MODELO_PADRAO,
    MODELOS_PERMITIDOS,
    ChamadaFerramenta,
    ClienteLLM,
    ClienteOpenAI,
    RespostaLLM,
    custo_usd,
)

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
