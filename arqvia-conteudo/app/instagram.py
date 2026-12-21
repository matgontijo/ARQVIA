"""Publicação oficial via Instagram Graph API. Nunca raspagem, nunca senha
do cliente: ele autoriza a conta profissional pelo login oficial da Meta.
Token por cliente só em .env: IG_TOKEN_<USUARIO> e IG_USER_ID_<USUARIO>.
Sem token = modo pacote (postagem manual)."""
import asyncio, os
import httpx
from . import render

GRAPH = "https://graph.facebook.com/v21.0"

def credenciais(cliente: dict):
    u = (cliente.get("usuario") or "").upper()
    return os.getenv(f"IG_TOKEN_{u}", ""), os.getenv(f"IG_USER_ID_{u}", "")

async def _post(http, url, dados):
    r = await http.post(url, data=dados)
    r.raise_for_status()
    return r.json()

async def publicar(cliente: dict, post: dict, media_urls: list | None = None, http=None) -> dict:
    token, ig_id = credenciais(cliente)
    if not token or not ig_id or not media_urls:
        return render.pacote(cliente, post)
    fechar = http is None
    http = http or httpx.AsyncClient(timeout=60)
    try:
        legenda = (post.get("legenda", "") + "\n\n" + post.get("hashtags", "")).strip()
        if len(media_urls) == 1:
            cont = await _post(http, f"{GRAPH}/{ig_id}/media",
                               {"image_url": media_urls[0], "caption": legenda, "access_token": token})
            container_id = cont["id"]
        else:
            filhos = []
            for url in media_urls[:10]:
                f = await _post(http, f"{GRAPH}/{ig_id}/media",
                                {"image_url": url, "is_carousel_item": "true", "access_token": token})
                filhos.append(f["id"])
            pai = await _post(http, f"{GRAPH}/{ig_id}/media",
                              {"media_type": "CAROUSEL", "children": ",".join(filhos),
                               "caption": legenda, "access_token": token})
            container_id = pai["id"]
        for _ in range(30):
            r = await http.get(f"{GRAPH}/{container_id}",
                               params={"fields": "status_code", "access_token": token})
            r.raise_for_status()
            if r.json().get("status_code") == "FINISHED":
                break
            await asyncio.sleep(2)
        pub = await _post(http, f"{GRAPH}/{ig_id}/media_publish",
                          {"creation_id": container_id, "access_token": token})
        return {"modo": "api", "media_id": pub.get("id")}
    finally:
        if fechar:
            await http.aclose()
