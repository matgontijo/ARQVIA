"""Arqvia Conteúdo — Matheus como agência (modelo A): ele cria e revisa,
o cliente só aprova, o sistema publica pela API oficial do Instagram."""
import calendar as cal, html, json, os, secrets
from datetime import date
from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from . import db, geracao, instagram, render

app = FastAPI(title="Arqvia Conteúdo")
ESTADOS = ["rascunho", "aguardando_aprovacao", "aprovado", "agendado", "publicado", "ajuste_pedido"]
TRANSICOES = {"rascunho": {"aguardando_aprovacao"}, "aguardando_aprovacao": {"aprovado", "ajuste_pedido"},
              "ajuste_pedido": {"aguardando_aprovacao"}, "aprovado": {"agendado", "publicado"},
              "agendado": {"publicado"}, "publicado": set()}

@app.on_event("startup")
def _startup():
    db.init_db()

def sessao(request: Request):
    token = request.cookies.get("sessao", "")
    with db.conn() as c:
        row = c.execute("SELECT * FROM sessoes WHERE token=?", (token,)).fetchone()
    return dict(row) if row else None

def pode_ver(s, cliente_id):
    return s and (s["papel"] == "admin" or s["cliente_id"] == cliente_id)

def cliente_por_id(cid):
    with db.conn() as c:
        r = c.execute("SELECT * FROM clientes WHERE id=?", (cid,)).fetchone()
    return dict(r) if r else None

def post_por_id(pid):
    with db.conn() as c:
        r = c.execute("SELECT * FROM posts WHERE id=?", (pid,)).fetchone()
    return dict(r) if r else None

def mes_atual():
    return date.today().strftime("%Y-%m")

def uso_mes(cid):
    with db.conn() as c:
        r = c.execute("SELECT geracoes FROM uso WHERE cliente_id=? AND mes=?", (cid, mes_atual())).fetchone()
    return r["geracoes"] if r else 0

# ---------- páginas ----------
BASE_CSS = """*{box-sizing:border-box}body{font-family:Arial,sans-serif;background:#f7f7f5;color:#1c1c1a;margin:0}
header{background:#fff;border-bottom:1px solid #e5e2da;padding:14px 22px;display:flex;gap:18px;align-items:center}
header b{font-size:18px}header a{color:#7c4a2d;text-decoration:none}main{max-width:1080px;margin:24px auto;padding:0 18px}
.card{background:#fff;border:1px solid #e5e2da;border-radius:12px;padding:18px;margin-bottom:14px}
input,textarea,select{width:100%;padding:10px;border:1px solid #d8d3c8;border-radius:8px;margin:6px 0 12px}
button{background:#7c4a2d;color:#fff;border:0;padding:10px 18px;border-radius:8px;cursor:pointer}
button.sec{background:#fff;color:#7c4a2d;border:1px solid #7c4a2d}.estado{font-size:12px;background:#f1e9dc;padding:3px 9px;border-radius:99px}
.grade{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}
.mini{aspect-ratio:4/5;border-radius:10px;padding:14px;display:flex;flex-direction:column;justify-content:space-between}
table{width:100%;border-collapse:collapse}td,th{border-bottom:1px solid #eee;padding:8px;text-align:left}
.cal{display:grid;grid-template-columns:repeat(7,1fr);gap:6px}.dia{background:#fff;border:1px solid #e5e2da;border-radius:8px;min-height:86px;padding:8px;font-size:12px}
.fone{max-width:400px;margin:0 auto}"""

def pagina(titulo, corpo, s=None):
    nav = ""
    if s:
        nav = "<a href='/painel'>Hoje</a><a href='/painel/calendario'>Calendário</a>"
        if s["papel"] == "admin":
            nav += "<a href='/painel/admin'>Admin</a>"
        nav += "<a href='/sair'>Sair</a>"
    return HTMLResponse(f"<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'>"
                        f"<meta name='viewport' content='width=device-width,initial-scale=1'>"
                        f"<title>{titulo} — Arqvia Conteúdo</title><style>{BASE_CSS}</style></head>"
                        f"<body><header><b>Arqvia Conteúdo</b>{nav}</header><main>{corpo}</main></body></html>")

@app.get("/", response_class=HTMLResponse)
def raiz(request: Request):
    return RedirectResponse("/painel" if sessao(request) else "/login")

@app.get("/login", response_class=HTMLResponse)
def login_form():
    return pagina("Entrar", """<div class='card fone'><h2>Entrar</h2>
    <form method='post' action='/login'><label>Usuário<input name='usuario' required></label>
    <label>Senha<input name='senha' type='password' required></label>
    <button>Entrar</button></form></div>""")

