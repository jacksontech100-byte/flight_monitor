# ✈️🏨 Travel Deal Agent — Brasil

Sistema de monitoramento de **passagens aéreas e hotéis** no Brasil com um **agente
de análise de oportunidades**: ele compara preços contra o histórico, identifica o
que está **abaixo do valor médio** e explica *por que* vale a pena comprar.
Interface web multiusuário e notificações via E-mail, Telegram e WhatsApp.

> Evolução do antigo *Flight Monitor Brasil* — agora cobre hospedagem e troca a
> regra fixa de "promoção" por um agente híbrido (estatística + LLM).

---

## 🎯 Ideia central

O usuário cadastra **o que quer monitorar** (uma rota aérea ou uma estadia numa
cidade). O sistema busca preços periodicamente em várias fontes e o **agente de
oportunidades** decide, para cada preço encontrado:

1. **Está abaixo da média histórica?** — camada estatística (percentil, z-score, tendência).
2. **É realmente uma boa compra?** — um LLM avalia o contexto (antecedência da viagem,
   sazonalidade, força do desconto) e devolve um **score 0–100**, uma **classificação**
   (`imperdível` / `boa` / `razoável` / `ignorar`) e uma **justificativa em texto**.
3. Só oportunidades acima do score mínimo geram **notificação**.

---

## 🤖 Como funciona o agente (híbrido, sobre o Agno)

```
Preços coletados ──▶ Camada estatística ──▶ Candidatos ──▶ Agente Agno ──▶ Oportunidades
                     (analisador.py)        (≤ percentil   (agente.py +     (score +
                                             ou z-score)    Agno + LLM)      justificativa)
```

