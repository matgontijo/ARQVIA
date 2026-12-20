"""Arqvia Agentes — plataforma multi-cliente de agentes no WhatsApp.

Rodar local:
    uvicorn app.main:app --reload --port 8000

Endpoints:
    GET  /                          -> saúde do serviço
    GET  /webhook                   -> verificação do webhook (Meta)
    POST /webhook                   -> recebe mensagens (200 imediato,
                                       processa em background)
    POST /teste                     -> simula uma mensagem sem WhatsApp
    GET  /contatos?modo=humano      -> contatos aguardando humano
    POST /contatos/{tel}/reativar   -> volta o contato para o bot
"""
import hashlib
import hmac
import json
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from fastapi import BackgroundTasks, FastAPI, Query, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel

from app import clientes, conversa, crm, llm, painel, transcricao, voz, whatsapp

logger = logging.getLogger("arqvia-agentes")

app = FastAPI(title="Arqvia Agentes")
app.include_router(painel.router)

AVISO_PATH = Path(__file__).resolve().parent.parent / "prompts" / "aviso_privacidade.md"


def _aviso_privacidade() -> str:
    try:
        return AVISO_PATH.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


@app.get("/")
def saude():
    return {"status": "ok", "modo": "mock" if not os.getenv("MODEL_API_KEY") else "real"}


@app.get("/webhook")
def verificar_webhook(
    hub_mode: str = Query("", alias="hub.mode"),
    hub_verify_token: str = Query("", alias="hub.verify_token"),
    hub_challenge: str = Query("", alias="hub.challenge"),
):
    """Verificação que a Meta faz ao cadastrar o webhook."""
    token_esperado = os.getenv("WHATSAPP_VERIFY_TOKEN", "token-de-teste")
    if hub_mode == "subscribe" and hub_verify_token == token_esperado:
        return PlainTextResponse(hub_challenge)
    return PlainTextResponse("token inválido", status_code=403)


async def _processar(telefone: str, texto: str, tipo: str = "text",
                     enviar: bool = True, nome: str = "",
                     mensagem_id: str = "",
                     cliente: dict | None = None) -> str | None:
    """Processa uma mensagem do cliente certo. None = não responde."""
    cliente = cliente or clientes.padrao()
    cliente_id = cliente.get("id", 1)
    primeira = not conversa.ja_conversou(telefone, cliente_id)
    conversa.garantir_contato(telefone, cliente_id)
    if nome:
        conversa.guardar_nome(telefone, nome, cliente_id)
    conversa.registrar(telefone, "usuario", texto, cliente_id)

    if conversa.modo_contato(telefone, cliente_id) == "humano":
        return None  # grava a mensagem e não responde

    if not cliente.get("ativo", 1):
        return None  # agente desativado pelo admin/cliente

    if not clientes.dentro_do_limite(cliente):
        # Limite mensal atingido: não chama o modelo, não gasta API.
        resposta = ("Recebi sua mensagem. Nossa equipe continua o "
                    "atendimento por aqui em instantes.")
        clientes.auditar(None, cliente_id, "limite_mensal_atingido",
                         f"telefone={telefone}")
        conversa.registrar(telefone, "assistente", resposta, cliente_id)
        if enviar:
            try:
                await whatsapp.enviar_resposta_humanizada(
                    telefone, resposta, mensagem_id,
                    phone_number_id=cliente.get("phone_number_id", ""))
            except Exception:
                logger.exception("falha ao enviar resposta para %s", telefone)
        return resposta
    clientes.registrar_uso(cliente_id)

    historico = conversa.historico(telefone, cliente_id=cliente_id)
    resposta = await llm.responder(
        historico, telefone,
        nome=nome or conversa.nome_contato(telefone, cliente_id),
        cliente=cliente)
    if primeira:
        aviso = _aviso_privacidade()
        if aviso:
            resposta = f"{resposta}\n\n{aviso}"
    conversa.registrar(telefone, "assistente", resposta, cliente_id)

    if tipo == "audio":
        _ = await voz.gerar_audio(resposta)  # mock devolve None

    if enviar:
        try:
            await whatsapp.enviar_resposta_humanizada(
                telefone, resposta, mensagem_id,
                phone_number_id=cliente.get("phone_number_id", ""))
        except Exception:
            logger.exception("falha ao enviar resposta para %s", telefone)
    return resposta


