"""Painel web da Arqvia Agentes, servido pelo próprio FastAPI.

Cliente só vê dados da empresa dele. Admin gerencia clientes e
limites; não há tela de leitura de conversas de cliente — acesso de
suporte exige registro em auditoria e mostra só contadores.
"""
import html
from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app import auth, clientes, conversa, crm, db

router = APIRouter(prefix="/painel", tags=["painel"])

CSS = """
*{box-sizing:border-box}body{margin:0;font-family:system-ui,sans-serif;
background:#f6f8f9;color:#102a33}header{background:#0b2e3d;color:#fff;
padding:14px 20px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
header b{font-size:18px}nav a{color:#bfe3ec;margin-right:14px}
main{max-width:980px;margin:24px auto;padding:0 16px}
.cartao{background:#fff;border:1px solid #d9e4e8;border-radius:12px;
padding:18px;margin-bottom:16px}.grade{display:grid;gap:16px;
grid-template-columns:repeat(auto-fit,minmax(200px,1fr))}
.numero{font-size:34px;font-weight:700;color:#0b7a75}
label{display:block;margin:10px 0 4px;font-weight:600}
input,select,textarea{width:100%;padding:10px;border:1px solid #b9ccd3;
border-radius:8px;font:inherit}button{background:#0b7a75;color:#fff;
border:0;border-radius:8px;padding:10px 18px;font:inherit;cursor:pointer;
margin-top:14px}button:focus-visible,a:focus-visible{outline:3px solid #f2b705}
table{width:100%;border-collapse:collapse}td,th{padding:8px;text-align:left;
border-bottom:1px solid #e3ecef}.msg{max-width:75%;padding:10px 14px;
border-radius:14px;margin:8px 0;background:#eef3f5}
.msg.assistente{background:#d8f0e8;margin-left:auto}.erro{color:#b00020}
"""

def _e(v) -> str:
    return html.escape(str(v if v is not None else ""))

def _pagina(titulo: str, corpo: str, usuario: dict | None = None) -> HTMLResponse:
    nav = ""
    if usuario:
        links = [("/painel", "Visão geral"), ("/painel/conversas", "Conversas"),
                 ("/painel/agenda", "Agenda"), ("/painel/configuracao", "Configuração")]
        if usuario["papel"] == "admin":
            links = [("/painel/admin", "Clientes")]
        nav = "<nav>" + "".join(
            f'<a href="{u}">{n}</a>' for u, n in links)
        nav += '<a href="/painel/sair">Sair</a></nav>'
    return HTMLResponse(
        f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{_e(titulo)} — Arqvia Agentes</title><style>{CSS}</style></head>"
        f"<body><header><b>Arqvia Agentes</b>{nav}</header>"
        f"<main><h1>{_e(titulo)}</h1>{corpo}</main></body></html>")

def _usuario(request: Request) -> dict | None:
    return auth.usuario_da_sessao(request.cookies.get(auth.COOKIE, ""))

def _exigir_cliente(request: Request):
    u = _usuario(request)
    if not u:
        return None, RedirectResponse("/painel/login", status_code=303)
    if u["papel"] == "admin":
        return None, RedirectResponse("/painel/admin", status_code=303)
    return u, None

def _exigir_admin(request: Request):
    u = _usuario(request)
    if not u:
        return None, RedirectResponse("/painel/login", status_code=303)
    if u["papel"] != "admin":
        return None, RedirectResponse("/painel", status_code=303)
    return u, None

async def _form(request: Request) -> dict:
    bruto = (await request.body()).decode("utf-8", "ignore")
    return {k: v[0] for k, v in parse_qs(bruto).items()}

