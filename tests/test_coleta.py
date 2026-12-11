from datetime import UTC, datetime

import pytest
import requests

from clima_teresina import coleta

# Resposta real da API (2026-12-10), com campos opcionais acrescentados para o teste.
RESPOSTA = {
    "coord": {"lon": -42.8019, "lat": -5.0892},
    "weather": [{"id": 800, "main": "Clear", "description": "céu limpo", "icon": "01n"}],
    "base": "stations",
    "main": {
        "temp": 25.84,
        "feels_like": 26.71,
        "temp_min": 25.84,
        "temp_max": 25.84,
        "pressure": 1011,
        "humidity": 83,
    },
    "visibility": 10000,
    "wind": {"speed": 1.54, "deg": 90, "gust": 3.1},
    "rain": {"1h": 0.42},
    "clouds": {"all": 0},
    "dt": 1797_570_600,
    "sys": {"country": "BR", "sunrise": 1797_501_000, "sunset": 1797_546_000},
    "timezone": -10800,
    "id": 3386496,
    "name": "Teresina",
    "cod": 200,
}


class SessaoFalsa:
    def __init__(self, status=200, corpo=None, erro=None):
        self.status, self.corpo, self.erro = status, corpo or RESPOSTA, erro
        self.chamadas = []

    def get(self, url, params, timeout):
        self.chamadas.append((url, params, timeout))
        if self.erro:
            raise self.erro

        class Resposta:
            status_code = self.status
            text = '{"cod": 401, "message": "Invalid API key"}'

            def json(_):
                return self.corpo

        return Resposta()


class ConexaoFalsa:
    def __init__(self, rowcount=1):
        self.sql, self.rowcount = [], rowcount

    def execute(self, sql, params=None):
        self.sql.append((sql, params))

        class Cursor:
            rowcount = self.rowcount

        return Cursor()


def test_normalizar_resposta_completa():
    extraido = datetime(2026, 12, 10, 5, 11, tzinfo=UTC)
    linha = coleta.normalizar(RESPOSTA, extraido)
    assert set(linha) == set(coleta.COLUNAS)
    assert linha["id_cidade"] == 3386496
    assert linha["observado_em"] == datetime.fromtimestamp(1797_570_600, tz=UTC)
    assert linha["temperatura_c"] == 25.84
    assert linha["umidade_pct"] == 83
    assert linha["vento_rajada_ms"] == 3.1
    assert linha["chuva_1h_mm"] == 0.42
    assert linha["descricao"] == "céu limpo"
    assert linha["nascer_do_sol"].tzinfo is UTC
    assert linha["extraido_em"] == extraido
    assert linha["resposta"] is RESPOSTA


def test_normalizar_sem_campos_opcionais():
    minima = {"dt": 1797_570_600, "id": 3386496, "main": {"temp": 30}}
    linha = coleta.normalizar(minima, datetime.now(UTC))
    assert linha["cidade"] == "Teresina"
    assert linha["chuva_1h_mm"] == 0.0  # sem o bloco "rain" a API indica que não choveu
    assert linha["vento_rajada_ms"] is None
    assert linha["descricao"] is None


@pytest.mark.parametrize("campo", ["dt", "id", "main"])
def test_normalizar_rejeita_resposta_incompleta(campo):
    incompleta = {k: v for k, v in RESPOSTA.items() if k != campo}
    with pytest.raises(coleta.ErroColeta):
        coleta.normalizar(incompleta, datetime.now(UTC))


def test_buscar_usa_coordenadas_e_unidades_metricas():
    sessao = SessaoFalsa()
    assert coleta.buscar_clima_atual("chave", sessao) == RESPOSTA
    _, params, timeout = sessao.chamadas[0]
    assert params["lat"] == coleta.LATITUDE and params["lon"] == coleta.LONGITUDE
    assert params["units"] == "metric" and params["lang"] == "pt_br"
    assert timeout == coleta.TIMEOUT_SEGUNDOS


def test_erro_http_nao_vaza_a_chave():
    with pytest.raises(coleta.ErroColeta) as erro:
        coleta.buscar_clima_atual("segredo123", SessaoFalsa(status=401))
    assert "401" in str(erro.value)
    assert "segredo123" not in str(erro.value)


def test_erro_de_rede_nao_vaza_a_url_com_a_chave():
    falha = requests.ConnectionError("https://api...?appid=segredo123")
    with pytest.raises(coleta.ErroColeta) as erro:
        coleta.buscar_clima_atual("segredo123", SessaoFalsa(erro=falha))
    assert "segredo123" not in str(erro.value)
    assert erro.value.__cause__ is None


