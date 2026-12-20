"""Banco SQLite da Arqvia Agentes (multi-cliente).

Todas as tabelas de operação carregam cliente_id: conversa, lead e
agendamento de uma empresa nunca aparecem para outra.
"""
import hashlib
import os
import secrets
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "arqvia.db"


def caminho_db() -> str:
    return os.getenv("ARQVIA_DB") or os.getenv("AGENTE_SDR_DB") or str(DB_PATH)


def hash_senha(senha: str, sal: str | None = None) -> str:
    sal = sal or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", senha.encode(), bytes.fromhex(sal), 120_000)
    return f"{sal}${digest.hex()}"


def conferir_senha(senha: str, guardado: str) -> bool:
    try:
        sal, _ = guardado.split("$", 1)
    except ValueError:
        return False
    return secrets.compare_digest(hash_senha(senha, sal), guardado)


SCHEMA = """
CREATE TABLE IF NOT EXISTS clientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    empresa TEXT NOT NULL,
    nome_atendente TEXT NOT NULL DEFAULT 'Júlia',
    servicos TEXT NOT NULL DEFAULT '',
    horarios TEXT NOT NULL DEFAULT 'seg 09:00, seg 14:30, ter 10:00, qua 16:00',
    tom_voz TEXT NOT NULL DEFAULT 'acolhedor e natural',
    phone_number_id TEXT NOT NULL DEFAULT '',
    limite_mensal INTEGER NOT NULL DEFAULT 1000,
    ativo INTEGER NOT NULL DEFAULT 1,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS usuarios (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER REFERENCES clientes(id),
    usuario TEXT NOT NULL UNIQUE,
    senha_hash TEXT NOT NULL,
    papel TEXT NOT NULL DEFAULT 'cliente',
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS sessoes (
    token TEXT PRIMARY KEY,
    usuario_id INTEGER NOT NULL REFERENCES usuarios(id),
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS auditoria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    usuario_id INTEGER,
    cliente_id INTEGER,
    acao TEXT NOT NULL,
    detalhe TEXT NOT NULL DEFAULT '',
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS uso_mensal (
    cliente_id INTEGER NOT NULL,
    mes TEXT NOT NULL,
    mensagens INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (cliente_id, mes)
);
CREATE TABLE IF NOT EXISTS mensagens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER NOT NULL DEFAULT 1,
    telefone TEXT NOT NULL,
    papel TEXT NOT NULL,
    texto TEXT NOT NULL,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS contatos (
    cliente_id INTEGER NOT NULL DEFAULT 1,
    telefone TEXT NOT NULL,
    nome TEXT NOT NULL DEFAULT '',
    modo TEXT NOT NULL DEFAULT 'bot',
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (cliente_id, telefone)
);
CREATE TABLE IF NOT EXISTS mensagens_processadas (
    mensagem_id TEXT PRIMARY KEY,
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS leads (
    cliente_id INTEGER NOT NULL DEFAULT 1,
    telefone TEXT NOT NULL,
    nome TEXT,
    objetivo TEXT,
    ja_fez_avaliacao TEXT,
    preferencia_horario TEXT,
    status TEXT NOT NULL DEFAULT 'novo',
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    atualizado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (cliente_id, telefone)
);
CREATE TABLE IF NOT EXISTS agendamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id INTEGER NOT NULL DEFAULT 1,
    telefone TEXT NOT NULL,
    horario TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'agendado',
    criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (cliente_id, horario)
);
"""


def _migrar(conn: sqlite3.Connection) -> None:
    """Bancos antigos (pré multi-cliente) ganham a coluna cliente_id."""
    for tabela in ("mensagens", "contatos", "leads", "agendamentos"):
        colunas = [l[1] for l in conn.execute(f"PRAGMA table_info({tabela})")]
        if colunas and "cliente_id" not in colunas:
            conn.execute(
                f"ALTER TABLE {tabela} ADD COLUMN cliente_id INTEGER NOT NULL DEFAULT 1")


def _semear(conn: sqlite3.Connection) -> None:
    """Cliente de exemplo (Lumya) + usuários iniciais, só na 1ª vez.

    Senhas iniciais vêm do .env (ADMIN_SENHA / LUMYA_SENHA); sem elas,
    valores de demonstração documentados no README — trocar antes de
    qualquer uso real.
    """
    if conn.execute("SELECT 1 FROM clientes LIMIT 1").fetchone() is None:
        conn.execute(
            "INSERT INTO clientes (id, empresa, nome_atendente, servicos, "
            "horarios, tom_voz, phone_number_id, limite_mensal) "
            "VALUES (1, ?, ?, ?, ?, ?, ?, ?)",
            ("Clínica Lumya", "Júlia",
             "Medicina Integrativa, Terapia Ortomolecular, avaliação",
             os.getenv("MOCK_HORARIOS", "seg 09:00, seg 14:30, ter 10:00, qua 16:00"),
             "acolhedor e natural",
             os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip(), 1000))
    if conn.execute("SELECT 1 FROM usuarios LIMIT 1").fetchone() is None:
        conn.execute(
            "INSERT INTO usuarios (cliente_id, usuario, senha_hash, papel) "
            "VALUES (NULL, ?, ?, 'admin')",
            (os.getenv("ADMIN_USUARIO", "admin"),
             hash_senha(os.getenv("ADMIN_SENHA", "admin123"))))
        conn.execute(
            "INSERT INTO usuarios (cliente_id, usuario, senha_hash, papel) "
            "VALUES (1, ?, ?, 'cliente')",
            (os.getenv("LUMYA_USUARIO", "lumya"),
             hash_senha(os.getenv("LUMYA_SENHA", "lumya123"))))


def conn() -> sqlite3.Connection:
    c = sqlite3.connect(caminho_db())
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    _migrar(c)
    _semear(c)
    c.commit()
    return c