async def _processar_payload(payload: dict) -> None:
    """Processa todas as mensagens do payload; ignora status."""
    for entry in payload.get("entry", []) or []:
        for change in entry.get("changes", []) or []:
            valor = change.get("value", {}) or {}
            phone_number_id = (valor.get("metadata") or {}).get(
                "phone_number_id", "")
            cliente = clientes.por_phone_number_id(phone_number_id)
            if cliente is None:
                logger.warning(
                    "phone_number_id sem cliente cadastrado: %s",
                    phone_number_id)
                continue
            # Nome do perfil do WhatsApp, por telefone (wa_id).
            nomes = {}
            for contato in valor.get("contacts", []) or []:
                perfil = (contato.get("profile") or {}).get("name", "")
                if contato.get("wa_id") and perfil:
                    nomes[contato["wa_id"]] = perfil
            # payloads de status (entrega/leitura) não têm "messages": ignora
            for mensagem in valor.get("messages", []) or []:
                mensagem_id = mensagem.get("id", "")
                if not conversa.marcar_processada(mensagem_id):
                    continue  # duplicada
                telefone = mensagem.get("from", "")
                tipo = mensagem.get("type", "text")
                if tipo == "audio":
                    media_id = (mensagem.get("audio") or {}).get("id", "")
                    texto = await transcricao.transcrever(media_id)
                else:
                    texto = (mensagem.get("text") or {}).get("body", "")
                if not texto or not texto.strip():
                    continue
                await _processar(telefone, texto, tipo,
                                 nome=nomes.get(telefone, ""),
                                 mensagem_id=mensagem_id,
                                 cliente=cliente)


def _assinatura_valida(corpo: bytes, assinatura: str) -> bool:
    secret = os.getenv("WHATSAPP_APP_SECRET", "").strip()
    if not secret:
        logger.warning(
            "WHATSAPP_APP_SECRET vazio: validação de assinatura pulada"
        )
        return True
    esperada = "sha256=" + hmac.new(
        secret.encode(), corpo, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(esperada, assinatura or "")


@app.post("/webhook")
async def receber_mensagem(request: Request, background: BackgroundTasks):
    """Valida a assinatura, responde 200 já e processa em background."""
    corpo = await request.body()
    if not _assinatura_valida(corpo, request.headers.get("x-hub-signature-256", "")):
        return PlainTextResponse("assinatura inválida", status_code=403)
    try:
        payload = json.loads(corpo) if corpo else {}
    except json.JSONDecodeError:
        payload = {}
    background.add_task(_processar_payload, payload)
    return {"status": "ok"}


class MensagemTeste(BaseModel):
    telefone: str = "5561999999999"
    texto: str = "Oi, quero saber sobre emagrecimento"
    cliente_id: int = 1


@app.post("/teste")
async def teste(msg: MensagemTeste):
    """Simula uma conversa sem WhatsApp: útil para testar persona e fluxo."""
    cliente = clientes.obter(msg.cliente_id) or clientes.padrao()
    resposta = await _processar(msg.telefone, msg.texto, enviar=False,
                                cliente=cliente)
    return {"resposta": resposta,
            "horarios": crm.consultar_horarios(cliente.get("id", 1))}


@app.get("/contatos")
def listar_contatos(modo: str | None = None):
    return {"contatos": conversa.listar_contatos(modo)}


@app.post("/contatos/{telefone}/reativar")
def reativar_contato(telefone: str):
    conversa.definir_modo(telefone, "bot")
    return {"telefone": telefone, "modo": "bot"}