@app.post("/login")
def login(usuario: str = Form(...), senha: str = Form(...)):
    papel, cid = None, None
    if usuario == "admin" and senha == os.getenv("ADMIN_SENHA", "admin123"):
        papel = "admin"
    else:
        with db.conn() as c:
            r = c.execute("SELECT * FROM clientes WHERE usuario=? AND ativo=1", (usuario,)).fetchone()
        if r and db.confere_senha(senha, r["senha_hash"]):
            papel, cid = "cliente", r["id"]
    if not papel:
        return pagina("Entrar", "<div class='card fone'>Usuário ou senha inválidos. <a href='/login'>Tentar de novo</a></div>")
    token = secrets.token_urlsafe(24)
    with db.conn() as c:
        c.execute("INSERT INTO sessoes VALUES(?,?,?)", (token, papel, cid))
    resp = RedirectResponse("/painel", status_code=303)
    resp.set_cookie("sessao", token, httponly=True)
    return resp

@app.get("/sair")
def sair(request: Request):
    with db.conn() as c:
        c.execute("DELETE FROM sessoes WHERE token=?", (request.cookies.get("sessao", ""),))
    resp = RedirectResponse("/login")
    resp.delete_cookie("sessao")
    return resp

def posts_visiveis(s):
    with db.conn() as c:
        if s["papel"] == "admin":
            rows = c.execute("SELECT p.*, cl.nome AS cliente_nome FROM posts p JOIN clientes cl ON cl.id=p.cliente_id ORDER BY p.id DESC").fetchall()
        else:
            rows = c.execute("SELECT p.*, cl.nome AS cliente_nome FROM posts p JOIN clientes cl ON cl.id=p.cliente_id WHERE p.cliente_id=? ORDER BY p.id DESC", (s["cliente_id"],)).fetchall()
    return [dict(r) for r in rows]

@app.get("/painel", response_class=HTMLResponse)
def painel(request: Request):
    s = sessao(request)
    if not s:
        return RedirectResponse("/login")
    novo = ""
    if s["papel"] == "admin":
        with db.conn() as c:
            clientes = c.execute("SELECT * FROM clientes WHERE ativo=1").fetchall()
        opcoes = "".join(f"<option value='{c['id']}'>{html.escape(c['nome'])}</option>" for c in clientes)
        novo = f"""<div class='card'><h3>Criar post no estúdio</h3>
        <form method='post' action='/painel/gerar'><label>Cliente<select name='cliente_id'>{opcoes}</select></label>
        <label>Tema<input name='tema' placeholder='Ex.: 3 sinais de deficiência de vitamina D' required></label>
        <button>Gerar carrossel</button></form></div>"""
    cards = ""
    for p in posts_visiveis(s):
        cards += f"""<div class='card'><b>{html.escape(p['tema'])}</b> — {html.escape(p['cliente_nome'])}
        <span class='estado'>{p['estado']}</span><br><br>
        <a href='/painel/post/{p['id']}'>Abrir no estúdio</a></div>"""
    return pagina("Hoje", novo + (cards or "<div class='card'>Nenhum post ainda.</div>"), s)

@app.post("/painel/gerar")
async def gerar(request: Request, cliente_id: int = Form(...), tema: str = Form(...)):
    s = sessao(request)
    if not s or s["papel"] != "admin":
        return JSONResponse({"erro": "sem permissão"}, 403)
    cliente = cliente_por_id(cliente_id)
    if not cliente:
        return JSONResponse({"erro": "cliente não encontrado"}, 404)
    if uso_mes(cliente_id) >= cliente["limite_geracoes_mes"]:
        return pagina("Limite", "<div class='card'>Limite mensal de gerações atingido para este cliente.</div>", s)
    dados = await geracao.gerar_carrossel(cliente, tema)
    with db.conn() as c:
        cur = c.execute("INSERT INTO posts(cliente_id,tema,slides_json,legenda,hashtags) VALUES(?,?,?,?,?)",
                        (cliente_id, tema, json.dumps(dados["slides"], ensure_ascii=False),
                         dados["legenda"], dados["hashtags"]))
        c.execute("INSERT INTO uso VALUES(?,?,1) ON CONFLICT(cliente_id,mes) DO UPDATE SET geracoes=geracoes+1",
                  (cliente_id, mes_atual()))
        pid = cur.lastrowid
    return RedirectResponse(f"/painel/post/{pid}", status_code=303)

