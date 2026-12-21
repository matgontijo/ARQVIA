import asyncio, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.environ.pop("MODEL_API_KEY", None)
import pytest
from fastapi.testclient import TestClient
from app import db, geracao, instagram, render
from app.main import app

@pytest.fixture()
def cliente_http(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "teste.db"))
    db.init_db()
    with db.conn() as c:
        c.execute("INSERT INTO clientes(nome,usuario,senha_hash,logo_texto,instagram_username,limite_geracoes_mes) VALUES(?,?,?,?,?,?)",
                  ("Outro Cliente", "outro", db.hash_senha("outro123"), "Outro", "outro", 1))
    return TestClient(app)

def logar(http, usuario, senha):
    r = http.post("/login", data={"usuario": usuario, "senha": senha}, follow_redirects=False)
    assert r.status_code == 303

def test_geracao_mock_estruturada():
    dados = asyncio.run(geracao.gerar_carrossel({"nome": "Clínica", "logo_texto": "Lumya"}, "vitamina D"))
    assert 5 <= len(dados["slides"]) <= 8
    assert dados["legenda"] and dados["hashtags"].startswith("#")

def test_fluxo_aprovacao_e_isolamento(cliente_http):
    logar(cliente_http, "admin", "admin123")
    r = cliente_http.post("/painel/gerar", data={"cliente_id": 1, "tema": "vitamina D"}, follow_redirects=False)
    assert r.status_code == 303
    pid = int(r.headers["location"].split("/")[-1])
    # admin não aprova pelo cliente
    r = cliente_http.post(f"/painel/post/{pid}/estado", data={"estado": "aguardando_aprovacao"}, follow_redirects=False)
    assert r.status_code == 303
    cliente_http.get("/sair")
    # outro cliente não vê o post
    logar(cliente_http, "outro", "outro123")
    assert cliente_http.get(f"/painel/post/{pid}").status_code == 404
    cliente_http.get("/sair")
    # cliente dono pede ajuste, depois aprova
    logar(cliente_http, "lumya", "lumya123")
    r = cliente_http.post(f"/painel/post/{pid}/estado",
                          data={"estado": "ajuste_pedido", "ajuste": "troca a capa"}, follow_redirects=False)
    assert r.status_code == 303
    cliente_http.get("/sair"); logar(cliente_http, "admin", "admin123")
    cliente_http.post(f"/painel/post/{pid}/estado", data={"estado": "aguardando_aprovacao"})
    cliente_http.get("/sair"); logar(cliente_http, "lumya", "lumya123")
    cliente_http.post(f"/painel/post/{pid}/estado", data={"estado": "aprovado"})
    with db.conn() as c:
        assert c.execute("SELECT estado FROM posts WHERE id=?", (pid,)).fetchone()[0] == "aprovado"

def test_limite_mensal(cliente_http):
    logar(cliente_http, "admin", "admin123")
    cliente_http.post("/painel/gerar", data={"cliente_id": 2, "tema": "tema um"})
    r = cliente_http.post("/painel/gerar", data={"cliente_id": 2, "tema": "tema dois"})
    assert "Limite mensal" in r.text

def test_modo_pacote_sem_token():
    cliente = {"usuario": "semtoken", "nome": "X", "logo_texto": "X", "instagram_username": "x",
               "cor_primaria": "#000", "cor_secundaria": "#111", "cor_fundo": "#fff", "fonte": "Arial"}
    post = {"tema": "tema", "slides_json": json.dumps([{"titulo": "Capa", "texto": "Oi"}]),
            "legenda": "legenda", "hashtags": "#a"}
    resultado = asyncio.run(instagram.publicar(cliente, post))
    assert resultado["modo"] == "pacote" and "1080" in resultado["slides_html"]

def test_publicacao_mock_sem_rede(monkeypatch):
    monkeypatch.setenv("IG_TOKEN_TESTE", "token-fake")
    monkeypatch.setenv("IG_USER_ID_TESTE", "123")
    chamadas = []
    class Resp:
        def __init__(self, dados): self._d = dados
        def raise_for_status(self): pass
        def json(self): return self._d
    class HttpFake:
        async def post(self, url, data=None):
            chamadas.append(url)
            return Resp({"id": f"id{len(chamadas)}"})
        async def get(self, url, params=None):
            return Resp({"status_code": "FINISHED"})
    cliente = {"usuario": "teste", "nome": "X", "logo_texto": "X", "instagram_username": "x"}
    post = {"tema": "t", "slides_json": "[]", "legenda": "l", "hashtags": "#a"}
    resultado = asyncio.run(instagram.publicar(cliente, post, ["https://exemplo/1.jpg", "https://exemplo/2.jpg"], http=HttpFake()))
    assert resultado["modo"] == "api"
    assert any(u.endswith("/media_publish") for u in chamadas)
    assert sum(u.endswith("/media") for u in chamadas) == 3  # 2 filhos + pai

def test_render_com_marca():
    cliente = {"nome": "Lumya", "logo_texto": "Lumya CLÍNICA", "instagram_username": "clinicalumya",
               "cor_primaria": "#7c4a2d", "cor_secundaria": "#c9a227", "cor_fundo": "#faf6ef", "fonte": "Georgia"}
    post = {"tema": "t", "slides_json": json.dumps([{"titulo": "Capa", "texto": "Texto"}])}
    pagina = render.slides_html(cliente, post)
    assert "Lumya CLÍNICA" in pagina and "1080px" in pagina and "1350px" in pagina
