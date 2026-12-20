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
:root{--fundo:#f4f6f8;--superficie:#fff;--borda:#e4e8ec;--texto:#0f1f26;
--suave:#5b6b73;--marca:#0b7a75;--marca-escura:#085e5a;--marca-clara:#e3f3f1;
--tinta:#0b2e3d;--alerta:#b45309;--alerta-clara:#fdf1e2;--erro:#b42318;
--erro-clara:#fdecea;--raio:14px;--sombra:0 1px 2px rgba(16,40,50,.04),
0 4px 16px rgba(16,40,50,.06)}
*{box-sizing:border-box}html{-webkit-text-size-adjust:100%}
body{margin:0;font-family:Inter,"Segoe UI",system-ui,-apple-system,sans-serif;
background:var(--fundo);color:var(--texto);font-size:15px;line-height:1.5;
-webkit-font-smoothing:antialiased}
a{color:var(--marca);text-decoration:none}a:hover{text-decoration:underline}
:focus-visible{outline:3px solid #f2b705;outline-offset:2px;border-radius:6px}
h1,h2,h3{margin:0;letter-spacing:-.01em}h2{font-size:16px;font-weight:650}

/* topo */
.topo{background:var(--superficie);border-bottom:1px solid var(--borda);
position:sticky;top:0;z-index:5}
.topo-dentro{max-width:1120px;margin:0 auto;padding:0 20px;height:62px;
display:flex;align-items:center;gap:28px}
.marca{display:flex;align-items:center;gap:10px;font-weight:700;
color:var(--tinta);font-size:16px;white-space:nowrap}
.marca:hover{text-decoration:none}
.selo{width:32px;height:32px;border-radius:9px;display:grid;place-items:center;
color:#fff;font-weight:800;font-size:15px;
background:linear-gradient(135deg,#0b7a75,#0b2e3d)}
.marca small{font-weight:500;color:var(--suave)}
.navegacao{display:flex;gap:4px;flex:1;overflow-x:auto}
.navegacao a{color:var(--suave);padding:8px 12px;border-radius:9px;
font-weight:550;white-space:nowrap}
.navegacao a:hover{background:var(--fundo);color:var(--texto);text-decoration:none}
.navegacao a.ativo{background:var(--marca-clara);color:var(--marca-escura)}
.sair{color:var(--suave);font-weight:550;white-space:nowrap}

/* conteúdo */
main{max-width:1120px;margin:0 auto;padding:32px 20px 64px}
.cabeca{display:flex;align-items:flex-end;justify-content:space-between;
gap:16px;margin-bottom:24px;flex-wrap:wrap}
.cabeca h1{font-size:26px;font-weight:700}
.sub{color:var(--suave);margin:4px 0 0}
.cartao{background:var(--superficie);border:1px solid var(--borda);
border-radius:var(--raio);padding:20px;box-shadow:var(--sombra);
margin-bottom:20px}
.cartao>h2{margin-bottom:14px}
.cartao-topo{display:flex;justify-content:space-between;align-items:center;
gap:12px;margin-bottom:14px}.cartao-topo h2{margin:0}
.grade{display:grid;gap:16px;
grid-template-columns:repeat(auto-fit,minmax(170px,1fr));margin-bottom:20px}
.grade .cartao{margin:0}
.rotulo{color:var(--suave);font-size:13px;font-weight:550}
.numero{font-size:34px;font-weight:750;letter-spacing:-.02em;margin-top:6px;
color:var(--tinta)}
.dica{color:var(--suave);font-size:13px;margin-top:4px}
.barra{height:8px;background:#edf1f3;border-radius:99px;overflow:hidden;
margin-top:12px}.barra span{display:block;height:100%;
background:var(--marca);border-radius:99px}
.barra.cheia span{background:var(--alerta)}
.vazio{color:var(--suave);text-align:center;padding:28px 12px}

/* selos de status */
.etiqueta{display:inline-flex;align-items:center;gap:6px;padding:3px 10px;
border-radius:99px;font-size:12.5px;font-weight:600;background:#eef2f4;
color:var(--suave);white-space:nowrap}
.etiqueta::before{content:"";width:6px;height:6px;border-radius:50%;
background:currentColor}
.etiqueta.ok{background:var(--marca-clara);color:var(--marca-escura)}
.etiqueta.atencao{background:var(--alerta-clara);color:var(--alerta)}
.etiqueta.desligado{background:var(--erro-clara);color:var(--erro)}

/* tabelas */
.tabela-envolve{overflow-x:auto;margin:0 -20px -20px}
table{width:100%;border-collapse:collapse}
th{font-size:12px;text-transform:uppercase;letter-spacing:.05em;
color:var(--suave);font-weight:650;background:#fafbfc}
td,th{padding:12px 20px;text-align:left;border-top:1px solid var(--borda);
vertical-align:middle}
tbody tr:hover{background:#fafcfc}

/* formulários */
label{display:block;margin:0 0 6px;font-weight:600;font-size:14px}
.campo{margin-bottom:16px}
.campos{display:grid;gap:0 20px;grid-template-columns:repeat(auto-fit,minmax(260px,1fr))}
.campos .largo{grid-column:1/-1}
input,select,textarea{width:100%;padding:10px 12px;border:1px solid #cfd8dd;
border-radius:10px;font:inherit;background:#fff;color:var(--texto);
transition:border-color .15s,box-shadow .15s}
textarea{min-height:96px;resize:vertical}
input:focus,select:focus,textarea:focus{outline:none;border-color:var(--marca);
box-shadow:0 0 0 3px rgba(11,122,117,.15)}
.ajuda{color:var(--suave);font-size:13px;margin-top:6px}
button,.botao{display:inline-flex;align-items:center;justify-content:center;
gap:8px;background:var(--marca);color:#fff;border:0;border-radius:10px;
padding:10px 18px;font:inherit;font-weight:600;cursor:pointer;
transition:background .15s}
button:hover,.botao:hover{background:var(--marca-escura);text-decoration:none}
button.secundario{background:#fff;color:var(--texto);border:1px solid #cfd8dd}
button.secundario:hover{background:var(--fundo)}
button.pequeno{padding:7px 12px;font-size:13.5px;border-radius:8px}
.acoes{display:flex;gap:10px;justify-content:flex-end;margin-top:4px}

/* conversas */
.dividido{display:grid;gap:20px;grid-template-columns:320px 1fr;
align-items:start}
.lista{list-style:none;margin:0 -20px -20px;padding:0}
.lista a{display:flex;gap:12px;align-items:center;padding:12px 20px;
border-top:1px solid var(--borda);color:var(--texto)}
.lista a:hover{background:#fafcfc;text-decoration:none}
.lista a.ativo{background:var(--marca-clara)}
.avatar{width:38px;height:38px;flex:none;border-radius:50%;display:grid;
place-items:center;font-weight:700;color:var(--marca-escura);
background:var(--marca-clara)}
.lista a.ativo .avatar{background:#fff}
.contato{min-width:0;flex:1}.contato b{display:block;font-weight:600;
overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.contato span{color:var(--suave);font-size:13px}
.chat{background:#f7f9fa;border-radius:12px;padding:16px;
max-height:560px;overflow-y:auto;display:flex;flex-direction:column;gap:8px}
.msg{max-width:78%;padding:10px 14px;border-radius:16px;white-space:pre-wrap;
background:#fff;border:1px solid var(--borda);border-bottom-left-radius:4px;
align-self:flex-start}
.msg.assistente{background:var(--marca);color:#fff;border-color:var(--marca);
align-self:flex-end;border-bottom-left-radius:16px;border-bottom-right-radius:4px}

/* agenda */
.horarios{display:flex;flex-wrap:wrap;gap:10px;list-style:none;margin:0;padding:0}
.horarios li{padding:9px 14px;border-radius:10px;border:1px solid #cde7e3;
background:var(--marca-clara);color:var(--marca-escura);font-weight:600}

/* admin */
.form-linha{display:flex;gap:10px;align-items:flex-end;flex-wrap:wrap}
.form-linha label{margin:0;font-size:12px;color:var(--suave)}
.form-linha input{width:100px;padding:7px 10px}
.form-linha select{width:auto;padding:7px 10px}
.coluna-acoes{display:flex;flex-direction:column;gap:10px}

/* login */
.tela-login{min-height:100vh;display:grid;place-items:center;padding:24px;
background:radial-gradient(1200px 600px at 10% -10%,#d7efec 0,transparent 60%),
radial-gradient(900px 500px at 110% 110%,#dbe7ee 0,transparent 60%),var(--fundo)}
.caixa-login{width:100%;max-width:400px}
.caixa-login .marca{justify-content:center;margin-bottom:24px;font-size:18px}
.caixa-login .cartao{padding:28px}
.caixa-login h1{font-size:22px;margin-bottom:4px}
.caixa-login button{width:100%;margin-top:4px;padding:12px}
.rodape{text-align:center;color:var(--suave);font-size:13px;margin-top:18px}
.aviso{padding:10px 14px;border-radius:10px;margin-bottom:16px;font-size:14px}
.aviso.erro{background:var(--erro-clara);color:var(--erro)}
.aviso.info{background:var(--marca-clara);color:var(--marca-escura)}

@media (max-width:820px){.dividido{grid-template-columns:1fr}
.topo-dentro{gap:14px}.marca small{display:none}main{padding-top:24px}}
"""

MARCA = ('<a class="marca" href="/painel"><span class="selo">A</span>'
         'Arqvia <small>Agentes</small></a>')


def _e(v) -> str:
    return html.escape(str(v if v is not None else ""))


def _documento(titulo: str, corpo: str) -> HTMLResponse:
    return HTMLResponse(
        f'<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{_e(titulo)} — Arqvia Agentes</title><style>{CSS}</style>"
        f"</head><body>{corpo}</body></html>")


def _pagina(titulo: str, corpo: str, usuario: dict | None = None,
            ativo: str = "", subtitulo: str = "") -> HTMLResponse:
    nav = ""
    if usuario:
        links = [("/painel", "Visão geral"), ("/painel/conversas", "Conversas"),
                 ("/painel/agenda", "Agenda"), ("/painel/configuracao", "Configuração")]
        if usuario["papel"] == "admin":
            links = [("/painel/admin", "Clientes")]
        nav = '<nav class="navegacao" aria-label="Principal">' + "".join(
            f'<a href="{u}"{" class=ativo aria-current=page" if u == ativo else ""}>'
            f"{n}</a>" for u, n in links) + "</nav>"
        nav += '<a class="sair" href="/painel/sair">Sair</a>'
    sub = f'<p class="sub">{subtitulo}</p>' if subtitulo else ""
    return _documento(titulo, (
        f'<header class="topo"><div class="topo-dentro">{MARCA}{nav}</div></header>'
        f'<main><div class="cabeca"><div><h1>{_e(titulo)}</h1>{sub}</div></div>'
        f"{corpo}</main>"))


def _etiqueta(valor) -> str:
    texto = str(valor or "—")
    classe = {"bot": "ok", "ativo": "ok", "confirmado": "ok", "agendado": "ok",
              "humano": "atencao", "novo": "atencao", "pendente": "atencao",
              "inativo": "desligado", "cancelado": "desligado"
              }.get(texto.lower(), "")
    return f'<span class="etiqueta {classe}">{_e(texto)}</span>'


def _inicial(nome: str) -> str:
    nome = (nome or "").strip()
    return _e(nome[0].upper()) if nome and not nome[0].isdigit() else "#"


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
    aviso = ('<div class="aviso erro" role="alert">Usuário ou senha inválidos.</div>'
             if erro else "")
    return _documento("Entrar", f"""<div class="tela-login"><div class="caixa-login">
    {MARCA}<form method="post" action="/painel/login"><div class="cartao">
    <h1>Entrar no painel</h1><p class="sub" style="margin-bottom:22px">
    Acompanhe as conversas e a agenda do seu agente.</p>{aviso}
    <div class="campo"><label for="usuario">Usuário</label>
    <input id="usuario" name="usuario" required autocomplete="username" autofocus></div>
    <div class="campo"><label for="senha">Senha</label>
    <input id="senha" name="senha" type="password" required
    autocomplete="current-password"></div>
    <button type="submit">Entrar</button></div></form>
    <p class="rodape">Arqvia Agentes · atendimento no WhatsApp</p>
    </div></div>""")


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


def _barra_uso(uso: int, limite) -> str:
    try:
        lim = int(limite or 0)
    except (TypeError, ValueError):
        lim = 0
    pct = min(100, round(uso * 100 / lim)) if lim else 0
    cheia = " cheia" if pct >= 90 else ""
    return (f'<div class="barra{cheia}" role="progressbar" aria-valuenow="{pct}" '
            f'aria-valuemin="0" aria-valuemax="100"><span style="width:{pct}%"></span></div>')


@router.get("")
def visao_geral(request: Request):
    u, redir = _exigir_cliente(request)
    if redir:
        return redir
    cliente = clientes.obter(u["cliente_id"]) or {}
    n = _contadores(u["cliente_id"])
    uso = clientes.uso_do_mes(u["cliente_id"])
    limite = cliente.get("limite_mensal")
    status = "ativo" if cliente.get("ativo") else "inativo"
    sub = (f"{_e(cliente.get('empresa'))} · atendente "
           f"{_e(cliente.get('nome_atendente'))} · agente {_etiqueta(status)}")
    corpo = f"""<div class="grade">
    <div class="cartao"><div class="rotulo">Conversas</div>
    <div class="numero">{n['conversas']}</div>
    <div class="dica">{n['mensagens']} mensagens no total</div></div>
    <div class="cartao"><div class="rotulo">Agendamentos</div>
    <div class="numero">{n['agendamentos']}</div>
    <div class="dica">marcados pelo agente</div></div>
    <div class="cartao"><div class="rotulo">Leads</div>
    <div class="numero">{n['leads']}</div>
    <div class="dica">contatos qualificados</div></div>
    <div class="cartao"><div class="rotulo">Uso no mês</div>
    <div class="numero">{uso}</div>
    <div class="dica">de {_e(limite)} mensagens do plano</div>
    {_barra_uso(uso, limite)}</div></div>
    <div class="cartao"><div class="cartao-topo"><h2>Atalhos</h2></div>
    <div class="form-linha">
    <a class="botao" href="/painel/conversas">Ver conversas</a>
    <a class="botao" href="/painel/agenda">Abrir agenda</a>
    <a class="botao" href="/painel/configuracao">Configurar agente</a></div></div>"""
    return _pagina("Visão geral", corpo, u, "/painel", sub)


@router.get("/conversas")
def conversas(request: Request, telefone: str = ""):
    u, redir = _exigir_cliente(request)
    if redir:
        return redir
    cid = u["cliente_id"]
    contatos = conversa.listar_contatos(cliente_id=cid)
    itens = "".join(
        f'<li><a href="/painel/conversas?telefone={_e(c["telefone"])}"'
        f'{" class=ativo" if c["telefone"] == telefone else ""}>'
        f'<span class="avatar">{_inicial(c["nome"])}</span>'
        f'<span class="contato"><b>{_e(c["nome"] or c["telefone"])}</b>'
        f'<span>{_e(c["telefone"])}</span></span>{_etiqueta(c["modo"])}</a></li>'
        for c in contatos)
    lista = (f'<div class="cartao"><div class="cartao-topo"><h2>Contatos</h2>'
             f'<span class="rotulo">{len(contatos)}</span></div>'
             + (f'<ul class="lista">{itens}</ul>' if itens else
                '<p class="vazio">Sem conversas ainda.</p>') + "</div>")
    if telefone:
        msgs = conversa.historico(telefone, limite=100, cliente_id=cid)
        nome = next((c["nome"] for c in contatos if c["telefone"] == telefone), "")
        bolhas = "".join(
            f'<div class="msg {_e(m["papel"])}">{_e(m["texto"])}</div>'
            for m in msgs) or '<p class="vazio">Nenhuma mensagem.</p>'
        painel_chat = (f'<div class="cartao"><div class="cartao-topo">'
                       f'<h2>{_e(nome or telefone)}</h2>'
                       f'<span class="rotulo">{_e(telefone)}</span></div>'
                       f'<div class="chat" id="chat">{bolhas}</div></div>'
                       '<script>var c=document.getElementById("chat");'
                       'c.scrollTop=c.scrollHeight</script>')
    else:
        painel_chat = ('<div class="cartao"><p class="vazio">Escolha um contato '
                       'para ver a conversa.</p></div>')
    corpo = f'<div class="dividido">{lista}{painel_chat}</div>'
    leads = crm.listar_leads(cid)
    linhas = "".join(
        f"<tr><td>{_e(l.get('nome') or l['telefone'])}</td>"
        f"<td>{_e(l.get('objetivo'))}</td><td>{_etiqueta(l.get('status'))}</td></tr>"
        for l in leads)
    corpo += ('<div class="cartao"><div class="cartao-topo"><h2>Leads</h2></div>'
              + (f'<div class="tabela-envolve"><table><thead><tr><th>Contato</th>'
                 f'<th>Objetivo</th><th>Status</th></tr></thead><tbody>{linhas}'
                 '</tbody></table></div>' if linhas else
                 '<p class="vazio">Nenhum lead registrado.</p>') + "</div>")
    return _pagina("Conversas", corpo, u, "/painel/conversas",
                   "Tudo o que o agente conversou no WhatsApp.")


@router.get("/agenda")
def agenda(request: Request):
    u, redir = _exigir_cliente(request)
    if redir:
        return redir
    cid = u["cliente_id"]
    livres = "".join(f"<li>{_e(h)}</li>" for h in crm.consultar_horarios(cid))
    marcados = "".join(
        f"<tr><td><b>{_e(a['horario'])}</b></td><td>{_e(a['telefone'])}</td>"
        f"<td>{_etiqueta(a['status'])}</td></tr>" for a in crm.listar_agendamentos(cid))
    corpo = ('<div class="cartao"><h2>Horários livres</h2>'
             + (f'<ul class="horarios">{livres}</ul>' if livres else
                '<p class="vazio">Nenhum horário livre.</p>') + "</div>"
             '<div class="cartao"><div class="cartao-topo"><h2>Agendamentos</h2></div>'
             + (f'<div class="tabela-envolve"><table><thead><tr><th>Horário</th>'
                f'<th>Telefone</th><th>Status</th></tr></thead><tbody>{marcados}'
                '</tbody></table></div>' if marcados else
                '<p class="vazio">Nenhum agendamento ainda.</p>') + "</div>")
    return _pagina("Agenda", corpo, u, "/painel/agenda",
                   "O agente só oferece os horários livres desta lista.")


@router.get("/configuracao")
def configuracao(request: Request):
    u, redir = _exigir_cliente(request)
    if redir:
        return redir
    c = clientes.obter(u["cliente_id"]) or {}
    corpo = f"""<form method="post" action="/painel/configuracao"><div class="cartao">
    <h2>Identidade do agente</h2><div class="campos">
    <div class="campo"><label for="empresa">Empresa</label>
    <input id="empresa" name="empresa" value="{_e(c.get('empresa'))}" required></div>
    <div class="campo"><label for="nome_atendente">Nome da atendente</label>
    <input id="nome_atendente" name="nome_atendente" value="{_e(c.get('nome_atendente'))}"></div>
    <div class="campo"><label for="tom_voz">Tom de voz</label>
    <input id="tom_voz" name="tom_voz" value="{_e(c.get('tom_voz'))}"></div>
    <div class="campo"><label for="ativo">Agente</label>
    <select id="ativo" name="ativo">
    <option value="1" {'selected' if c.get('ativo') else ''}>Ativo</option>
    <option value="0" {'' if c.get('ativo') else 'selected'}>Inativo</option>
    </select></div></div></div>
    <div class="cartao"><h2>Atendimento</h2>
    <div class="campo"><label for="servicos">Serviços</label>
    <textarea id="servicos" name="servicos">{_e(c.get('servicos'))}</textarea></div>
    <div class="campo"><label for="horarios">Horários</label>
    <input id="horarios" name="horarios" value="{_e(c.get('horarios'))}">
    <p class="ajuda">Separados por vírgula, ex.: seg 09:00, ter 14:30</p></div>
    <div class="acoes"><button type="submit">Salvar alterações</button></div>
    </div></form>"""
    return _pagina("Configuração do agente", corpo, u, "/painel/configuracao",
                   "Como o agente se apresenta e o que ele oferece.")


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
        linhas += f"""<tr><td><b>{_e(c['empresa'])}</b></td>
        <td>{_etiqueta('ativo' if c['ativo'] else 'inativo')}</td>
        <td style="min-width:150px">{uso} / {_e(c['limite_mensal'])}
        {_barra_uso(uso, c['limite_mensal'])}</td>
        <td><div class="coluna-acoes">
        <form class="form-linha" method="post" action="/painel/admin/cliente/{c['id']}">
        <div><label for="lim{c['id']}">Limite</label><input id="lim{c['id']}"
        name="limite_mensal" type="number" min="0" value="{_e(c['limite_mensal'])}"></div>
        <div><label for="atv{c['id']}">Ativo</label><select id="atv{c['id']}" name="ativo">
        <option value="1" {'selected' if c['ativo'] else ''}>sim</option>
        <option value="0" {'' if c['ativo'] else 'selected'}>não</option>
        </select></div><button class="pequeno" type="submit">Salvar</button></form>
        <form method="post" action="/painel/admin/suporte/{c['id']}">
        <button class="pequeno secundario" type="submit">Registrar acesso de suporte</button>
        </form></div></td></tr>"""
    corpo = f"""<div class="cartao"><div class="cartao-topo"><h2>Clientes</h2></div>
    <div class="tabela-envolve"><table><thead>
    <tr><th>Empresa</th><th>Status</th><th>Uso no mês</th><th>Ações</th></tr>
    </thead><tbody>{linhas}</tbody></table></div></div>
    <form method="post" action="/painel/admin/cliente"><div class="cartao">
    <h2>Novo cliente</h2><div class="campos">
    <div class="campo"><label for="empresa">Empresa</label>
    <input id="empresa" name="empresa" required></div>
    <div class="campo"><label for="nome_atendente">Nome da atendente</label>
    <input id="nome_atendente" name="nome_atendente" value="Júlia"></div>
    <div class="campo largo"><label for="servicos">Serviços</label>
    <textarea id="servicos" name="servicos"></textarea></div>
    <div class="campo"><label for="horarios">Horários</label>
    <input id="horarios" name="horarios" value="seg 09:00, ter 10:00"></div>
    <div class="campo"><label for="phone_number_id">Phone number ID (Meta)</label>
    <input id="phone_number_id" name="phone_number_id"></div>
    <div class="campo"><label for="limite_mensal">Limite mensal</label>
    <input id="limite_mensal" name="limite_mensal" type="number" value="1000"></div>
    <div class="campo"></div>
    <div class="campo"><label for="usuario">Usuário do painel</label>
    <input id="usuario" name="usuario" autocomplete="off"></div>
    <div class="campo"><label for="senha">Senha do painel</label>
    <input id="senha" name="senha" type="password" autocomplete="new-password"></div>
    </div><div class="acoes"><button type="submit">Criar cliente</button></div>
    </div></form>"""
    return _pagina("Clientes", corpo, u, "/painel/admin",
                   "Gerencie empresas, limites e status. Conversas não ficam visíveis aqui.")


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
    corpo = (f'<div class="aviso info">Acesso de suporte registrado em auditoria '
             f'para {_e(cliente.get("empresa"))}. Só contadores, sem leitura de '
             f'conversas.</div><div class="grade">'
             + "".join(f'<div class="cartao"><div class="rotulo">{r}</div>'
                       f'<div class="numero">{v}</div></div>'
                       for r, v in (("Conversas", n["conversas"]),
                                    ("Mensagens", n["mensagens"]),
                                    ("Leads", n["leads"]),
                                    ("Agendamentos", n["agendamentos"])))
             + '</div><a href="/painel/admin">← Voltar para clientes</a>')
    return _pagina("Acesso de suporte", corpo, u, "/painel/admin")
