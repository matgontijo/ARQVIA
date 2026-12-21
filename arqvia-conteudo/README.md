# Arqvia Conteúdo

Produto de recorrência mensal da Arqvia Tecnologia: o Matheus atua como
agência (modelo A — ele implanta e acompanha, o cliente só aprova).
O sistema cria carrosséis dentro do próprio aplicativo, o cliente aprova
no celular e a publicação sai pela API oficial do Instagram.

Nasceu da ideia do `marketing-ai-os` (briefing → calendário → estúdio),
reescrito do zero, organizado e com o elo que faltava: aprovação e
publicação. Sem raspagem, sem pedir senha do cliente, sem dados simulados.

## Como rodar

Windows: duplo clique em `iniciar.bat`. Ou manual:

```
pip install -r requirements.txt
uvicorn app.main:app --port 8001
```

Abra http://localhost:8001 — logins demo: `admin/admin123` (Matheus) e
`lumya/lumya123` (cliente exemplo). **Troque antes de uso real** via
`ADMIN_SENHA` e `LUMYA_SENHA` no `.env` (copie de `.env.example`).

## Um dia de uso

Segunda, 9h: você abre o painel, escolhe o cliente, digita o tema e o
estúdio gera o carrossel slide a slide com a marca dele, legenda e
hashtags. Você revisa e envia para aprovação. A cliente abre no celular,
desliza os slides e toca Aprovar ou Pedir ajuste. Aprovado, você agenda
ou publica. Quem comenta cai no agente de WhatsApp da Arqvia.

## O que funciona hoje

- Clientes com marca (cores, fonte, logo, serviços, tom), isolamento total:
  login de cliente só vê os posts dele.
- Estúdio: geração de carrossel por tema. Com `MODEL_API_KEY` no `.env`
  usa a Model API; sem chave, modo mock determinístico (roteiro de exemplo).
  Travas: nunca inventar preço/resultado/depoimento; saúde só educativo.
- Arte por template HTML com a marca, slides 1080x1350 prontos para
  captura (botão "Abrir arte"). PNG direto exigiria navegador headless,
  fora do MVP.
- Aprovação: rascunho → aguardando aprovação → aprovado → agendado →
  publicado, com ajuste pedido. Só o cliente aprova.
- Calendário editorial do mês por status.
- Publicação oficial (Graph API): container por slide + pai, aguarda
  FINISHED, media_publish. Token por cliente só no `.env`
  (`IG_TOKEN_<USUARIO>`, `IG_USER_ID_<USUARIO>`). Sem token ou sem URLs
  públicas das imagens: **modo pacote** — slides + legenda prontos para
  postar manual em 1 minuto.
- Limite mensal de gerações por cliente e admin de custo.

## Burocracia da Meta (real, uma vez só)

Publicar na sua conta e em contas de teste: acesso padrão, sem revisão.
Publicar na conta de clientes: App Review + verificação da empresa,
permissão de publicação de conteúdo. A conta do cliente precisa ser
profissional e ele autoriza pelo login oficial. Enquanto a revisão não
sai, o modo pacote vende igual.

## Custo

Início R$ 0: seu PC + Cloudflare Tunnel, SQLite, arte por template.
Publicar na API oficial custa R$ 0. Geração de texto custa centavos por
post, controlada pelo limite mensal de cada cliente.

## Testes

```
python -m pytest tests/ -q
```

100% mock, sem rede, sem gastar API.
