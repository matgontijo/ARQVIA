"""CRM/agenda persistente em SQLite, isolado por cliente_id.

Horários livres vêm da configuração do cliente (campo horarios);
MOCK_HORARIOS continua valendo para o cliente padrão em teste.
"""
import os

from app import clientes, conversa, db

HORARIOS_PADRAO = ["seg 09:00", "seg 14:30", "ter 10:00", "qua 16:00"]


def _horarios_base(cliente_id: int) -> list[str]:
    cliente = clientes.obter(cliente_id) or {}
    horarios = clientes.horarios_do_cliente(cliente)
    if horarios:
        return horarios
    bruto = os.getenv("MOCK_HORARIOS", "").strip()
    if bruto:
        return [h.strip() for h in bruto.split(",") if h.strip()]
    return list(HORARIOS_PADRAO)


def consultar_horarios(cliente_id: int = 1) -> list[str]:
    """Só horários livres deste cliente: base menos os já agendados."""
    with db.conn() as conn:
        ocupados = {
            l["horario"] for l in conn.execute(
                "SELECT horario FROM agendamentos WHERE cliente_id = ?",
                (cliente_id,)).fetchall()
        }
    return [h for h in _horarios_base(cliente_id) if h not in ocupados]


def registrar_lead(telefone, nome=None, objetivo=None,
                   ja_fez_avaliacao=None, preferencia_horario=None,
                   cliente_id: int = 1) -> dict:
    """Upsert por (cliente, telefone): só atualiza campos que vierem."""
    campos = {"nome": nome, "objetivo": objetivo,
              "ja_fez_avaliacao": ja_fez_avaliacao,
              "preferencia_horario": preferencia_horario}
    with db.conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO leads (cliente_id, telefone) VALUES (?, ?)",
            (cliente_id, telefone))
        for campo, valor in campos.items():
            if valor:
                conn.execute(
                    f"UPDATE leads SET {campo} = ?, "
                    "atualizado_em = CURRENT_TIMESTAMP "
                    "WHERE cliente_id = ? AND telefone = ?",
                    (valor, cliente_id, telefone))
        row = conn.execute(
            "SELECT * FROM leads WHERE cliente_id = ? AND telefone = ?",
            (cliente_id, telefone)).fetchone()
    return dict(row)


def agendamento_do_telefone(telefone: str, cliente_id: int = 1) -> dict | None:
    if not telefone:
        return None
    with db.conn() as conn:
        row = conn.execute(
            "SELECT telefone, horario, status FROM agendamentos "
            "WHERE cliente_id = ? AND telefone = ? ORDER BY id DESC LIMIT 1",
            (cliente_id, telefone)).fetchone()
    return dict(row) if row else None


def agendar(telefone: str, horario: str, cliente_id: int = 1) -> dict:
    """Recusa horário fora da lista livre deste cliente.

    sucesso=true somente quando gravou; false traz motivo e
    horarios_livres. Nunca confirmar sem sucesso=true.
    """
    livres = consultar_horarios(cliente_id)
    if horario not in livres:
        return {"sucesso": False, "telefone": telefone, "horario": horario,
                "status": "recusado", "motivo": "horário não está livre",
                "horarios_livres": livres}
    try:
        with db.conn() as conn:
            conn.execute(
                "INSERT INTO agendamentos (cliente_id, telefone, horario) "
                "VALUES (?, ?, ?)", (cliente_id, telefone, horario))
    except Exception:
        return {"sucesso": False, "telefone": telefone, "horario": horario,
                "status": "recusado", "motivo": "horário já ocupado",
                "horarios_livres": consultar_horarios(cliente_id)}
    registrar_lead(telefone, cliente_id=cliente_id)
    return {"sucesso": True, "telefone": telefone, "horario": horario,
            "status": "agendado", "motivo": "agendamento confirmado no sistema",
            "horarios_livres": consultar_horarios(cliente_id)}


def transferir_humano(telefone: str, motivo: str = "",
                      cliente_id: int = 1) -> dict:
    conversa.definir_modo(telefone, "humano", cliente_id)
    return {"telefone": telefone, "modo": "humano", "motivo": motivo}


def listar_leads(cliente_id: int) -> list[dict]:
    with db.conn() as conn:
        return [dict(l) for l in conn.execute(
            "SELECT * FROM leads WHERE cliente_id = ? "
            "ORDER BY atualizado_em DESC", (cliente_id,))]


def listar_agendamentos(cliente_id: int) -> list[dict]:
    with db.conn() as conn:
        return [dict(l) for l in conn.execute(
            "SELECT * FROM agendamentos WHERE cliente_id = ? ORDER BY id DESC",
            (cliente_id,))]