@router.get("/login")
def login(erro: str = ""):
    aviso = '<p class="erro">Usuário ou senha inválidos.</p>' if erro else ""
    return _pagina("Entrar", f"""{aviso}<form method="post" action="/painel/login">
    <div class="cartao"><label for="usuario">Usuário</label>
    <input id="usuario" name="usuario" required autocomplete="username">
    <label for="senha">Senha</label>
    <input id="senha" name="senha" type="password" required
    autocomplete="current-password"><button type="submit">Entrar</button>
    </div></form>""")

@router.post("/login")
async def login_post(request: Request):
    dados = await _form(request)
    u = auth.autenticar(dados.get("usuario", ""), dados.get("senha", ""))
    if not u:
        return RedirectResponse("/painel/login?erro=1", status_code=303)
    destino = "/painel/admin" if u["papel"] == "admin" else "/painel"
    resp = RedirectResponse(destino, status_code=303)
    resp.set_cookie(auth.COOKIE, auth.criar_sessao(u["id"]),
                    httponly=True, samesite="lax")
    return resp

@router.get("/sair")
def sair(request: Request):
    auth.encerrar_sessao(request.cookies.get(auth.COOKIE, ""))
    resp = RedirectResponse("/painel/login", status_code=303)
    resp.delete_cookie(auth.COOKIE)
    return resp

def _contadores(cliente_id: int) -> dict:
    with db.conn() as c:
        def conta(sql):
            return c.execute(sql, (cliente_id,)).fetchone()[0]
        return {
            "conversas": conta("SELECT COUNT(DISTINCT telefone) FROM mensagens WHERE cliente_id = ?"),
            "mensagens": conta("SELECT COUNT(*) FROM mensagens WHERE cliente_id = ?"),
            "leads": conta("SELECT COUNT(*) FROM leads WHERE cliente_id = ?"),
            "agendamentos": conta("SELECT COUNT(*) FROM agendamentos WHERE cliente_id = ?"),
        }

@router.get("")
def visao_geral(request: Request):
    u, redir = _exigir_cliente(request)
    if redir:
        return redir
    cliente = clientes.obter(u["cliente_id"]) or {}
    n = _contadores(u["cliente_id"])
    uso = clientes.uso_do_mes(u["cliente_id"])
    corpo = f"""<p>{_e(cliente.get('empresa'))} — atendente
    {_e(cliente.get('nome_atendente'))}, agente
    {'ativo' if cliente.get('ativo') else 'inativo'}.</p>
    <div class="grade">
    <div class="cartao"><div class="numero">{n['conversas']}</div>Conversas</div>
    <div class="cartao"><div class="numero">{n['agendamentos']}</div>Agendamentos</div>
    <div class="cartao"><div class="numero">{n['leads']}</div>Leads</div>
    <div class="cartao"><div class="numero">{uso}</div>
    Mensagens no mês (limite {_e(cliente.get('limite_mensal'))})</div></div>"""
    return _pagina("Visão geral", corpo, u)

@router.get("/conversas")
def conversas(request: Request, telefone: str = ""):
    u, redir = _exigir_cliente(request)
    if redir:
        return redir
    cid = u["cliente_id"]
    contatos = conversa.listar_contatos(cliente_id=cid)
    linhas = "".join(
        f'<tr><td><a href="/painel/conversas?telefone={_e(c["telefone"])}">'
        f'{_e(c["nome"] or c["telefone"])}</a></td><td>{_e(c["telefone"])}</td>'
        f'<td>{_e(c["modo"])}</td></tr>' for c in contatos)
    corpo = (f'<div class="cartao"><table><tr><th>Contato</th><th>Telefone</th>'
             f"<th>Modo</th></tr>{linhas or '<tr><td>Sem conversas ainda.</td></tr>'}"
             "</table></div>")
    if telefone:
        msgs = conversa.historico(telefone, limite=100, cliente_id=cid)
        corpo += '<div class="cartao"><h2>Conversa</h2>' + "".join(
            f'<div class="msg {_e(m["papel"])}">{_e(m["texto"])}</div>'
            for m in msgs) + "</div>"
    leads = crm.listar_leads(cid)
    corpo += '<div class="cartao"><h2>Leads</h2><table>' + "".join(
        f"<tr><td>{_e(l.get('nome') or l['telefone'])}</td>"
        f"<td>{_e(l.get('objetivo'))}</td><td>{_e(l.get('status'))}</td></tr>"
        for l in leads) + "</table></div>"
    return _pagina("Conversas", corpo, u)

