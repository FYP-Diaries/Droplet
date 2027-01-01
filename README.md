# 💧 Droplet — Visual AI Agentic Workflow Builder

&gt; **A No-Code Visual Automation Platform Powered by AI Agents, RAG, and Server-Side Execution.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Status: In Development](https://img.shields.io/badge/Status-In%20Development-yellow.svg)]()
[![Stack: React + FastAPI + Supabase](https://img.shields.io/badge/Stack-React%20%2B%20FastAPI%20%2B%20Supabase-green.svg)]()

---

## 📌 Project Overview

**Droplet** is an intuitive, web-based, no-code visual workflow builder designed to democratize AI automation for non-technical users. Existing platforms like Zapier, n8n, and Flowise often demand technical setup, JSON configuration, or code writing. 

Droplet bridges this gap by providing:
1. **Interactive Visual Canvas**: Drag-and-drop workflow design using custom nodes and edges.
2. **Form-Based Node Configuration**: Zero raw code—configure node actions, triggers, and parameters exclusively through dynamic side drawers.
3. **Server-Side Execution Engine**: Independent, graph-parsed sequential and conditional execution running asynchronously on the server.
4. **Native RAG Integration**: Attach PDF/DOCX documents to AI nodes using `Supabase pgvector` embeddings for grounded document querying.
5. **System Onboarding SLM**: Built-in Small Language Model assistant to guide setup and diagnose workflow execution errors in plain English.

---

## 🏗️ Architecture &amp; Core Modules

The platform is divided into **10 core functional modules**:

```

[ Visual Canvas ] ──► [ Form Config Drawer ] ──► [ Workflow Engine ] ──► [ Integrations (Slack/Notion) ] │ │ ▼ ▼ [ System Onboarding SLM ] [ Supabase Postgres + pgvector ]

```

| Module ID | Module Name | Primary Responsibility |
| :--- | :--- | :--- |
| **Module I** | Visual Canvas &amp; Graph Editor | **Ifra Ahmed** |
| **Module II** | Form-Based Node Drawer UX | **Fayzan Mahmood** |
| **Module III** | Server-Side Execution Engine | **Ifra Ahmed** |
| **Module IV** | OAuth Integration Layer (Slack, Notion, Google) | **Fayzan Mahmood** |
| **Module V** | AI Agent &amp; RAG Vector Pipeline | **Fayzan &amp; Ifra** |
| **Module VI** | User Auth &amp; Access Control | **Fayzan &amp; Ifra** |
| **Module VII** | Data Persistence &amp; Supabase Schema | **Ifra Ahmed** |
| **Module VIII**| Fine-Tuned System Onboarding SLM | **Fayzan &amp; Ifra** |
| **Module IX** | Execution Monitoring &amp; Activity Logs | **Fayzan Mahmood** |
| **Module X** | Cloud Infrastructure &amp; CI/CD Deployment | **Fayzan &amp; Ifra** |

---

## 🗂️ Where things are

```
backend/app/
  main.py               starts the API and adds every router
  api/                  HTTP routes: auth, workflows, execution (validate, run), templates, node_types, connectors
  core/                 config and limits, database clients, login-token check, token encryption, error shape
  models/               request and response shapes (Pydantic)
  services/
    node_catalogue.py   every step type as data (fields, outputs, exits)
    node_config.py      form rules, shared by the form and the validator
    error_catalogue.py  the 10 plain error categories and their fixes
    connectors/         one folder per app (manifest.py and actions.py) for all 12 apps: Gmail,
                        Google Calendar, Drive, Sheets, Docs, Classroom, Microsoft Teams, Slack,
                        Notion, Discord, Trello, GitHub; custom.py for a department's own app
    engine/             graph, validation, chips, If / Else, For each, AI Agent, runner, run queue,
                        schedules, app_triggers (starts from new emails, rows and events)
  templates/            starter workflows: everyday.json and education.json (JSON)
  kb/                   help pages: the Help page and the assistant read these
backend/tests/          pytest suite

frontend/src/
  App.jsx               routes
  pages/                one file per screen; pages/dev/ holds dev-only previews
  components/
    canvas/             the editor canvas, toolbar, palette, wires, run splash
    nodes/              StepNode.jsx (the step card) and kinds.jsx (the five step kinds)
    drawers/            the right-panel settings form and its field types
    editor/             the bottom guide bar
    layout/ ui/ auth/   app frame, shared UI pieces, sign-up and login parts
  store/                workflowStore.js, the editor's state
  services/             calls to the backend and Supabase
  lib/                  small helpers (problems, apps, onboarding, field checks)
docs/                   app-setup.md (each app's sign-in), connectors.md (adding an app),
                        deploy.md (going live), portal-demo.md (the portal rehearsal),
                        security.md (who can see what, and the live database check)
training/               dataset, fine-tuning and evaluation for the assistant (see training/README.md)
portal/main.py          the mock Demo University Portal (IT tickets, CS assignments,
                        Humanities events) used to show custom department apps
```

---

## 🛠️ Tech Stack

* **Frontend**: React.js, React Flow, Tailwind CSS, Lucide Icons
* **Backend Engine**: Python (FastAPI) / Node.js
* **Database &amp; Auth**: PostgreSQL via Supabase (JSONB payloads + `pgvector` for RAG)
* **AI &amp; Embeddings**: Fine-Tuned SLM, LangChain / LlamaIndex, OpenAI / HuggingFace Embeddings
* **OAuth Integrations**: Slack API, Notion API, Google Workspace API, Trello API

---

## 🚀 Getting Started (Local Development)

### Prerequisites

- Node.js 20.19+ (or 22.12+)
- Python 3.11+
- A Supabase project for authentication and data storage

The `.env.example` files currently present in this workspace appear to contain credential-looking values. Do not copy or reuse those values. Create local `.env` files with credentials from your own Supabase project, and rotate any credentials that have been exposed.

### 1. Configure and start the backend (Windows PowerShell)

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create `backend\.env` with your own Supabase project values:

```text
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_ANON_KEY=<your-publishable-or-anon-key>
SUPABASE_SERVICE_ROLE_KEY=<your-service-role-key>
```

Then start the API:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The API and health check will be available at `http://localhost:8000` and `http://localhost:8000/health`.

### 2. Configure and start the frontend

In another PowerShell terminal:

```powershell
cd frontend
npm.cmd ci
```

Create `frontend\.env` with the same Supabase project URL and its publishable/anon key:

```text
VITE_SUPABASE_URL=https://<project-ref>.supabase.co
VITE_SUPABASE_ANON_KEY=<your-publishable-or-anon-key>
VITE_API_URL=http://localhost:8000
```

Start Vite:

```powershell
npm.cmd run dev
```

Open the URL Vite prints (normally `http://localhost:5173`). Keep both terminal windows running while using the app.

### 3. Demo University Portal (optional, for the department demo)

A small stand-in for a department's own software. From the repo folder, in a third terminal (the backend's venv has everything it needs):

```powershell
backend\venv\Scripts\activate
uvicorn portal.main:app --port 8100
```

Its actions are at `http://localhost:8100/openapi.json`; sign in with the header `X-API-Key: demo-portal-key` or with OAuth (client id `droplet`, secret `demo-portal-secret`). To have it start workflows, set `DROPLET_EVENT_URL` (the custom app's event address in Droplet) and `DROPLET_EVENT_SECRET` before starting it. On one machine, also set `ALLOW_LOCAL_CUSTOM_APPS=true` in `backend\.env`.

---

## 👥 Project Team &amp; Supervision

* **Student Team**:
  * **Fayzan Mahmood** (Registration No: CIIT/FA23-BCS-046)
  * **Ifra Ahmed** (Registration No: CIIT/FA23-BCS-171)
* **Supervised By**: **Ms. Maha Rasheed**
* **Department**: Department of Computer Science, COMSATS University Islamabad (CUI)

---

## 📄 License

This project is developed as a Bachelor's Final Year Project (FYP) under COMSATS University Islamabad guidelines.

---