"""Download idempotente dos CSVs horários de Teresina nos zips anuais do INMET.

Cada ano do portal (https://portal.inmet.gov.br/dadoshistoricos) é um zip com todas as
estações automáticas do país. Só o arquivo da estação A312 (Teresina) interessa, então o
zip é aberto remotamente por `ArquivoHttp` e só esse membro é baixado.

A idempotência usa o CRC-32 que o próprio zip guarda no diretório central: se o arquivo
local já tem o mesmo CRC, nada é baixado. Quando o INMET republica um ano (o ano corrente
muda todo mês), o CRC muda e o arquivo é substituído.
"""

from __future__ import annotations

import json
import logging
import os
import zipfile
import zlib
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import BinaryIO

from clima_teresina.remoto import ArquivoHttp, nova_sessao

log = logging.getLogger(__name__)

URL_ANO = "https://portal.inmet.gov.br/uploads/dadoshistoricos/{ano}.zip"
CODIGO_ESTACAO = "A312"
PRIMEIRO_ANO = 2004  # a A312 foi fundada em 2004-11-24


@dataclass
class ResultadoDownload:
    ano: int
    situacao: str  # "baixado", "atualizado", "inalterado" ou "ausente"
    arquivo: str | None = None
    membro: str | None = None
    crc32: int | None = None
    tamanho: int | None = None


def localizar_membro(zip_: zipfile.ZipFile, codigo: str = CODIGO_ESTACAO) -> zipfile.ZipInfo | None:
    """Acha o CSV da estação pelo código no nome (ex.: INMET_NE_PI_A312_TERESINA_...)."""
    marcador = f"_{codigo.upper()}_"
    candidatos = [
        info
        for info in zip_.infolist()
        if not info.is_dir()
        and marcador in Path(info.filename).name.upper()
        and info.filename.upper().endswith(".CSV")
    ]
    if len(candidatos) > 1:
        log.warning("Mais de um arquivo para %s: %s", codigo, [c.filename for c in candidatos])
    return candidatos[0] if candidatos else None


def crc32_arquivo(caminho: Path) -> int:
    crc = 0
    with caminho.open("rb") as f:
        while bloco := f.read(1 << 16):
            crc = zlib.crc32(bloco, crc)
    return crc


def _gravar_atomico(caminho: Path, dados: bytes) -> None:
    temporario = caminho.with_suffix(caminho.suffix + ".tmp")
    temporario.write_bytes(dados)
    os.replace(temporario, caminho)


def baixar_ano(
    ano: int,
    pasta: Path,
    abrir: Callable[[str], BinaryIO] | None = None,
    codigo: str = CODIGO_ESTACAO,
) -> ResultadoDownload:
    """Garante que `pasta/<ano>.csv` seja o CSV atual do INMET para a estação.

    `abrir` recebe a URL e devolve um arquivo binário com `seek` (por padrão, `ArquivoHttp`);
    os testes passam um zip local.
    """
    pasta.mkdir(parents=True, exist_ok=True)
    url = URL_ANO.format(ano=ano)
    if abrir is None:
        sessao = nova_sessao()

        def abrir(u: str) -> BinaryIO:
            return ArquivoHttp(u, sessao)  # type: ignore[return-value]

    try:
        remoto = abrir(url)
    except FileNotFoundError:
        log.info("%d: o INMET ainda não publicou este ano", ano)
        return ResultadoDownload(ano, "ausente")

    with zipfile.ZipFile(remoto) as zip_:
        info = localizar_membro(zip_, codigo)
        if info is None:
            log.info("%d: zip sem arquivo da estação %s", ano, codigo)
            return ResultadoDownload(ano, "ausente")

        destino = pasta / f"{ano}.csv"
        existe = destino.exists()
        if existe and crc32_arquivo(destino) == info.CRC:
            situacao = "inalterado"
        else:
            dados = zip_.read(info)  # o zipfile confere o CRC na leitura
            _gravar_atomico(destino, dados)
            situacao = "atualizado" if existe else "baixado"

    resultado = ResultadoDownload(ano, situacao, destino.name, info.filename, info.CRC, info.file_size)
    log.info("%d: %s (%s)", ano, situacao, info.filename)
    return resultado


def anos_disponiveis(hoje: datetime | None = None) -> list[int]:
    hoje = hoje or datetime.now(UTC)
    return list(range(PRIMEIRO_ANO, hoje.year + 1))


def baixar_todos(
    pasta: Path,
    anos: Iterable[int] | None = None,
    abrir: Callable[[str], BinaryIO] | None = None,
) -> list[ResultadoDownload]:
    """Baixa os anos pedidos e grava `manifesto.json` com a origem de cada arquivo."""
    resultados = [baixar_ano(ano, pasta, abrir) for ano in (anos or anos_disponiveis())]
    manifesto_caminho = pasta / "manifesto.json"
    manifesto: dict[str, dict] = {}
    if manifesto_caminho.exists():
        manifesto = json.loads(manifesto_caminho.read_text(encoding="utf-8"))
    agora = datetime.now(UTC).isoformat(timespec="seconds")
    for r in resultados:
        if r.situacao == "ausente":
            continue
        entrada = asdict(r) | {"url": URL_ANO.format(ano=r.ano)}
        anterior = manifesto.get(str(r.ano), {})
        entrada["conferido_em"] = agora
        entrada["baixado_em"] = anterior.get("baixado_em") if r.situacao == "inalterado" else agora
        manifesto[str(r.ano)] = entrada
    manifesto_caminho.write_text(
        json.dumps(dict(sorted(manifesto.items())), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return resultados
