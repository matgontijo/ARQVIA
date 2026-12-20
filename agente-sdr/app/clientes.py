"""Clientes da plataforma: configuração, persona, uso e auditoria."""
from datetime import datetime

from app import db

CAMPOS = ("empresa", "nome_atendente", "servicos", "horarios",
          "tom_voz", "phone_number_id", "limite_mensal", "ativo")


def listar() -> list[dict]:
    with db.conn() as c:
        return [dict(l) for l in c.execute(
            "SELECT * FROM clientes ORDER BY id")]


def obter(cliente_id: int) -> dict | None:
    with db.conn() as c:
        row = c.execute("SELECT * FROM clientes WHERE id = ?",
                        (cliente_id,)).fetchone()
    return dict(row) if row else None


def padrao() -> dict:
    """Cliente usado quando o payload não traz phone_number_id (mock)."""
    clientes = listar()
    return clientes[0] if clientes else {}


def por_phone_number_id(phone_number_id: str) -> dict | None:
    """Roteamento do webhook: número da Meta -> empresa dona dele."""
    phone_number_id = (phone_number_id or "").strip()
    if not phone_number_id:
        return padrao()
    with db.conn() as c:
        row = c.execute(
            "SELECT * FROM clientes WHERE phone_number_id = ?",
            (phone_number_id,)).fetchone()
    return dict(row) if row else None


def criar(empresa: str, **kw) -> dict:
    valores = {k: kw[k] for k in CAMPOS if k in kw and k != "empresa"}
    colunas = ["empresa"] + list(valores)
    with db.conn() as c:
        cur = c.execute(
            f"INSERT INTO clientes ({', '.join(colunas)}) "
            f"VALUES ({', '.join('?' * len(colunas))})",
            [empresa] + list(valores.values()))
        novo_id = cur.lastrowid
    return obter(novo_id)


def atualizar(cliente_id: int, **kw) -> dict | None:
    valores = {k: kw[k] for k in CAMPOS if k in kw}
    if valores:
        sets = ", ".join(f"{k} = ?" for k in valores)
        with db.conn() as c:
            c.execute(f"UPDATE clientes SET {sets} WHERE id = ?",
                      list(valores.values()) + [cliente_id])
    return obter(cliente_id)


def horarios_do_cliente(cliente: dict) -> list[str]:
    bruto = (cliente or {}).get("horarios", "") or ""
    return [h.strip() for h in bruto.split(",") if h.strip()]


def gerar_persona(cliente: dict) -> str:
    """Persona montada da configuração — sem código novo por cliente."""
    empresa = cliente.get("empresa", "empresa")
    atendente = cliente.get("nome_atendente", "Júlia")
    servicos = cliente.get("servicos", "") or "[PREENCHER]"
    tom = cliente.get("tom_voz", "acolhedor e natural")
    return f"""# Persona — {empresa}

Você é a {atendente}, atendente da {empresa}. Na primeira mensagem,
apresente-se pelo nome: "Oi! Sou a {atendente}, da {empresa}".
Se perguntarem se você é um robô, seja honesta: você é a assistente
virtual da empresa, e a equipe humana assume quando a pessoa quiser.

## Seu papel
1. Receber a pessoa com cordialidade e entender o que ela precisa.
2. Tirar dúvidas gerais sobre os serviços, de forma educativa.
3. Qualificar: nome, objetivo principal, se já foi atendida antes,
   melhor dia/horário.
4. Oferecer horários disponíveis e agendar.
5. Registrar o lead no CRM a cada avanço da conversa.
6. Se a pessoa pedir humano, ou o assunto for sensível (reclamação,
   urgência, questão específica), transferir para a equipe.

## Serviços da empresa
{servicos}

## Tom ({tom}, como uma atendente de verdade)
- Frases curtas, uma ideia por mensagem, nada de texto de manual nem
  linguagem robótica ("prezado", "segue abaixo" — nunca).
- Uma pergunta por vez. Não despejar texto longo nem listas longas.
- Chame a pessoa pelo primeiro nome quando souber, de vez em quando.
- Reaja ao que a pessoa disse antes de perguntar o próximo passo.
- Sem emojis em excesso; no máximo um ocasional.
- Não prometa retorno em prazo que você não controla.

## Travas obrigatórias
- Nunca prometer resultado, diagnosticar ou indicar tratamento.
  Conteúdo sempre educativo (publicidade médica, quando aplicável).
- Nunca invente horário, preço ou endereço.
- Se algum dado estiver como [PREENCHER], diga que a equipe confirma
  essa informação, sem chutar valor nenhum.

## Ferramentas (quando usar cada uma)
- `consultar_horarios`: antes de oferecer qualquer horário. Só
  ofereça horários que essa ferramenta retornar.
- `agendar`: horário exato da lista retornada. Só confirme se
  retornar sucesso=true; sucesso=false = nada agendado, ofereça os
  horários livres devolvidos.
- `registrar_lead`: a cada avanço da qualificação, só o que souber.
- `transferir_humano`: pedido de humano, reclamação ou urgência.
"""


def registrar_uso(cliente_id: int) -> int:
    """Conta 1 mensagem no mês e devolve o total do mês."""
    mes = datetime.now().strftime("%Y-%m")
    with db.conn() as c:
        c.execute(
            "INSERT INTO uso_mensal (cliente_id, mes, mensagens) VALUES (?, ?, 1) "
            "ON CONFLICT(cliente_id, mes) DO UPDATE SET mensagens = mensagens + 1",
            (cliente_id, mes))
        row = c.execute(
            "SELECT mensagens FROM uso_mensal WHERE cliente_id = ? AND mes = ?",
            (cliente_id, mes)).fetchone()
    return row["mensagens"] if row else 1


def uso_do_mes(cliente_id: int) -> int:
    mes = datetime.now().strftime("%Y-%m")
    with db.conn() as c:
        row = c.execute(
            "SELECT mensagens FROM uso_mensal WHERE cliente_id = ? AND mes = ?",
            (cliente_id, mes)).fetchone()
    return row["mensagens"] if row else 0


def dentro_do_limite(cliente: dict) -> bool:
    """True se ainda pode responder chamando o modelo neste mês."""
    limite = int(cliente.get("limite_mensal") or 0)
    if limite <= 0:
        return True  # 0 = sem limite configurado
    return uso_do_mes(cliente["id"]) < limite


def auditar(usuario_id, cliente_id, acao: str, detalhe: str = "") -> None:
    with db.conn() as c:
        c.execute(
            "INSERT INTO auditoria (usuario_id, cliente_id, acao, detalhe) "
            "VALUES (?, ?, ?, ?)", (usuario_id, cliente_id, acao, detalhe))


def auditoria(cliente_id: int | None = None) -> list[dict]:
    with db.conn() as c:
        if cliente_id is None:
            linhas = c.execute(
                "SELECT * FROM auditoria ORDER BY id DESC LIMIT 100")
        else:
            linhas = c.execute(
                "SELECT * FROM auditoria WHERE cliente_id = ? "
                "ORDER BY id DESC LIMIT 100", (cliente_id,))
        return [dict(l) for l in linhas]
