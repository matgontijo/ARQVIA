# Arqvia Conteúdo — guia para o Claude Code

Produto da Arqvia Tecnologia, modelo A: Matheus é a agência, implanta e
acompanha; o cliente só aprova. Não é autoatendimento.

## Regras que não mudam

- Testes 100% mock, sem rede, nunca gastar a API do Matheus.
- Chaves e tokens só em `.env`, nunca em código, chat ou commit.
- Publicação só pela API oficial do Instagram. Nunca raspagem, nunca
  pedir senha do cliente, nunca automação de curtida/comentário/DM.
- Conteúdo: nunca inventar preço, resultado ou depoimento. Saúde/estética
  só educativo, sem promessa (publicidade médica).
- Isolamento por cliente: login de cliente só vê o dele. Só o cliente
  aprova ou pede ajuste.
- Custo na frente: caminho grátis primeiro, custo fixo só depois da receita.
- Interfaces pt-BR, tema claro, sem emojis.

## Estrutura

- `app/main.py` — painel web e rotas (Hoje, estúdio, aprovação, calendário, admin)
- `app/geracao.py` — carrossel via Model API ou mock determinístico
- `app/render.py` — arte por template HTML 1080x1350 e modo pacote
- `app/instagram.py` — Graph API oficial; sem token = modo pacote
- `app/db.py` — SQLite (clientes, posts, uso, sessões)
- `tests/` — pytest mock

Rodar: `uvicorn app.main:app --port 8001`. Testes: `python -m pytest tests/ -q`.
