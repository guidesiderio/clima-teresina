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

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


class SessaoFalsa:
    """Simula um servidor com suporte a Range sobre bytes em memória."""

    def __init__(self, dados: bytes, *, aceita_range: bool = True, falhas: int = 0, status_head: int = 200):
        self.dados = dados
        self.aceita_range = aceita_range
        self.falhas = falhas
        self.status_head = status_head
        self.gets = 0

    def head(self, url, timeout, allow_redirects):
        headers = {"Content-Length": str(len(self.dados))}
        if self.aceita_range:
            headers["Accept-Ranges"] = "bytes"
        return Resposta(self.status_head, headers=headers)

    def get(self, url, headers, timeout):
        self.gets += 1
        if self.falhas:
            self.falhas -= 1
            raise requests.ConnectionError("conexão caiu")
        inicio, fim = (int(x) for x in headers["Range"].removeprefix("bytes=").split("-"))
        return Resposta(206, self.dados[inicio : fim + 1])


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