O agente é construído sobre o framework **[Agno](https://github.com/agno-agi/agno)**,
que cuida da conversa com o LLM e da **saída estruturada**.

- **Camada estatística (`app/agent/analisador.py`)** — para cada rota/destino calcula,
  sobre as últimas *N* amostras: média, mediana, desvio-padrão, mínimo histórico,
  **percentil do preço atual**, **z-score** e **tendência** (preço subindo/caindo).
  Filtra os candidatos baratos sem custo de API.
- **Agente (`app/agent/agente.py`)** — monta um prompt com as estatísticas + contexto
  da viagem e usa o Agno para obter uma `AnaliseSaida` validada por Pydantic
  (`score`, `classificacao`, `justificativa`). Só os candidatos chegam aqui.
- **Modelo plugável (`app/agent/agno_factory.py`)** — o Agno abstrai o provider;
  basta trocar `AGENT_PROVIDER`:

  | Provider           | Classe Agno                   | Credencial              | Observação                  |
  |--------------------|-------------------------------|-------------------------|-----------------------------|
  | `gemini` (padrão)  | `agno.models.google.Gemini`   | `GEMINI_API_KEY`        | Gemini 2.x                  |
  | `anthropic`        | `agno.models.anthropic.Claude`| `ANTHROPIC_API_KEY`     | Claude 4.x                  |
  | `openai`           | `agno.models.openai.OpenAIChat`| `OPENAI_API_KEY`       | GPT-4o / o-series           |
  | `ollama`           | `agno.models.ollama.Ollama`   | — (`OLLAMA_BASE_URL`)   | 100% local, sem custo de API|

- **Fallback resiliente** — se o Agno/LLM falhar (sem credencial, timeout, erro de
  API) ou `AGENT_ENABLED=false`, o agente usa um **score puramente estatístico**;
  o pipeline de busca nunca quebra por causa do LLM.

---

## ⚙️ Painel de configuração

Todo o agente é configurável em runtime por um **painel administrativo** — sem
editar código nem refazer deploy. A configuração vive no banco; o `.env` serve
apenas de *seed* inicial e fallback.

Acesse em **`/painel`** (restrito a administradores). O primeiro usuário
registrado é promovido a admin automaticamente no primeiro start.

| Seção | O que configura |
|-------|-----------------|
| **LLMs** | Provider, modelo, API key, temperatura, timeout |
| **Prompts** | Texto das instruções do agente |
| **Agentes** | LLM + prompt + tools + parâmetros (ex.: `min_score`) |
| **Tools** | Liga/desliga e parametriza as tools registradas no código |
| **Workflows** | Encadeia agentes em etapas sequenciais |

- **Tools** são funções Python registradas em `app/agent/tools/` — o painel
  apenas as ativa e parametriza (não é possível, nem seguro, escrever código de
  tool por um painel web).
- Um **workflow ativo** tem prioridade: o agente roda as etapas em sequência, a
  saída de uma alimentando a próxima. Sem workflow ativo, usa o agente único ativo.

---

## 📋 Funcionalidades

- **Interface web multiusuário** com HTMX + AlpineJS + Tailwind CSS
- **Autenticação JWT** com registro, login e sessões via cookies HttpOnly
- **Dashboard pessoal** com estatísticas e agendamentos
- **Agendamentos de passagens** (busca imediata ou recorrente)
- **Destinos de hotel monitorados** com janela de check-in configurável
- **Busca de voos** via Google Flights (biblioteca `fast-flights`) — fonte única.
  Frequência mínima de **3 horas** (180 min), em múltiplos de 3h
- **Busca multi-fonte de hotéis** por scraping gratuito (Booking, Google Hotels,
  Trivago, Decolar) com módulo anti-bot
- **Agente de oportunidades** híbrido (estatística + LLM via Agno) que analisa
  passagens *e* hotéis, atribui `score` e gera uma justificativa
- **Painel de configuração** (admin) — LLMs, prompts, tools, agentes e workflows
  totalmente editáveis em runtime, sem deploy
- **Autocomplete de locais** (aeroportos/cidades) nos formulários e filtros
- **Notificações multicanal** (E-mail SMTP, Telegram, WhatsApp) enriquecidas com
  a explicação do agente
- **API REST completa** + tarefas agendadas (Taskiq + Redis) + banco async (PostgreSQL)
- Perfil e preferências de notificação por usuário

---

## 🏗️ Arquitetura-alvo

Itens marcados com 🆕 foram adicionados nesta evolução (hotéis + agente Agno).

```
flight_monitor/
├── app/
│   ├── main.py                # FastAPI app
│   ├── config.py              # Configurações (.env)
│   ├── database.py            # Sessão async SQLAlchemy
│   ├── dependencies.py        # Injeção de dependências (auth middleware)
│   ├── models/                # Modelos SQLAlchemy
│   │   ├── base.py
│   │   ├── rota.py            # Rotas aéreas monitoradas
│   │   ├── passagem.py        # Passagens encontradas
│   │   ├── usuario.py
│   │   ├── agendamento.py     # Agendamentos de passagens
│   │   ├── destino.py         # 🆕 Destinos de hotel monitorados
│   │   ├── hotel.py           # 🆕 Ofertas de hotel encontradas
│   │   ├── oportunidade.py    # 🆕 Resultado da análise do agente
│   │   └── configuracao.py    # 🆕 Config editável: LLM, prompt, tool, agente, workflow
│   ├── schemas/               # Schemas Pydantic (+ 🆕 hotel, destino, oportunidade)
│   ├── api/                   # Routers FastAPI
│   │   ├── auth.py
│   │   ├── agendamentos.py
│   │   ├── pages.py
│   │   ├── rotas.py
│   │   ├── passagens.py
│   │   ├── usuarios.py
│   │   ├── webhooks.py
│   │   ├── destinos.py        # 🆕 CRUD destinos de hotel
│   │   ├── hoteis.py          # 🆕 Consulta de ofertas de hotel
│   │   ├── oportunidades.py   # 🆕 Oportunidades analisadas (voos + hotéis)
│   │   ├── locais.py          # 🆕 Autocomplete de aeroportos/cidades
│   │   └── config.py          # 🆕 CRUD do painel (admin) — LLM/prompt/agente/...
│   ├── services/              # Lógica de negócio
│   │   ├── auth_service.py
│   │   ├── email_service.py
│   │   ├── rota_service.py
│   │   ├── passagem_service.py
│   │   ├── usuario_service.py
│   │   ├── notificacao_service.py
│   │   ├── destino_service.py     # 🆕
│   │   ├── hotel_service.py       # 🆕
│   │   ├── oportunidade_service.py# 🆕 persiste/consulta análises do agente
│   │   ├── analise_service.py     # 🆕 liga as buscas ao agente
│   │   ├── locais_service.py      # 🆕 autocomplete (TravelPayouts + fallback)
│   │   └── config_service.py      # 🆕 resolve a config do agente + seed inicial
│   ├── agent/                 # 🆕 Agente de análise de oportunidades
│   │   ├── analisador.py      # 🆕 Camada estatística (percentil, z-score, tendência)
│   │   ├── agente.py          # 🆕 Orquestrador híbrido (estatística → Agno)
│   │   ├── agno_factory.py    # 🆕 Monta o Agent do Agno a partir da config do banco
│   │   ├── workflow.py        # 🆕 Runner de workflow sequencial de agentes
│   │   ├── prompts.py         # 🆕 Instruções do agente
│   │   ├── schemas.py         # 🆕 Entrada/saída da análise (inclui AnaliseSaida)
│   │   └── tools/             # 🆕 Registro de tools (funções) dos agentes
│   ├── scrapers/              # Web scraping
│   │   ├── base.py            # Base de scrapers de voos (usa anti_bot)
│   │   ├── travelpayouts.py   # 🆕 Preços de voo reais (API gratuita TravelPayouts)
│   │   ├── google_flights.py
│   │   ├── decolar.py
│   │   ├── manager.py
│   │   ├── anti_bot.py        # 🆕 Headers de navegador, atrasos, retry, Playwright
│   │   └── hoteis/            # 🆕 Scrapers de hotéis (scraping gratuito)
│   │       ├── base.py        # 🆕 BaseHotelScraper + parsing JSON-LD
│   │       ├── booking.py     # 🆕
│   │       ├── google_hotels.py# 🆕
│   │       ├── trivago.py     # 🆕
│   │       ├── decolar_hotel.py# 🆕
│   │       └── manager.py     # 🆕 Orquestra fontes em paralelo
│   ├── templates/             # Templates Jinja2 (HTMX + AlpineJS)
│   │   ├── ...                # login, dashboard, agendamentos, profile
│   │   ├── hoteis/list.html   # 🆕 Destinos de hotel monitorados
│   │   ├── oportunidades/list.html  # 🆕 Oportunidades analisadas
│   │   └── painel/            # 🆕 Painel admin (LLMs, prompts, agentes, tools, workflows)
│   └── workers/               # Tarefas agendadas
│       ├── broker.py
│       └── tasks.py           # + 🆕 buscar_hoteis / analisar_oportunidades
├── alembic/                   # Migrações do banco
├── docker-compose.yml         # PostgreSQL + Redis
├── requirements.txt
├── .env.example
└── README.md
```

---

## 🗄️ Modelo de dados (novas tabelas 🆕)

| Tabela            | Papel |
|-------------------|-------|
| `destinos_monitorados` | Configuração de busca de hotel: cidade, janela de check-in/check-out, nº de hóspedes, diária máxima, ativo. Análogo a `rotas_monitoradas`. |
| `ofertas_hotel`   | Oferta encontrada: hotel, cidade, check-in/out, nº de diárias, preço total, preço/diária, estrelas, avaliação, fonte, URL. Análogo a `passagens`. |
| `oportunidades`   | Resultado do agente: `tipo` (`passagem`/`hotel`), referência ao item, `score` 0–100, `classificacao`, `justificativa` (texto do LLM), snapshot das estatísticas, `provider`/`modelo` usados, data. |

A flag `eh_promocao` em `passagens` continua existindo como heurística rápida; a
análise rica passa a viver em `oportunidades`.

---

## 🔍 Detecção de oportunidades — detalhe

### Camada estatística
Para cada novo preço, comparado ao histórico da mesma chave (rota, para voos;
hotel+cidade, para hospedagem):

- **Amostragem correta** das últimas *N* buscas (corrige o bug do `avg` atual).
- Métricas: média, mediana, desvio-padrão, mínimo histórico.
- **Percentil** do preço atual (ex.: "entre os 8% mais baratos já vistos").
- **Z-score** (quantos desvios abaixo da média).
- **Tendência**: regressão simples sobre a data — preço subindo ou caindo.
- É **candidato** se `percentil ≤ OPORTUNIDADE_PERCENTIL_MAX` **ou**
  `z-score ≤ OPORTUNIDADE_ZSCORE_MAX`, com no mínimo `OPORTUNIDADE_MIN_AMOSTRAS`
  de histórico (senão a análise é marcada como "dados insuficientes").

### Camada do agente (Agno)
O candidato + estatísticas + contexto (antecedência, fonte, sazonalidade) são
enviados ao LLM pelo **Agno**, que devolve uma `AnaliseSaida` validada por
Pydantic (`output_schema`) — sem risco de JSON malformado:

```json
{
  "score": 86,
  "classificacao": "imperdivel",
  "justificativa": "Preço 32% abaixo da média e no percentil 6 do histórico; tendência de alta nas últimas semanas — comprar agora."
}
```

Só candidatos com `score ≥ AGENT_MIN_SCORE` viram notificação. Se `AGENT_ENABLED=false`
ou o agente estiver indisponível, o sistema faz *fallback* para um score estatístico.

---

## 🕸️ Scrapers de hotéis (scraping gratuito)

Sem APIs pagas. Cada scraper tenta extrair dados gratuitamente e tem *fallback*
simulado para desenvolvimento (mesmo padrão dos scrapers de voo atuais):

- **Estratégia**: requisição HTTP + parsing de **JSON-LD**/JSON embutido no HTML
  (`selectolax`/BeautifulSoup); para páginas com JS pesado e anti-bot
  (Google Hotels, Booking), uso opcional de **Playwright**.
- **Fontes previstas**: Booking.com, Google Hotels, Trivago, Decolar (hotéis) —
  extensível, configurável via `HOTEL_SCRAPER_FONTES`.
- O `ScraperManager` de hotéis roda as fontes em paralelo, consolida e remove
  duplicatas (mesmo hotel + datas + preço).

> ⚠️ Scraping gratuito é *best-effort*: sites mudam de layout e aplicam anti-bot.
> Cada fonte é isolada — se uma falha, as demais continuam.

---

## 🚀 Instalação e Configuração

### 1. Pré-requisitos
- Python 3.11+
- Docker e Docker Compose
- Git
- (Opcional) Ollama instalado, se for usar o agente local

### 2. Clonar e configurar

```bash
git clone <seu-repo>
cd flight_monitor

python3 -m venv venv
source venv/bin/activate

pip install -r requirements.txt
playwright install chromium   # 🆕 necessário p/ scrapers de hotel com JS

cp .env.example .env
# Edite o .env com suas credenciais
```

### 3. Variáveis de Ambiente (.env)

#### Infra e app
| Variável | Descrição | Exemplo |
|----------|-----------|---------|
| `DATABASE_URL` | URL do PostgreSQL async | `postgresql+asyncpg://user:pass@localhost:5432/db` |
| `REDIS_URL` | URL do Redis | `redis://localhost:6379/0` |
| `APP_SECRET_KEY` | Chave secreta da aplicação | `gerar-chave-aleatória` |
| `JWT_SECRET_KEY` | Chave para assinar tokens JWT | `gerar-chave-aleatória` |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | Expiração do access token (min) | `30` |
| `JWT_REFRESH_TOKEN_EXPIRE_DAYS` | Expiração do refresh token (dias) | `7` |

#### Notificações
| Variável | Descrição | Exemplo |
|----------|-----------|---------|
| `SMTP_HOST` / `SMTP_PORT` | Servidor SMTP | `smtp.gmail.com` / `587` |
| `SMTP_USER` / `SMTP_PASSWORD` | Credenciais SMTP | `seu@email.com` / app password |
| `SMTP_FROM_EMAIL` / `SMTP_USE_TLS` | Remetente / TLS | `seu@email.com` / `true` |
| `TELEGRAM_BOT_TOKEN` | Token do bot Telegram | `123456:ABC-DEF...` |
| `WHATSAPP_API_URL` / `WHATSAPP_API_TOKEN` | API WhatsApp | — |

#### 🆕 Agente de oportunidades
| Variável | Descrição | Exemplo |
|----------|-----------|---------|
| `AGENT_ENABLED` | Liga/desliga o agente LLM | `true` |
| `AGENT_PROVIDER` | Provider: `gemini` / `anthropic` / `openai` / `ollama` | `gemini` |
| `AGENT_MODEL` | Modelo do provider escolhido | `gemini-2.5-flash` |
| `AGENT_MIN_SCORE` | Score mínimo (0–100) para notificar | `70` |
| `AGENT_TIMEOUT_SECONDS` | Timeout por chamada ao LLM | `30` |
| `AGENT_MAX_CANDIDATOS_POR_CICLO` | Teto de chamadas ao LLM por ciclo | `40` |
| `ANTHROPIC_API_KEY` | Credencial Anthropic | — |
| `OPENAI_API_KEY` | Credencial OpenAI | — |
| `GEMINI_API_KEY` | Credencial Google Gemini | — |
| `OLLAMA_BASE_URL` | Endpoint do Ollama local | `http://localhost:11434` |

#### 🆕 Detecção estatística e hotéis
| Variável | Descrição | Exemplo |
|----------|-----------|---------|
| `OPORTUNIDADE_PERCENTIL_MAX` | Candidato se preço ≤ este percentil | `25` |
| `OPORTUNIDADE_ZSCORE_MAX` | Candidato se z-score ≤ este valor | `-1.0` |
| `OPORTUNIDADE_MIN_AMOSTRAS` | Histórico mínimo p/ análise confiável | `10` |
| `HOTEL_SCRAPER_INTERVAL_MINUTES` | Frequência da busca de hotéis | `60` |
| `HOTEL_SCRAPER_FONTES` | Fontes ativas (CSV) | `booking,google_hotels,trivago,decolar` |

A configuração de voos (`SCRAPER_INTERVAL_MINUTES`, `PROMO_THRESHOLD_PERCENT`, etc.)
permanece. A fonte de voos é **única**: Google Flights via `fast-flights`
(`FLIGHT_SCRAPER_FONTES=google_flights`). Toda busca recorrente roda no mínimo a
cada **3 horas** (180 min), sempre em múltiplos de 3h — valores menores são
rejeitados pela API e pelo formulário.

### 4. Subir PostgreSQL e Redis

```bash
docker compose up -d
```

### 5. Migrações do banco

```bash
alembic revision --autogenerate -m "hoteis e oportunidades"
alembic upgrade head
```

### 6. Iniciar a API

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- **Interface web**: http://localhost:8000/login
- **API docs**: http://localhost:8000/docs

### 7. Iniciar o Worker (tarefas agendadas)

```bash
taskiq worker app.workers.tasks:broker
taskiq scheduler app.workers.tasks:scheduler
```

---

## 🚀 Deploy em VM com Docker Compose

O `docker-compose.yml` sobe a stack inteira: **postgres**, **redis**, **api**
(roda `alembic upgrade head` no start), **worker** e **scheduler**. Não é
preciso instalar Python nem dependências na VM — só Docker.

```bash
# 1. Na VM, instale o Docker Engine + plugin compose
curl -fsSL https://get.docker.com | sh

# 2. Clone o projeto e entre na pasta
git clone <repo> flight_monitor && cd flight_monitor

# 3. Crie o .env a partir do exemplo e ajuste os segredos
cp .env.example .env
#   defina ao menos: APP_SECRET_KEY, JWT_SECRET_KEY, GEMINI_API_KEY,
#   POSTGRES_PASSWORD (e SMTP/Telegram se for notificar)

# 4. Suba tudo em segundo plano (build na primeira vez)
docker compose up -d --build

# 5. Acompanhe os logs
docker compose logs -f api worker scheduler
```

- A API fica em `http://<IP_DA_VM>:8000` — coloque atrás de um reverse proxy
  (Nginx/Caddy) com TLS para produção. **Postgres e Redis só escutam em
  `127.0.0.1`** dentro da VM, nunca expostos à internet.
- Migrações rodam automaticamente no start do serviço `api`.
- A busca de voos (`fast-flights`) é HTTP puro (sem navegador); o Chromium só é
  instalado na imagem do `worker` para o scraping de hotéis.
- Atualizar após um novo commit: `git pull && docker compose up -d --build`.

---

## 🌐 Interface Web

| Rota | Descrição | Status |
|------|-----------|--------|
| `/register`, `/login` | Cadastro e login | ✅ |
| `/dashboard` | Estatísticas e itens recentes | ✅ |
| `/profile` | Perfil e preferências de notificação | ✅ |
| `/agendamentos` | Agendamentos de passagens | ✅ |
| `/hoteis` | Destinos de hotel monitorados | 🆕 |
| `/oportunidades` | Oportunidades analisadas (voos + hotéis) com score e justificativa | 🆕 |

---

## 📡 Endpoints da API

### Autenticação ✅
`POST /api/v1/auth/register` · `login` · `logout` · `refresh` ·
`GET /api/v1/auth/me` · `PUT /api/v1/auth/profile`

### Passagens e rotas ✅
`/api/v1/agendamentos/*` · `/api/v1/rotas/*` ·
`GET /api/v1/passagens/` · `GET /api/v1/passagens/promocoes`

### 🆕 Hotéis
| Método | Endpoint | Descrição |
|--------|----------|-----------|
| GET/POST | `/api/v1/destinos/` | Listar / criar destinos de hotel monitorados |
| PATCH/DELETE | `/api/v1/destinos/{id}` | Atualizar / remover destino |
| GET | `/api/v1/hoteis/` | Listar ofertas de hotel com filtros |

### 🆕 Oportunidades
| Método | Endpoint | Descrição |
|--------|----------|-----------|
| GET | `/api/v1/oportunidades/` | Oportunidades analisadas (filtra por tipo, score, busca) |
| GET | `/api/v1/oportunidades/{id}` | Detalhe com estatísticas e justificativa do agente |

### 🆕 Locais (autocomplete)
| Método | Endpoint | Descrição |
|--------|----------|-----------|
| GET | `/api/v1/locais/aeroportos?q=` | Autocomplete de aeroportos |
| GET | `/api/v1/locais/cidades?q=` | Autocomplete de cidades |

### 🆕 Configuração — painel admin
`/api/v1/config/{llms,prompts,agentes,workflows}` (GET/POST/PATCH/DELETE) ·
`/api/v1/config/tools` (GET/PATCH) — **todos exigem usuário administrador**.

---

## ✅ O que foi implementado nesta evolução

1. **Correções de base** — `salvar_passagens` agora aceita buscas sem rota
   (agendamentos); `obter_preco_medio` usa subconsulta das N últimas amostras.
2. **Camada estatística** (`app/agent/analisador.py`) — percentil, z-score,
   tendência e triagem de candidatos.
3. **Agente sobre o Agno** — `agno_factory.py` monta o `Agent` com o provider
   escolhido; `agente.py` orquestra triagem → Agno → veredito, com fallback.
4. **Modelo, serviço e API de `Oportunidade`** + task `analisar_oportunidades`.
5. **Domínio de hotéis** — modelos `destino`/`hotel`, scrapers gratuitos com
   módulo anti-bot, serviços, API e task `buscar_hoteis_todos_destinos`.
6. **Análise unificada** — o agente cobre passagens e hotéis pela mesma tabela.
7. **UI** — páginas `/hoteis` e `/oportunidades`; notificações com a justificativa.
8. **Autocomplete de locais** — serviço TravelPayouts + fallback local, aplicado
   nos formulários e filtros.
9. **Painel de configuração** (admin) — LLMs, prompts, tools, agentes e workflows
   editáveis em runtime; a config do agente passou do `.env` para o banco
   (com seed automático). Tools como registro de código.
10. **Migrações Alembic** — `a1b2c3d4e5f6` (hotéis/oportunidades) e
    `b2c3d4e5f6a7` (painel de configuração).

### Próximos passos sugeridos
- Testes `pytest` para o analisador, o agente (Agno mockado) e os scrapers.
- Endurecer o scraping real de hotéis (seletores por fonte, paginação).
- Detalhe individual da oportunidade (`/oportunidades/{id}`) na UI.

---

## 🔒 Segurança

- Senhas hashadas com bcrypt
- JWT com tokens de curta (access) e longa (refresh) duração
- Cookies HttpOnly + SameSite=Lax (proteção CSRF)
- Middleware de autenticação nas rotas protegidas
- Validação de entrada com Pydantic
- Chaves de API de LLM lidas apenas do `.env`, nunca versionadas

---

## 🤖 Telegram & 📱 WhatsApp

- **Telegram**: crie um bot via [@BotFather](https://t.me/BotFather), copie o token
  para `TELEGRAM_BOT_TOKEN` e configure o webhook para `/api/v1/webhooks/telegram`.
- **WhatsApp**: suporta Meta Cloud API, Evolution API e Z-API via
  `WHATSAPP_API_URL` / `WHATSAPP_API_TOKEN`.

---

## 📄 Licença

MIT
