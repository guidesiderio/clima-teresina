"""Leitura de arquivos remotos por requisições HTTP de intervalo (Range).

Os zips anuais do INMET têm de 50 a 120 MB e trazem todas as estações do país, mas só
interessa um arquivo de menos de 1 MB. O servidor aceita `Range: bytes=...`, então
`ArquivoHttp` se comporta como um arquivo binário com `seek`/`read` e baixa só os
trechos que o `zipfile` pede: o diretório central (no fim do zip) e o membro escolhido.
"""

from __future__ import annotations

import io
import logging
import time
from collections import OrderedDict

import requests

log = logging.getLogger(__name__)

USER_AGENT = "clima-teresina/0.1 (+https://github.com/guidesiderio/clima-teresina)"


class ErroRemoto(RuntimeError):
    """Falha ao ler um arquivo remoto depois de esgotar as tentativas."""


def nova_sessao() -> requests.Session:
    sessao = requests.Session()
    sessao.headers["User-Agent"] = USER_AGENT
    return sessao


class ArquivoHttp(io.RawIOBase):
    """Arquivo binário somente leitura servido por HTTP com suporte a Range.

    Lê em blocos de tamanho fixo e guarda os últimos blocos num cache LRU, de modo que
    as leituras pequenas e sequenciais do `zipfile` viram poucas requisições.
    """

    def __init__(
        self,
        url: str,
        sessao: requests.Session | None = None,
        *,
        tamanho_bloco: int = 512 * 1024,
        blocos_em_cache: int = 8,
        tentativas: int = 6,
        espera_inicial: float = 2.0,
        timeout: float = 60.0,
    ) -> None:
        super().__init__()
        self.url = url
        self.sessao = sessao or nova_sessao()
        self.tamanho_bloco = tamanho_bloco
        self.blocos_em_cache = blocos_em_cache
        self.tentativas = tentativas
        self.espera_inicial = espera_inicial
        self.timeout = timeout
        self._cache: OrderedDict[int, bytes] = OrderedDict()
        self._pos = 0
        self.requisicoes = 0
        self.bytes_baixados = 0

        resposta = self._com_tentativas(lambda: self.sessao.head(url, timeout=timeout, allow_redirects=True))
        if resposta.status_code == 404:
            raise FileNotFoundError(url)
        resposta.raise_for_status()
        if resposta.headers.get("Accept-Ranges", "").lower() != "bytes":
            raise ErroRemoto(f"O servidor não aceita Range em {url}")
        self.tamanho = int(resposta.headers["Content-Length"])
        self.etag = resposta.headers.get("ETag")
        self.ultima_modificacao = resposta.headers.get("Last-Modified")

    # --- interface de arquivo ------------------------------------------------------------

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self._pos

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_SET:
            nova = offset
        elif whence == io.SEEK_CUR:
            nova = self._pos + offset
        elif whence == io.SEEK_END:
            nova = self.tamanho + offset
        else:
            raise ValueError(f"whence inválido: {whence}")
        if nova < 0:
            raise ValueError("posição negativa")
        self._pos = nova
        return self._pos

    def readinto(self, destino) -> int:  # type: ignore[override]
        visao = memoryview(destino).cast("B")
        restante = min(len(visao), max(0, self.tamanho - self._pos))
        escrito = 0
        while restante > 0:
            indice, deslocamento = divmod(self._pos, self.tamanho_bloco)
            bloco = self._bloco(indice)
            pedaco = bloco[deslocamento : deslocamento + restante]
            if not pedaco:
                break
            visao[escrito : escrito + len(pedaco)] = pedaco
            escrito += len(pedaco)
            restante -= len(pedaco)
            self._pos += len(pedaco)
        return escrito

    # --- internos ------------------------------------------------------------------------

    def _bloco(self, indice: int) -> bytes:
        if indice in self._cache:
            self._cache.move_to_end(indice)
            return self._cache[indice]
        inicio = indice * self.tamanho_bloco
        fim = min(inicio + self.tamanho_bloco, self.tamanho) - 1
        dados = self._baixar_intervalo(inicio, fim)
        self._cache[indice] = dados
        if len(self._cache) > self.blocos_em_cache:
            self._cache.popitem(last=False)
        return dados

    def _baixar_intervalo(self, inicio: int, fim: int) -> bytes:
        esperado = fim - inicio + 1

        def pedir() -> requests.Response:
            resposta = self.sessao.get(
                self.url,
                headers={"Range": f"bytes={inicio}-{fim}"},
                timeout=self.timeout,
            )
            if resposta.status_code != 206:
                raise ErroRemoto(f"Esperava 206 e recebi {resposta.status_code} em {self.url}")
            if len(resposta.content) != esperado:
                raise requests.ConnectionError(
                    f"Intervalo incompleto: {len(resposta.content)} de {esperado} bytes"
                )
            return resposta

        resposta = self._com_tentativas(pedir)
        self.requisicoes += 1
        self.bytes_baixados += esperado
        return resposta.content

    def _com_tentativas(self, funcao):
        espera = self.espera_inicial
        for tentativa in range(1, self.tentativas + 1):
            try:
                return funcao()
            except (requests.ConnectionError, requests.Timeout) as erro:
                if tentativa == self.tentativas:
                    raise ErroRemoto(f"Falha após {tentativa} tentativas em {self.url}: {erro}") from erro
                log.warning("Tentativa %d falhou (%s); nova tentativa em %.0fs", tentativa, erro, espera)
                time.sleep(espera)
                espera *= 2
        raise AssertionError("inalcançável")
