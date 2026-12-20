# Arqvia Agentes

Plataforma de agentes de IA no WhatsApp oficial da empresa, da
**Arqvia Tecnologia**: atende, qualifica, agenda e cobra, 24h, com
persona humanizada — e painel para o cliente acompanhar conversas,
leads e agendamentos. Um motor só, vários segmentos: clínica agenda
avaliação, imobiliária qualifica e agenda visita, financeiro cobra
boleto.

Modelo comercial: implantação + mensalidade por empresa.

## Funcionalidades

- **Atende humanizado** no WhatsApp oficial: persona com nome, frases
  curtas, "digitando...", chama pelo nome, quebra resposta longa em
  mensagens curtas.
- **Qualifica leads** e registra no CRM, sem duplicar contato.
- **Agenda horários reais** via ferramenta: nunca oferece horário que
  não veio da agenda e nunca confirma sem sucesso do agendamento
  (trava no código).
- **Cobra e lembra**: vencimento, segunda via e promessa de pagamento
  (evolução do motor atual).
- **Transfere para humano** quando o caso pede: o bot para de responder
  e a conversa fica registrada para a equipe.
- **Painel do cliente** (em construção): conversas, leads,
  agendamentos e configuração do agente, com parede entre clientes —
  cada empresa vê só os dados dela (LGPD).
- **Segurança**: chaves só em variável de ambiente, assinatura do
  webhook validada, aviso de privacidade na primeira mensagem.

## Estado atual

O motor do agente (`agente-sdr/`) já funcionou em teste real no
WhatsApp (número de teste da Meta, 19/12/2026), com persona
humanizada, agenda por tool calling, CRM em SQLite, transferência
para humano e 29 testes automatizados.

## Como rodar em mock (sem custo)

Sem nenhuma chave no `.env`, tudo roda em modo mock: sem rede, sem
gasto de API.

```bash
cd agente-sdr
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# http://localhost:8000/docs — teste pelo POST /teste
```

Windows: dois cliques em `agente-sdr/iniciar.bat`.

## Testes

```bash
cd agente-sdr
pip install pytest
python -m pytest tests/ -v
```

**Os testes não gastam API**: rodam 100% em modo mock, sem chamar a
Model API da Meta nem a Graph API do WhatsApp.

## Estrutura

```
ARQVIA/
├── agente-sdr/   # motor do agente (FastAPI) — ver agente-sdr/README.md
│   ├── app/      # webhook, conversa, CRM, LLM, WhatsApp, voz
│   ├── prompts/  # persona e aviso de privacidade (editáveis)
│   └── tests/    # pytest em mock
└── docs/         # plano de produto e imagens do conceito/telas
```

Detalhes de variáveis de ambiente, regras e próximos passos em
[`agente-sdr/README.md`](agente-sdr/README.md) e
[`agente-sdr/CLAUDE.md`](agente-sdr/CLAUDE.md).