@app.get("/painel/post/{pid}", response_class=HTMLResponse)
def ver_post(request: Request, pid: int):
    s, p = sessao(request), post_por_id(pid)
    if not p or not pode_ver(s, p["cliente_id"]):
        return JSONResponse({"erro": "não encontrado"}, 404)
    cliente = cliente_por_id(p["cliente_id"])
    slides = json.loads(p["slides_json"])
    minis = "".join(
        f"<div class='mini' style='background:{cliente['cor_fundo']};color:{cliente['cor_primaria']}'>"
        f"<small>{html.escape(cliente['logo_texto'])} · {i+1}/{len(slides)}</small>"
        f"<div><b>{html.escape(sl['titulo'])}</b><br><small>{html.escape(sl['texto'])}</small></div>"
        f"<small>@{html.escape(cliente['instagram_username'])}</small></div>"
        for i, sl in enumerate(slides))
    acoes = ""
    if s["papel"] == "admin" and p["estado"] in ("rascunho", "ajuste_pedido"):
        acoes += f"<form method='post' action='/painel/post/{pid}/estado'><input type='hidden' name='estado' value='aguardando_aprovacao'><button>Enviar para aprovação do cliente</button></form>"
    if s["papel"] == "cliente" and p["estado"] == "aguardando_aprovacao":
        acoes += f"""<form method='post' action='/painel/post/{pid}/estado'><input type='hidden' name='estado' value='aprovado'><button>Aprovar</button></form>
        <form method='post' action='/painel/post/{pid}/estado'><input type='hidden' name='estado' value='ajuste_pedido'>
        <label>O que ajustar?<input name='ajuste' placeholder='Ex.: troca a foto da capa'></label>
        <button class='sec'>Pedir ajuste</button></form>"""
    if s["papel"] == "admin" and p["estado"] == "aprovado":
        acoes += f"""<form method='post' action='/painel/post/{pid}/agendar'><label>Agendar para
        <input type='datetime-local' name='quando' required></label><button>Agendar</button></form>
        <form method='post' action='/painel/post/{pid}/publicar'><button>Publicar agora</button></form>"""
    ajuste = f"<p><b>Ajuste pedido:</b> {html.escape(p['ajuste_texto'])}</p>" if p["ajuste_texto"] else ""
    return pagina(p["tema"], f"""<div class='card'><h2>{html.escape(p['tema'])}</h2>
    <span class='estado'>{p['estado']}</span>{ajuste}<div class='grade'>{minis}</div>
    <h3>Legenda</h3><p>{html.escape(p['legenda'])}</p><p>{html.escape(p['hashtags'])}</p>
    <p><a href='/painel/post/{pid}/slides' target='_blank'>Abrir arte 1080x1350 para captura</a></p>{acoes}</div>""", s)

@app.post("/painel/post/{pid}/estado")
def mudar_estado(request: Request, pid: int, estado: str = Form(...), ajuste: str = Form("")):
    s, p = sessao(request), post_por_id(pid)
    if not p or not pode_ver(s, p["cliente_id"]):
        return JSONResponse({"erro": "não encontrado"}, 404)
    if estado not in TRANSICOES.get(p["estado"], set()):
        return JSONResponse({"erro": f"transição inválida: {p['estado']} -> {estado}"}, 400)
    if estado in ("aprovado", "ajuste_pedido") and s["papel"] != "cliente":
        return JSONResponse({"erro": "só o cliente aprova ou pede ajuste"}, 403)
    with db.conn() as c:
        c.execute("UPDATE posts SET estado=?, ajuste_texto=? WHERE id=?",
                  (estado, ajuste if estado == "ajuste_pedido" else p["ajuste_texto"], pid))
    return RedirectResponse(f"/painel/post/{pid}", status_code=303)

@app.post("/painel/post/{pid}/agendar")
def agendar(request: Request, pid: int, quando: str = Form(...)):
    s, p = sessao(request), post_por_id(pid)
    if not p or not s or s["papel"] != "admin":
        return JSONResponse({"erro": "sem permissão"}, 403)
    if "agendado" not in TRANSICOES.get(p["estado"], set()):
        return JSONResponse({"erro": "post precisa estar aprovado"}, 400)
    with db.conn() as c:
        c.execute("UPDATE posts SET estado='agendado', agendado_para=? WHERE id=?", (quando, pid))
    return RedirectResponse(f"/painel/post/{pid}", status_code=303)

