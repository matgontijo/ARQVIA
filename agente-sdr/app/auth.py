"""Login do painel: usuário/senha com hash e sessão por cookie."""
import secrets

from app import db

COOKIE = "arqvia_sessao"


def autenticar(usuario: str, senha: str) -> dict | None:
    with db.conn() as c:
        row = c.execute("SELECT * FROM usuarios WHERE usuario = ?",
                        (usuario.strip(),)).fetchone()
    if row and db.conferir_senha(senha, row["senha_hash"]):
        return {k: row[k] for k in ("id", "cliente_id", "usuario", "papel")}
    return None


def criar_sessao(usuario_id: int) -> str:
    token = secrets.token_urlsafe(32)
    with db.conn() as c:
        c.execute("INSERT INTO sessoes (token, usuario_id) VALUES (?, ?)",
                  (token, usuario_id))
    return token


def usuario_da_sessao(token: str) -> dict | None:
    if not token:
        return None
    with db.conn() as c:
        row = c.execute(
            "SELECT u.id, u.cliente_id, u.usuario, u.papel FROM sessoes s "
            "JOIN usuarios u ON u.id = s.usuario_id WHERE s.token = ?",
            (token,)).fetchone()
    return dict(row) if row else None


def encerrar_sessao(token: str) -> None:
    with db.conn() as c:
        c.execute("DELETE FROM sessoes WHERE token = ?", (token,))


def criar_usuario_cliente(cliente_id: int, usuario: str, senha: str) -> dict:
    with db.conn() as c:
        cur = c.execute(
            "INSERT INTO usuarios (cliente_id, usuario, senha_hash, papel) "
            "VALUES (?, ?, ?, 'cliente')",
            (cliente_id, usuario.strip(), db.hash_senha(senha)))
        return {"id": cur.lastrowid, "cliente_id": cliente_id,
                "usuario": usuario.strip(), "papel": "cliente"}
