# A2A-MCP Banking Email Pipeline

A multi-agent system that ingests customer emails, classifies them, and routes
each one to the right banking specialist for processing and persistence. Built
on Google ADK + the A2A (Agent-to-Agent) protocol with MCP (Model Context
Protocol) for tool discovery, and MongoDB for ticket storage.

## Architecture

```
                       ┌──────────────────────┐
                       │   Host Agent (10022) │
                       │  Orchestrator / CLI  │
                       └──────────┬───────────┘
                                  │
                                  ▼
                  ┌──────────────────────────┐
                  │ Email Receiver (10025)   │
                  └──────────┬───────────────┘
                             │
                             ▼
                  ┌──────────────────────────┐
                  │ Email Categorizer (10026)│
                  │  Classifies into 1 of 5  │
                  └──────────┬───────────────┘
              ┌──────────────┼──────────────┬──────────────┬──────────────┐
              ▼              ▼              ▼              ▼              ▼
        ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────────┐
        │ Credit   │   │ Fraud    │   │ FAQ      │   │ Loan     │   │ Banking      │
        │ App      │   │ Reporting│   │          │   │ Inquiry  │   │ Support      │
        │ (10027)  │   │ (10028)  │   │ (10029)  │   │ (10030)  │   │ (10031)      │
        └────┬─────┘   └────┬─────┘   └────┬─────┘   └────┬─────┘   └──────┬───────┘
             └──────────────┴──────────────┼──────────────┴────────────────┘
                                           ▼
                                   ┌────────────────┐
                                   │  MongoDB API   │
                                   │  (FastAPI:9000)│
                                   └────────────────┘
```

Each specialist exposes a Model Context Protocol descriptor at
`/.well-known/model-context.json` on its dedicated MCP port so the
orchestrator and the categorizer can discover capabilities dynamically
instead of hard-coding routes.

## Port map

| Component             | A2A port | MCP port |
| --------------------- | -------- | -------- |
| Host Agent            | 10022    | 11000    |
| Email Receiver        | 10025    | 12000    |
| Email Categorizer     | 10026    | 12001    |
| Credit Application    | 10027    | 12002    |
| Fraud Reporting       | 10028    | 12003    |
| FAQ                   | 10029    | 12004    |
| Loan Inquiry          | 10030    | 12005    |
| Banking Support       | 10031    | 12006    |
| MongoDB ticket API    |  9000    |   —      |

## Setup

```bash
# 1. Create and activate a virtualenv (recommended)
python -m venv venv
venv\Scripts\activate          # Windows PowerShell
# source venv/bin/activate     # macOS / Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env           # then edit .env
# Required keys:
#   OPENROUTER_API_KEY
#   MONGO_URI
```

## Running

Start the MongoDB-backed ticket API in one terminal:

```bash
python db/server.py            # listens on 127.0.0.1:9000
```

(Optional one-time) seed sample data:

```bash
python db/seed_data.py
```

Launch the full agent fleet in a second terminal:

```bash
python main.py
```

`main.py` boots all 8 agent servers in background threads, registers them
with the shared A2A client, runs a batch over `email_dataset.json`, and then
drops you into an interactive Host Agent prompt.

## Project layout

```
a2a_mcp/
├── agents/                     # ADK agent definitions + per-agent MCP servers
│   ├── host_agent/
│   ├── Email_Reciever_Agent/
│   ├── Email_categorizer_agent/
│   ├── credit_application_agent/
│   ├── fraud_agent/
│   ├── faq_agent/
│   ├── loan_inquiry_agent/
│   └── banking_support_agent/
├── servers/                    # A2A server wrappers for every agent
├── clients/a2a_tool_client.py  # Shared A2A client (discovery + create_task)
├── db/
│   ├── server.py               # FastAPI ticket API (MongoDB)
│   └── seed_data.py            # Faker-based seed script
├── email_dataset*.json         # Test corpora
├── experiments/                # Experiment harnesses
├── performance_comparison/     # Latency / throughput notebooks
├── main.py                     # Entry point
├── requirements.txt
└── .env.example
```

## Notes

- `.env` is git-ignored; only `.env.example` is committed.
- Each specialist agent persists its result through the FastAPI layer at
  port 9000, into a dedicated MongoDB collection
  (`credit_applications`, `fraud_reports`, `faq_tickets`, `loan_tickets`,
  `support_tickets`).
- Agents use OpenRouter as the LLM gateway via LiteLLM
  (`meta-llama/llama-8b-instruct` by default).
