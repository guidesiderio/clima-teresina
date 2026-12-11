from __future__ import annotations

import shutil
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fixtures() -> Path:
    return FIXTURES


@pytest.fixture(scope="session")
def banco_agente_mini(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Banco `agente.duckdb` pequeno montado a partir das fixtures reais do INMET."""
    from clima_teresina.agente.fontes import preparar_banco
    from clima_teresina.processar import processar

    base = tmp_path_factory.mktemp("agente")
    pasta_csv = base / "csv"
    pasta_csv.mkdir()
    for origem in sorted(FIXTURES.glob("inmet_*_trecho.csv")):
        shutil.copy(origem, pasta_csv / origem.name)
    pasta_horario = base / "horario"
    processar(pasta_csv, pasta_horario)
    destino = base / "agente.duckdb"
    preparar_banco(pasta_horario, destino)
    return destino