@router.get("/agenda")
def agenda(request: Request):
    u, redir = _exigir_cliente(request)
    if redir:
        return redir
    cid = u["cliente_id"]
    livres = "".join(f"<li>{_e(h)}</li>" for h in crm.consultar_horarios(cid))
    marcados = "".join(
        f"<tr><td>{_e(a['horario'])}</td><td>{_e(a['telefone'])}</td>"
        f"<td>{_e(a['status'])}</td></tr>" for a in crm.listar_agendamentos(cid))
    corpo = (f'<div class="cartao"><h2>Horários livres</h2><ul>{livres}</ul></div>'
             f'<div class="cartao"><h2>Agendamentos</h2><table>{marcados}'
             "</table></div>")
    return _pagina("Agenda", corpo, u)

@router.get("/configuracao")
def configuracao(request: Request):
    u, redir = _exigir_cliente(request)
    if redir:
        return redir
    c = clientes.obter(u["cliente_id"]) or {}
    corpo = f"""<form method="post" action="/painel/configuracao"><div class="cartao">
    <label for="empresa">Empresa</label>
    <input id="empresa" name="empresa" value="{_e(c.get('empresa'))}" required>
    <label for="nome_atendente">Nome da atendente</label>
    <input id="nome_atendente" name="nome_atendente" value="{_e(c.get('nome_atendente'))}">
    <label for="servicos">Serviços</label>
    <textarea id="servicos" name="servicos">{_e(c.get('servicos'))}</textarea>
    <label for="horarios">Horários (separados por vírgula)</label>
    <input id="horarios" name="horarios" value="{_e(c.get('horarios'))}">
    <label for="tom_voz">Tom de voz</label>
    <input id="tom_voz" name="tom_voz" value="{_e(c.get('tom_voz'))}">
    <label for="ativo">Agente</label>
    <select id="ativo" name="ativo">
    <option value="1" {'selected' if c.get('ativo') else ''}>Ativo</option>
    <option value="0" {'' if c.get('ativo') else 'selected'}>Inativo</option>
    </select><button type="submit">Salvar</button></div></form>"""
    return _pagina("Configuração do agente", corpo, u)

@router.post("/configuracao")
async def configuracao_post(request: Request):
    u, redir = _exigir_cliente(request)
    if redir:
        return redir
    d = await _form(request)
    clientes.atualizar(
        u["cliente_id"], empresa=d.get("empresa", ""),
        nome_atendente=d.get("nome_atendente", ""),
        servicos=d.get("servicos", ""), horarios=d.get("horarios", ""),
        tom_voz=d.get("tom_voz", ""), ativo=1 if d.get("ativo") == "1" else 0)
    return RedirectResponse("/painel/configuracao", status_code=303)