def test_gravar_e_idempotente_pela_chave():
    linha = coleta.normalizar(RESPOSTA, datetime.now(UTC))
    con = ConexaoFalsa(rowcount=1)
    assert coleta.gravar(con, linha) is True
    sql, valores = con.sql[0]
    assert "on conflict (id_cidade, observado_em) do nothing" in sql
    assert len(valores) == len(coleta.COLUNAS)
    assert sql.count("%s") == len(coleta.COLUNAS)
    assert coleta.gravar(ConexaoFalsa(rowcount=0), linha) is False


def test_carregar_env_nao_sobrescreve(tmp_path, monkeypatch):
    arquivo = tmp_path / ".env"
    arquivo.write_text("# comentário\nA_TESTE='um'\nB_TESTE=dois\nlixo\n", encoding="utf-8")
    monkeypatch.delenv("A_TESTE", raising=False)
    monkeypatch.setenv("B_TESTE", "já definida")
    coleta.carregar_env(arquivo)
    assert coleta.variavel("A_TESTE") == "um"
    assert coleta.variavel("B_TESTE") == "já definida"
    monkeypatch.delenv("A_TESTE")


def test_variavel_ausente(monkeypatch):
    monkeypatch.setenv("VAZIA_TESTE", "  ")
    with pytest.raises(coleta.ErroColeta):
        coleta.variavel("VAZIA_TESTE")


def test_erro_http_mascara_a_chave_ecoada_no_corpo():
    class Eco(SessaoFalsa):
        def get(self, url, params, timeout):
            r = super().get(url, params, timeout)
            r.text = f"chave {params['appid']} inválida"
            return r

    with pytest.raises(coleta.ErroColeta) as erro:
        coleta.buscar_clima_atual("segredo123", Eco(status=401))
    assert "segredo123" not in str(erro.value)
    assert "***" in str(erro.value)


def test_corpo_que_nao_e_json():
    class Quebrada(SessaoFalsa):
        def get(self, url, params, timeout):
            r = super().get(url, params, timeout)
            r.json = lambda: (_ for _ in ()).throw(ValueError("não é JSON"))
            return r

    with pytest.raises(coleta.ErroColeta):
        coleta.buscar_clima_atual("chave", Quebrada())


def test_copia_do_legado_preenche_obrigatorias():
    con = ConexaoFalsa(rowcount=4)

    class Existe:
        def fetchone(self):
            return (True,)

    chamadas = []

    def execute(sql, params=None):
        chamadas.append(sql)
        return Existe() if "to_regclass" in sql else ConexaoFalsa.execute(con, sql, params)

    con.execute = execute
    assert coleta.copiar_legado(con) == 4
    sql = chamadas[-1]
    assert "coalesce(extraido_em, observado_em)" in sql
    assert "coalesce(fonte, 'openweathermap/weather')" in sql
    assert "from public.clima_atual" in sql and "update" not in sql.lower()


class ConexaoGuarda:
    """Conexão falsa para `coletar`: responde à guarda da hora e às contagens."""

    def __init__(self, ja_coletou):
        self.ja_coletou, self.sql = ja_coletou, []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def commit(self):
        pass

    def transaction(self):
        return self

    def execute(self, sql, params=None):
        self.sql.append(sql)
        conexao = self

        class Cursor:
            rowcount = 1

            def fetchone(_):
                if "exists (select 1" in sql:
                    return (conexao.ja_coletou,)
                if "to_regclass" in sql:
                    return (False,)
                return (42,)

        return Cursor()


def test_guarda_da_hora_consulta_extraido_em():
    con = ConexaoGuarda(ja_coletou=True)
    assert coleta.ja_coletou_nesta_hora(con) is True
    assert "extraido_em >= date_trunc('hour', now())" in con.sql[0]
    assert coleta.ja_coletou_nesta_hora(ConexaoGuarda(ja_coletou=False)) is False


def test_coletar_pula_sem_chamar_a_api_se_a_hora_ja_tem_leitura(monkeypatch):
    import psycopg

    con = ConexaoGuarda(ja_coletou=True)
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: con)
    sessao = SessaoFalsa()
    resultado = coleta.coletar("postgresql://falso", "chave", sessao)
    assert resultado["pulada"] is True
    assert resultado["total"] == 42
    assert sessao.chamadas == []
    assert not any("insert into" in sql for sql in con.sql)


@pytest.mark.parametrize("ja_coletou,forcar", [(False, False), (True, True)])
def test_coletar_grava_quando_a_hora_esta_vazia_ou_forcado(monkeypatch, ja_coletou, forcar):
    import psycopg

    con = ConexaoGuarda(ja_coletou=ja_coletou)
    monkeypatch.setattr(psycopg, "connect", lambda *a, **k: con)
    sessao = SessaoFalsa()
    resultado = coleta.coletar("postgresql://falso", "chave", sessao, forcar=forcar)
    assert resultado["pulada"] is False
    assert resultado["nova"] is True
    assert len(sessao.chamadas) == 1
    assert any(sql.startswith(f"insert into {coleta.TABELA}") for sql in con.sql)
