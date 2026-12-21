"""Arte por template HTML com a marca do cliente. Cada slide é 1080x1350
(4:5). Exportação: HTML pronto para captura (print/screenshot) — PNG direto
exigiria dependência pesada de navegador headless, fora do MVP."""
import html, json

def slide_html(cliente: dict, slide: dict, indice: int, total: int) -> str:
    cp = html.escape(cliente.get("cor_primaria") or "#7c4a2d")
    cs = html.escape(cliente.get("cor_secundaria") or "#c9a227")
    cf = html.escape(cliente.get("cor_fundo") or "#faf6ef")
    fonte = html.escape(cliente.get("fonte") or "Georgia, serif")
    logo = html.escape(cliente.get("logo_texto") or cliente.get("nome", ""))
    capa = indice == 0
    return f"""<div class="slide" style="background:{cf};color:{cp};font-family:{fonte}">
  <div class="topo"><span>{logo}</span><span>{indice+1}/{total}</span></div>
  <div class="miolo">
    <div class="regua" style="background:{cs}"></div>
    <h1 class="{'capa' if capa else ''}">{html.escape(slide.get('titulo',''))}</h1>
    <p>{html.escape(slide.get('texto',''))}</p>
  </div>
  <div class="rodape">@{html.escape(cliente.get('instagram_username',''))}</div>
</div>"""

CSS = """
*{box-sizing:border-box;margin:0}body{background:#eee;font-family:Arial,sans-serif}
.slides{display:flex;flex-direction:column;gap:24px;align-items:center;padding:24px}
.slide{width:1080px;height:1350px;padding:90px;display:flex;flex-direction:column;justify-content:space-between}
.topo,.rodape{display:flex;justify-content:space-between;font-size:34px;letter-spacing:2px}
.miolo{display:flex;flex-direction:column;gap:44px}.regua{width:140px;height:10px;border-radius:5px}
h1{font-size:92px;line-height:1.08}h1.capa{font-size:118px}p{font-size:48px;line-height:1.35}
@media print{body{background:#fff}.slides{padding:0;gap:0}.slide{page-break-after:always}}
"""

def slides_html(cliente: dict, post: dict) -> str:
    slides = json.loads(post.get("slides_json") or "[]")
    corpo = "".join(slide_html(cliente, s, i, len(slides)) for i, s in enumerate(slides))
    return (f"<!DOCTYPE html><html lang='pt-BR'><head><meta charset='utf-8'>"
            f"<title>{html.escape(post.get('tema',''))}</title><style>{CSS}</style></head>"
            f"<body><div class='slides'>{corpo}</div></body></html>")

def pacote(cliente: dict, post: dict) -> dict:
    """Modo pacote: tudo pronto para postar manual em 1 minuto."""
    return {"modo": "pacote", "tema": post.get("tema"),
            "slides_html": slides_html(cliente, post),
            "legenda": (post.get("legenda", "") + "\n\n" + post.get("hashtags", "")).strip(),
            "instrucao": "Capture cada slide (1080x1350), suba no Instagram na ordem e cole a legenda."}
