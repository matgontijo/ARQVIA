"""Geração de carrossel: Model API se houver chave, senão mock determinístico.
Travas: nunca inventar preço, resultado ou depoimento; saúde/estética só
educativo, sem promessa (publicidade médica)."""
import json, os, re
import httpx

REGRAS = (
    "Você cria conteúdo de Instagram para uma empresa brasileira. "
    "Nunca invente preço, resultado, depoimento ou dado que não foi dado. "
    "Se for saúde/estética: só educativo, sem promessa de resultado. "
    "Responda SOMENTE JSON: {\"slides\":[{\"titulo\":\"\",\"texto\":\"\"}],"
    "\"legenda\":\"\",\"hashtags\":\"\"}. Carrossel: capa com gancho, "
    "4 a 6 slides de conteúdo, último slide com CTA. Frases curtas."
)

def gerar_mock(cliente: dict, tema: str) -> dict:
    nome = cliente.get("logo_texto") or cliente.get("nome", "")
    slides = [
        {"titulo": tema.strip().capitalize(), "texto": "Arraste para entender, sem complicação."},
        {"titulo": "O que é", "texto": f"Um resumo direto sobre {tema.strip()}, para você decidir com informação."},
        {"titulo": "Sinais para observar", "texto": "Observe seu corpo e sua rotina. Anote o que muda e leve para a conversa com a equipe."},
        {"titulo": "O que ajuda", "texto": "Hábitos consistentes e acompanhamento profissional fazem diferença ao longo do tempo."},
        {"titulo": "Erros comuns", "texto": "Buscar solução rápida sem avaliação. Cada caso pede uma leitura própria."},
        {"titulo": "Quer saber mais?", "texto": f"Chame a {nome} no WhatsApp e tire sua dúvida."},
    ]
    return {"slides": slides,
            "legenda": f"{tema.strip().capitalize()}: o essencial, de forma educativa.\nSalve para reler e compartilhe com quem precisa.",
            "hashtags": "#saude #bemestar #educacaoemsaude"}

def _limpar(dados: dict, cliente: dict, tema: str) -> dict:
    slides = [s for s in dados.get("slides", []) if isinstance(s, dict) and s.get("titulo")][:8]
    if len(slides) < 3:
        return gerar_mock(cliente, tema)
    return {"slides": [{"titulo": str(s["titulo"])[:90], "texto": str(s.get("texto", ""))[:280]} for s in slides],
            "legenda": str(dados.get("legenda", ""))[:2000],
            "hashtags": str(dados.get("hashtags", ""))[:500]}

async def gerar_carrossel(cliente: dict, tema: str) -> dict:
    chave = os.getenv("MODEL_API_KEY", "")
    if not chave:
        return gerar_mock(cliente, tema)
    prompt = (f"Empresa: {cliente.get('nome')}. Serviços: {cliente.get('servicos')}. "
              f"Tom: {cliente.get('tom')}. Tema do carrossel: {tema}")
    try:
        async with httpx.AsyncClient(timeout=60) as http:
            r = await http.post(
                os.getenv("MODEL_API_URL", "https://api.meta.ai/v1/chat/completions"),
                headers={"Authorization": f"Bearer {chave}"},
                json={"model": os.getenv("MODEL_API_MODEL", "muse-spark-1.3"),
                      "messages": [{"role": "system", "content": REGRAS},
                                   {"role": "user", "content": prompt}]})
            r.raise_for_status()
            texto = r.json()["choices"][0]["message"]["content"]
            texto = re.sub(r"^```(json)?|```$", "", texto.strip(), flags=re.M)
            return _limpar(json.loads(texto), cliente, tema)
    except Exception:
        return gerar_mock(cliente, tema)
