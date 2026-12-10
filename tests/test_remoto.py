import io
import zipfile

import pytest
import requests

from clima_teresina.remoto import ArquivoHttp, ErroRemoto


class Resposta:
    def __init__(self, status: int, content: bytes = b"", headers: dict | None = None):
        self.status_code = status
        self.content = content
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


class SessaoFalsa:
    """Simula um servidor com suporte a Range sobre bytes em memória.

    `roteiro` é uma lista de falhas aplicadas, em ordem, aos próximos GETs: uma exceção é
    levantada, um inteiro vira o status da resposta e "curto" devolve o corpo pela metade.
    """

    def __init__(self, dados: bytes, *, aceita_range=True, falhas=0, status_head=200, roteiro=None):
        self.dados = dados
        self.aceita_range = aceita_range
        self.roteiro = list(roteiro or []) + [requests.ConnectionError("conexão caiu")] * falhas
        self.status_head = status_head
        self.gets = 0
        self.etag = '"v1"'

    def head(self, url, timeout, allow_redirects):
        headers = {"Content-Length": str(len(self.dados)), "ETag": self.etag}
        if self.aceita_range:
            headers["Accept-Ranges"] = "bytes"
        return Resposta(self.status_head, headers=headers)

    def get(self, url, headers, timeout, stream=False):
        self.gets += 1
        inicio, fim = (int(x) for x in headers["Range"].removeprefix("bytes=").split("-"))
        corpo = self.dados[inicio : fim + 1]
        if self.roteiro:
            falha = self.roteiro.pop(0)
            if isinstance(falha, Exception):
                raise falha
            if falha == "curto":
                corpo = corpo[: len(corpo) // 2]
            else:
                return Resposta(falha, self.dados)
        if headers.get("If-Range") not in (None, self.etag):
            return Resposta(200, self.dados)
        return Resposta(206, corpo, {"Content-Range": f"bytes {inicio}-{fim}/{len(self.dados)}"})


def test_leitura_com_seek():
    dados = bytes(range(256)) * 100
    arquivo = ArquivoHttp("http://x/a.bin", SessaoFalsa(dados), tamanho_bloco=1000)
    assert arquivo.tamanho == len(dados)
    arquivo.seek(1500)
    assert arquivo.read(10) == dados[1500:1510]
    arquivo.seek(-5, io.SEEK_END)
    assert arquivo.read() == dados[-5:]
    arquivo.seek(0)
    assert arquivo.read() == dados


def test_cache_evita_requisicoes_repetidas():
    sessao = SessaoFalsa(b"x" * 5000)
    arquivo = ArquivoHttp("http://x/a.bin", sessao, tamanho_bloco=1000)
    for _ in range(3):
        arquivo.seek(100)
        arquivo.read(50)
    assert sessao.gets == 1


def test_zip_remoto_baixa_so_o_necessario():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as z:
        z.writestr("grande.bin", b"\0" * 200_000)
        z.writestr("teresina.csv", b"dado;importante")
    sessao = SessaoFalsa(buffer.getvalue())
    arquivo = ArquivoHttp("http://x/2023.zip", sessao, tamanho_bloco=4096)
    with zipfile.ZipFile(arquivo) as z:
        assert z.read("teresina.csv") == b"dado;importante"
    assert arquivo.bytes_baixados < 20_000


def test_tenta_de_novo_quando_a_conexao_cai():
    sessao = SessaoFalsa(b"abc" * 10, falhas=2)
    arquivo = ArquivoHttp("http://x/a.bin", sessao, espera_inicial=0)
    assert arquivo.read(3) == b"abc"


def test_desiste_depois_das_tentativas():
    sessao = SessaoFalsa(b"abc", falhas=10)
    arquivo = ArquivoHttp("http://x/a.bin", sessao, espera_inicial=0, tentativas=3)
    with pytest.raises(ErroRemoto):
        arquivo.read(1)


def test_404_vira_file_not_found():
    with pytest.raises(FileNotFoundError):
        ArquivoHttp("http://x/2099.zip", SessaoFalsa(b"", status_head=404))


def test_servidor_sem_range():
    with pytest.raises(ErroRemoto):
        ArquivoHttp("http://x/a.zip", SessaoFalsa(b"abc", aceita_range=False))


@pytest.mark.parametrize(
    "falha",
    [503, 429, "curto", requests.exceptions.ChunkedEncodingError("corpo cortado"), requests.Timeout()],
)
def test_falhas_transitorias_sao_repetidas(falha):
    sessao = SessaoFalsa(b"abcdef" * 10, roteiro=[falha])
    arquivo = ArquivoHttp("http://x/a.bin", sessao, espera_inicial=0)
    assert arquivo.read(6) == b"abcdef"
    assert sessao.gets == 2


def test_resposta_200_no_lugar_de_206_nao_e_aceita():
    sessao = SessaoFalsa(b"abc" * 10, roteiro=[200])
    arquivo = ArquivoHttp("http://x/a.bin", sessao, espera_inicial=0)
    with pytest.raises(ErroRemoto, match="206"):
        arquivo.read(3)


def test_arquivo_que_mudou_durante_a_leitura():
    sessao = SessaoFalsa(b"abc" * 10)
    arquivo = ArquivoHttp("http://x/a.bin", sessao, espera_inicial=0)
    sessao.etag = '"v2"'  # o INMET republicou o zip
    with pytest.raises(ErroRemoto):
        arquivo.read(3)


def test_erro_403_no_head_nao_e_repetido():
    with pytest.raises(requests.HTTPError):
        ArquivoHttp("http://x/a.zip", SessaoFalsa(b"abc", status_head=403), espera_inicial=0)
