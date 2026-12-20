"""Multi-cliente: isolamento, login, limite, roteamento e painel.

Tudo em mock: sem rede, sem gastar API.
"""
from app import auth, clientes, conversa, crm


def _segundo_cliente():
    return clientes.criar(
        "Odonto Vida", nome_atendente="Bia", servicos="limpeza, implante",
        horarios="seg 09:00, sex 15:00", phone_number_id="999000",
        limite_mensal=100)


def test_lumya_e_cliente_semeado_com_persona_da_configuracao():
    lumya = clientes.obter(1)
    assert lumya["empresa"] == "Clínica Lumya"
    persona = clientes.gerar_persona(lumya)
    assert "Júlia" in persona and "Clínica Lumya" in persona
    assert "Nunca invente horário, preço ou endereço" in persona


def test_isolamento_conversa_lead_agendamento():
    outro = _segundo_cliente()
    conversa.registrar("5561111", "usuario", "segredo da Lumya", 1)
    conversa.registrar("5561111", "usuario", "segredo da Odonto", outro["id"])
    assert conversa.historico("5561111", cliente_id=1)[0]["texto"] == "segredo da Lumya"
    assert conversa.historico("5561111", cliente_id=outro["id"])[0]["texto"] == "segredo da Odonto"
    crm.registrar_lead("5561111", objetivo="emagrecer", cliente_id=1)
    assert crm.listar_leads(outro["id"]) == []
    # Mesmo horário pode ser agendado em empresas diferentes.
    assert crm.agendar("5561111", "seg 09:00", 1)["sucesso"] is True
    assert crm.agendar("5561222", "seg 09:00", outro["id"])["sucesso"] is True
    assert crm.agendar("5561333", "seg 09:00", 1)["sucesso"] is False


def test_roteamento_por_phone_number_id():
    outro = _segundo_cliente()
    assert clientes.por_phone_number_id("999000")["id"] == outro["id"]
    assert clientes.por_phone_number_id("desconhecido") is None
    assert clientes.por_phone_number_id("")["id"] == 1  # mock sem metadata


def test_webhook_roteia_para_cliente_certo(cliente):
    outro = _segundo_cliente()
    payload = {"entry": [{"changes": [{"value": {
        "metadata": {"phone_number_id": "999000"},
        "contacts": [{"wa_id": "5561999", "profile": {"name": "Ana"}}],
        "messages": [{"from": "5561999", "id": "wamid.rota",
                      "type": "text", "text": {"body": "Oi"}}]}}]}]}
    assert cliente.post("/webhook", json=payload).status_code == 200
    hist = conversa.historico("5561999", cliente_id=outro["id"])
    assert hist and "Bia" in hist[-1]["texto"]
    assert conversa.historico("5561999", cliente_id=1) == []


def test_limite_de_uso_bloqueia_sem_chamar_modelo(cliente):
    clientes.atualizar(1, limite_mensal=1)
    r1 = cliente.post("/teste", json={"telefone": "5561001", "texto": "Oi"})
    assert "Júlia" in r1.json()["resposta"]
    r2 = cliente.post("/teste", json={"telefone": "5561002", "texto": "Oi"})
    assert "equipe continua" in r2.json()["resposta"]
    assert clientes.auditoria(1)[0]["acao"] == "limite_mensal_atingido"


def test_login_e_painel_so_ve_dados_do_cliente(cliente):
    outro = _segundo_cliente()
    auth.criar_usuario_cliente(outro["id"], "odonto", "senha-forte")
    conversa.registrar("5561777", "usuario", "só da Lumya", 1)
    conversa.registrar("5561888", "usuario", "só da Odonto", outro["id"])
    conversa.garantir_contato("5561777", 1)
    conversa.garantir_contato("5561888", outro["id"])

    assert cliente.get("/painel", follow_redirects=False).status_code == 303
    r = cliente.post("/painel/login",
                     data={"usuario": "odonto", "senha": "errada"},
                     follow_redirects=False)
    assert "erro=1" in r.headers["location"]
    r = cliente.post("/painel/login",
                     data={"usuario": "odonto", "senha": "senha-forte"},
                     follow_redirects=False)
    assert r.status_code == 303
    pagina = cliente.get("/painel/conversas?telefone=5561888")
    assert "só da Odonto" in pagina.text
    assert "só da Lumya" not in pagina.text
    assert "5561777" not in pagina.text
    for rota in ("/painel", "/painel/agenda", "/painel/configuracao"):
        assert cliente.get(rota).status_code == 200
    # Cliente não entra no admin.
    assert cliente.get("/painel/admin", follow_redirects=False).status_code == 303


def test_admin_gerencia_sem_ler_conversas_e_audita_suporte(cliente):
    outro = _segundo_cliente()
    conversa.registrar("5561999", "usuario", "conversa privada", outro["id"])
    cliente.post("/painel/login",
                 data={"usuario": "admin", "senha": "admin123"},
                 follow_redirects=False)
    pagina = cliente.get("/painel/admin")
    assert pagina.status_code == 200
    assert "Odonto Vida" in pagina.text
    assert "conversa privada" not in pagina.text
    r = cliente.post(f"/painel/admin/suporte/{outro['id']}")
    assert "conversa privada" not in r.text
    assert clientes.auditoria(outro["id"])[0]["acao"] == "acesso_suporte"
    cliente.post(f"/painel/admin/cliente/{outro['id']}",
                 data={"limite_mensal": "5", "ativo": "0"})
    atualizado = clientes.obter(outro["id"])
    assert atualizado["limite_mensal"] == 5 and atualizado["ativo"] == 0
