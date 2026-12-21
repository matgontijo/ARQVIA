import os, sqlite3, hashlib, secrets

DB_PATH = os.getenv("CONTEUDO_DB", os.path.join(os.path.dirname(__file__), "..", "conteudo.db"))

def conn():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c

def hash_senha(senha: str, salt: str = "") -> str:
    salt = salt or secrets.token_hex(8)
    h = hashlib.pbkdf2_hmac("sha256", senha.encode(), salt.encode(), 100_000).hex()
    return f"{salt}${h}"

def confere_senha(senha: str, guardado: str) -> bool:
    try:
        salt, _ = guardado.split("$", 1)
    except ValueError:
        return False
    return secrets.compare_digest(hash_senha(senha, salt), guardado)

SCHEMA = """
CREATE TABLE IF NOT EXISTS clientes(
 id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL, usuario TEXT UNIQUE NOT NULL,
 senha_hash TEXT NOT NULL, cor_primaria TEXT DEFAULT '#7c4a2d', cor_secundaria TEXT DEFAULT '#c9a227',
 cor_fundo TEXT DEFAULT '#faf6ef', fonte TEXT DEFAULT 'Georgia, serif', logo_texto TEXT DEFAULT '',
 servicos TEXT DEFAULT '', tom TEXT DEFAULT 'educativo e direto', instagram_username TEXT DEFAULT '',
 limite_geracoes_mes INTEGER DEFAULT 40, ativo INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS posts(
 id INTEGER PRIMARY KEY AUTOINCREMENT, cliente_id INTEGER NOT NULL REFERENCES clientes(id),
 tema TEXT NOT NULL, formato TEXT DEFAULT 'carrossel', slides_json TEXT NOT NULL DEFAULT '[]',
 legenda TEXT DEFAULT '', hashtags TEXT DEFAULT '', estado TEXT NOT NULL DEFAULT 'rascunho',
 ajuste_texto TEXT DEFAULT '', agendado_para TEXT, publicado_em TEXT,
 criado_em TEXT DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS uso(
 cliente_id INTEGER NOT NULL, mes TEXT NOT NULL, geracoes INTEGER DEFAULT 0,
 PRIMARY KEY(cliente_id, mes));
CREATE TABLE IF NOT EXISTS sessoes(token TEXT PRIMARY KEY, papel TEXT NOT NULL, cliente_id INTEGER);
"""

def init_db(seed=True):
    with conn() as c:
        c.executescript(SCHEMA)
        if seed and not c.execute("SELECT 1 FROM clientes LIMIT 1").fetchone():
            c.execute(
                "INSERT INTO clientes(nome,usuario,senha_hash,logo_texto,servicos,instagram_username) VALUES(?,?,?,?,?,?)",
                ("Clínica Lumya (exemplo)", "lumya", hash_senha(os.getenv("LUMYA_SENHA", "lumya123")),
                 "Lumya CLÍNICA", "Medicina integrativa e terapia ortomolecular", "clinicalumya"))