@router.get("/admin")
def admin(request: Request):
    u, redir = _exigir_admin(request)
    if redir:
        return redir
    linhas = ""
    for c in clientes.listar():
        uso = clientes.uso_do_mes(c["id"])
        linhas += f"""<tr><td>{_e(c['empresa'])}</td>
        <td>{'ativo' if c['ativo'] else 'inativo'}</td>
        <td>{uso} / {_e(c['limite_mensal'])}</td>
        <td><form method="post" action="/painel/admin/cliente/{c['id']}">
        <label>Limite <input name="limite_mensal" type="number" min="0"
        value="{_e(c['limite_mensal'])}"></label>
        <label>Ativo <select name="ativo">
        <option value="1" {'selected' if c['ativo'] else ''}>sim</option>
        <option value="0" {'' if c['ativo'] else 'selected'}>não</option>
        </select></label><button type="submit">Salvar</button></form>
        <form method="post" action="/painel/admin/suporte/{c['id']}">
        <button type="submit">Registrar acesso de suporte</button></form>
        </td></tr>"""
    corpo = f"""<div class="cartao"><table>
    <tr><th>Empresa</th><th>Status</th><th>Uso no mês</th><th>Ações</th></tr>
    {linhas}</table></div>
    <form method="post" action="/painel/admin/cliente"><div class="cartao">
    <h2>Novo cliente</h2>
    <label for="empresa">Empresa</label><input id="empresa" name="empresa" required>
    <label for="nome_atendente">Nome da atendente</label>
    <input id="nome_atendente" name="nome_atendente" value="Júlia">
    <label for="servicos">Serviços</label><textarea id="servicos" name="servicos"></textarea>
    <label for="horarios">Horários</label>
    <input id="horarios" name="horarios" value="seg 09:00, ter 10:00">
    <label for="phone_number_id">Phone number ID (Meta)</label>
    <input id="phone_number_id" name="phone_number_id">
    <label for="limite_mensal">Limite mensal</label>
    <input id="limite_mensal" name="limite_mensal" type="number" value="1000">
    <label for="usuario">Usuário do painel</label><input id="usuario" name="usuario">
    <label for="senha">Senha do painel</label>
    <input id="senha" name="senha" type="password">
    <button type="submit">Criar cliente</button></div></form>"""
    return _pagina("Clientes (admin)", corpo, u)

@router.post("/admin/cliente")
async def admin_criar(request: Request):
    u, redir = _exigir_admin(request)
    if redir:
        return redir
    d = await _form(request)
    novo = clientes.criar(
        d.get("empresa", ""), nome_atendente=d.get("nome_atendente", "Júlia"),
        servicos=d.get("servicos", ""), horarios=d.get("horarios", ""),
        phone_number_id=d.get("phone_number_id", ""),
        limite_mensal=int(d.get("limite_mensal") or 1000), ativo=1)
    if d.get("usuario") and d.get("senha"):
        auth.criar_usuario_cliente(novo["id"], d["usuario"], d["senha"])
    clientes.auditar(u["id"], novo["id"], "criar_cliente", novo["empresa"])
    return RedirectResponse("/painel/admin", status_code=303)

@router.post("/admin/cliente/{cliente_id}")
async def admin_atualizar(cliente_id: int, request: Request):
    u, redir = _exigir_admin(request)
    if redir:
        return redir
    d = await _form(request)
    clientes.atualizar(cliente_id,
                       limite_mensal=int(d.get("limite_mensal") or 0),
                       ativo=1 if d.get("ativo") == "1" else 0)
    clientes.auditar(u["id"], cliente_id, "atualizar_cliente",
                     f"limite={d.get('limite_mensal')} ativo={d.get('ativo')}")
    return RedirectResponse("/painel/admin", status_code=303)

@router.post("/admin/suporte/{cliente_id}")
def admin_suporte(cliente_id: int, request: Request):
    """Suporte: registra em auditoria e mostra só contadores."""
    u, redir = _exigir_admin(request)
    if redir:
        return redir
    clientes.auditar(u["id"], cliente_id, "acesso_suporte",
                     "contadores operacionais, sem leitura de conversas")
    cliente = clientes.obter(cliente_id) or {}
    n = _contadores(cliente_id)
    corpo = (f"<p>Suporte registrado em auditoria para "
             f"{_e(cliente.get('empresa'))}.</p><div class='cartao'>"
             f"Conversas: {n['conversas']} · Mensagens: {n['mensagens']} · "
             f"Leads: {n['leads']} · Agendamentos: {n['agendamentos']}</div>")
    return _pagina("Acesso de suporte", corpo, u)