@app.post("/painel/post/{pid}/publicar")
async def publicar(request: Request, pid: int):
    s, p = sessao(request), post_por_id(pid)
    if not p or not s or s["papel"] != "admin":
        return JSONResponse({"erro": "sem permissão"}, 403)
    if "publicado" not in TRANSICOES.get(p["estado"], set()):
        return JSONResponse({"erro": "post precisa estar aprovado ou agendado"}, 400)
    cliente = cliente_por_id(p["cliente_id"])
    resultado = await instagram.publicar(cliente, p)  # sem token/URLs públicas = modo pacote
    with db.conn() as c:
        c.execute("UPDATE posts SET estado='publicado', publicado_em=datetime('now','localtime') WHERE id=?", (pid,))
    if resultado["modo"] == "pacote":
        return pagina("Pacote pronto", f"""<div class='card'><h3>Modo pacote</h3>
        <p>{html.escape(resultado['instrucao'])}</p><h4>Legenda</h4>
        <textarea rows='6'>{html.escape(resultado['legenda'])}</textarea>
        <p><a href='/painel/post/{pid}/slides' target='_blank'>Abrir slides 1080x1350</a></p></div>""", s)
    return RedirectResponse(f"/painel/post/{pid}", status_code=303)

@app.get("/painel/post/{pid}/slides", response_class=HTMLResponse)
def slides(request: Request, pid: int):
    s, p = sessao(request), post_por_id(pid)
    if not p or not pode_ver(s, p["cliente_id"]):
        return JSONResponse({"erro": "não encontrado"}, 404)
    return HTMLResponse(render.slides_html(cliente_por_id(p["cliente_id"]), p))

@app.get("/painel/calendario", response_class=HTMLResponse)
def calendario(request: Request):
    s = sessao(request)
    if not s:
        return RedirectResponse("/login")
    hoje = date.today()
    por_dia = {}
    for p in posts_visiveis(s):
        quando = p["agendado_para"] or p["publicado_em"] or p["criado_em"]
        if quando and quando[:7] == hoje.strftime("%Y-%m"):
            por_dia.setdefault(int(quando[8:10]), []).append(p)
    dias = ""
    for d in range(1, cal.monthrange(hoje.year, hoje.month)[1] + 1):
        itens = "".join(f"<div>{html.escape(p['tema'][:40])} <span class='estado'>{p['estado']}</span></div>"
                        for p in por_dia.get(d, []))
        dias += f"<div class='dia'><b>{d}</b>{itens}</div>"
    return pagina("Calendário", f"<h2>Calendário editorial — {hoje.strftime('%m/%Y')}</h2><div class='cal'>{dias}</div>", s)

@app.get("/painel/admin", response_class=HTMLResponse)
def admin(request: Request):
    s = sessao(request)
    if not s or s["papel"] != "admin":
        return JSONResponse({"erro": "sem permissão"}, 403)
    with db.conn() as c:
        clientes = [dict(r) for r in c.execute("SELECT * FROM clientes ORDER BY nome").fetchall()]
    linhas = "".join(
        f"<tr><td>{html.escape(c['nome'])}</td><td>@{html.escape(c['instagram_username'])}</td>"
        f"<td>{uso_mes(c['id'])}/{c['limite_geracoes_mes']} gerações no mês</td>"
        f"<td>{'ativo' if c['ativo'] else 'inativo'}</td></tr>" for c in clientes)
    return pagina("Admin", f"""<div class='card'><h3>Clientes e custo</h3>
    <table><tr><th>Cliente</th><th>Instagram</th><th>Uso</th><th>Status</th></tr>{linhas}</table>
    <p>Publicação na API oficial custa R$ 0. O custo é a geração de texto, controlada pelo limite.</p></div>
    <div class='card'><h3>Novo cliente</h3><form method='post' action='/painel/admin/cliente'>
    <label>Nome<input name='nome' required></label><label>Usuário de login<input name='usuario' required></label>
    <label>Senha inicial<input name='senha' required></label>
    <label>Instagram (sem @)<input name='instagram_username'></label>
    <label>Serviços<textarea name='servicos'></textarea></label>
    <label>Cor primária<input name='cor_primaria' value='#7c4a2d'></label>
    <label>Limite de gerações/mês<input name='limite' type='number' value='40'></label>
    <button>Cadastrar cliente</button></form></div>""", s)

@app.post("/painel/admin/cliente")
def novo_cliente(request: Request, nome: str = Form(...), usuario: str = Form(...), senha: str = Form(...),
                 instagram_username: str = Form(""), servicos: str = Form(""),
                 cor_primaria: str = Form("#7c4a2d"), limite: int = Form(40)):
    s = sessao(request)
    if not s or s["papel"] != "admin":
        return JSONResponse({"erro": "sem permissão"}, 403)
    with db.conn() as c:
        c.execute("INSERT INTO clientes(nome,usuario,senha_hash,instagram_username,servicos,cor_primaria,logo_texto,limite_geracoes_mes) VALUES(?,?,?,?,?,?,?,?)",
                  (nome, usuario, db.hash_senha(senha), instagram_username, servicos, cor_primaria, nome, limite))
    return RedirectResponse("/painel/admin", status_code=303)
