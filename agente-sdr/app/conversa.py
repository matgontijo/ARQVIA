"""Histórico, contatos e deduplicação, isolados por cliente_id."""
from app import db


def caminho_db() -> str:
    return db.caminho_db()


def _conn():
    return db.conn()


def registrar(telefone: str, papel: str, texto: str, cliente_id: int = 1) -> None:
    if not texto or not texto.strip():
        return  # nunca grava texto vazio no histórico
    with _conn() as conn:
        conn.execute(
            "INSERT INTO mensagens (cliente_id, telefone, papel, texto) "
            "VALUES (?, ?, ?, ?)",
            (cliente_id, telefone, papel, texto),
        )


def historico(telefone: str, limite: int = 20, cliente_id: int = 1) -> list[dict]:
    with _conn() as conn:
        linhas = conn.execute(
            "SELECT papel, texto FROM mensagens "
            "WHERE cliente_id = ? AND telefone = ? ORDER BY id DESC LIMIT ?",
            (cliente_id, telefone, limite),
        ).fetchall()
    return [{"papel": l["papel"], "texto": l["texto"]} for l in reversed(linhas)]


def ja_conversou(telefone: str, cliente_id: int = 1) -> bool:
    with _conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM mensagens WHERE cliente_id = ? AND telefone = ? "
            "LIMIT 1", (cliente_id, telefone)
        ).fetchone()
    return row is not None


def garantir_contato(telefone: str, cliente_id: int = 1) -> None:
    with _conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO contatos (cliente_id, telefone) "
            "VALUES (?, ?)", (cliente_id, telefone)
        )


def modo_contato(telefone: str, cliente_id: int = 1) -> str:
    garantir_contato(telefone, cliente_id)
    with _conn() as conn:
        row = conn.execute(
            "SELECT modo FROM contatos WHERE cliente_id = ? AND telefone = ?",
            (cliente_id, telefone)
        ).fetchone()
    return row["modo"] if row else "bot"


def definir_modo(telefone: str, modo: str, cliente_id: int = 1) -> None:
    garantir_contato(telefone, cliente_id)
    with _conn() as conn:
        conn.execute(
            "UPDATE contatos SET modo = ?, atualizado_em = CURRENT_TIMESTAMP "
            "WHERE cliente_id = ? AND telefone = ?",
            (modo, cliente_id, telefone),
        )


def guardar_nome(telefone: str, nome: str, cliente_id: int = 1) -> None:
    """Guarda o nome do perfil do WhatsApp, sem apagar um já salvo."""
    nome = (nome or "").strip()
    if not nome:
        return
    garantir_contato(telefone, cliente_id)
    with _conn() as conn:
        conn.execute(
            "UPDATE contatos SET nome = ?, "
            "atualizado_em = CURRENT_TIMESTAMP "
            "WHERE cliente_id = ? AND telefone = ?",
            (nome, cliente_id, telefone),
        )


def nome_contato(telefone: str, cliente_id: int = 1) -> str:
    garantir_contato(telefone, cliente_id)
    with _conn() as conn:
        row = conn.execute(
            "SELECT nome FROM contatos WHERE cliente_id = ? AND telefone = ?",
            (cliente_id, telefone)
        ).fetchone()
    return row["nome"] if row else ""


def listar_contatos(modo: str | None = None, cliente_id: int = 1) -> list[dict]:
    with _conn() as conn:
        if modo:
            linhas = conn.execute(
                "SELECT telefone, nome, modo FROM contatos "
                "WHERE cliente_id = ? AND modo = ? ORDER BY telefone",
                (cliente_id, modo),
            ).fetchall()
        else:
            linhas = conn.execute(
                "SELECT telefone, nome, modo FROM contatos "
                "WHERE cliente_id = ? ORDER BY telefone", (cliente_id,)
            ).fetchall()
    return [dict(l) for l in linhas]


def marcar_processada(mensagem_id: str) -> bool:
    """True se é nova (e marca); False se já foi processada (duplicada)."""
    if not mensagem_id:
        return True
    with _conn() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO mensagens_processadas (mensagem_id) VALUES (?)",
            (mensagem_id,),
        )
        return cur.rowcount == 1
