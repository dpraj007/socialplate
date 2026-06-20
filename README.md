<div align="center">

# 🍽️ SocialPlate

### An AI-powered social dining platform — discover venues, match with compatible people, and book together, all driven by a hybrid recommendation engine and autonomous agents.

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-async-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PyTorch](https://img.shields.io/badge/PyTorch-LightGCN-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)](https://react.dev/)
[![Next.js](https://img.shields.io/badge/Next.js-PWA-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](#-contributing)

</div>

---

## ✨ What is SocialPlate?

SocialPlate is a full-stack platform that turns "where should we eat tonight?" into an intelligent, social, automated experience. It blends **explainable rule-based scoring** with a **Graph Neural Network**, coordinates outcomes through **autonomous AI agents**, streams everything in **real time**, and ships with a **live simulation engine** so the whole system can be demoed end-to-end without a single real user.

> 🧠 **Hybrid intelligence** · 🤖 **4 autonomous agents** · 🛰️ **real-time streaming** · 🎙️ **voice control** · 🗺️ **spatial + social graph** · 🧪 **simulation at 1×–100×**

---

## 🏛️ System Architecture

```mermaid
flowchart TB
    subgraph Clients["🖥️ Client Surfaces"]
        UA["User App<br/>(Next.js PWA)"]
        AD["Admin Dashboard<br/>(React + Vite)"]
        VC["🎙️ Voice Interface<br/>(Qwen Omni)"]
    end

    subgraph API["⚡ FastAPI Backend (async)"]
        RT["REST API /api/v1"]
        ST["Streaming Layer<br/>SSE · WebSocket"]
    end

    subgraph Agents["🤖 Autonomous Agents"]
        RA["Recommendation Agent"]
        BA["Booking Agent"]
        SA["Simulator Agent"]
        VA["Voice Agent"]
    end

    subgraph Engine["🧠 Recommendation Engine"]
        RB["Rule-based Scoring<br/>spatial · social · context"]
        GNN["LightGCN GNN<br/>(PyTorch Geometric)"]
        BLEND["Hybrid Blend<br/>70% rules + 30% GNN"]
    end

    subgraph Data["💾 Persistence & Streaming"]
        DB[("SQLite / PostgreSQL<br/>SQLAlchemy 2.0")]
        REDIS[("Redis Streams<br/>in-memory fallback")]
    end

    UA & AD & VC --> RT
    UA & AD <--> ST
    RT --> Agents
    RA --> Engine
    RB --> BLEND
    GNN --> BLEND
    Agents --> DB
    ST <--> REDIS
    GNN -.trains on.-> DB
    BLEND --> RA
```

---

## 🧠 The Recommendation Engine

A two-track engine that stays **interpretable** while still **learning** from behaviour. Rule-based scores explain *why*; the GNN captures latent social and preference signals.

```mermaid
flowchart LR
    U(["👤 User + context<br/>time · location · weather"]) --> CTX[Analyze context]
    CTX --> RULE["📐 Rule score<br/>distance · price · rating<br/>cuisine · popularity · trending"]
    CTX --> GNN["🕸️ LightGCN score<br/>user–venue + friendship graph"]
    RULE --> MIX{{"⚖️ Blend<br/>0.7·rule + 0.3·gnn"}}
    GNN --> MIX
    MIX --> RANK["🏆 Ranked venues"]
    RANK --> EXP["💬 LLM explanation<br/>(templated fallback)"]
    EXP --> OUT(["✅ Personalized feed"])
```

| Track | Technique | Signals |
|-------|-----------|---------|
| **Spatial** | Haversine distance, group centroid optimization | proximity, radius filtering, multi-user gatherings |
| **Social** | Jaccard similarity, mutual-connection scoring | friend network, shared interests, openness to new people |
| **Contextual** | Temporal + weather modeling | meal period, weekday/weekend, trending, price fit |
| **Learned** | **LightGCN** — 64-d embeddings, 3 layers, BPR loss | user–venue interactions + friendship-graph propagation |

> **Hybrid score** = `0.7 × rule_score + 0.3 × gnn_score`, with graceful fallback to pure rule-based when no trained model is present.

---

## 🤖 Autonomous Agents

```mermaid
mindmap
  root((SocialPlate<br/>Agents))
    Recommendation
      context analysis
      hybrid scoring
      explanation generation
      interaction logging
    Booking
      reservation creation
      group coordination
      invitations
      status tracking
    Simulator
      7 personas
      behavior modeling
      action generation
    Voice
      speech-to-speech
      intent classification
      hands-free booking
```

- **🎯 Recommendation Agent** — orchestrates context analysis → scoring → event publishing → natural-language explanations.
- **📅 Booking Agent** — automated reservations, group booking coordination, invitation flows, confirmation codes, status lifecycle.
- **🎭 Simulator Agent** — 7 user archetypes (Social Butterfly, Foodie Explorer, Routine Regular, Event Organizer, Spontaneous Diner, Busy Professional, Budget Conscious) generating realistic activity.
- **🎙️ Voice Agent** — Qwen Omni speech-to-speech with intent classification for hands-free discovery and booking.

---

## 🛰️ Real-Time Streaming & Simulation

Every action flows through a streaming bus (Redis Streams, with a zero-dependency in-memory fallback) over **SSE / WebSocket** channels: `user_actions`, `recommendations`, `bookings`, `social`, `system`, `metrics`, `simulation`.

The **simulation engine** brings the platform to life for demos and load testing:

| Scenario | Behaviour |
|----------|-----------|
| 🌤️ Normal Day | baseline activity patterns |
| 🍜 Lunch Rush | booking surge 11:30 AM–1:30 PM |
| 🌃 Friday Night | social interaction spike |
| 🥐 Weekend Brunch | leisurely group formation |
| 🎵 Concert Night | event-driven recommendations |

Controls: **start / pause / resume / stop / reset**, adjustable **1×–100× speed**, live metrics streaming to the dashboard.

---

## 🧰 Tech Stack

<table>
<tr><td valign="top" width="50%">

**Backend & ML**
- FastAPI (async) + Uvicorn
- SQLAlchemy 2.0 (async ORM)
- Pydantic v2 validation
- PyTorch + PyTorch Geometric (LightGCN)
- Redis Streams (in-memory fallback)
- LangGraph-ready agent architecture
- OpenRouter LLM integration

</td><td valign="top" width="50%">

**Frontend**
- React 18 + TypeScript (Admin Dashboard)
- Next.js PWA (User App)
- Tailwind CSS
- Recharts (data viz)
- Zustand (state)
- Vite (build)
- Web Audio API (voice)

</td></tr>
</table>

---

## 🗺️ API Surface (`/api/v1`)

| Domain | Endpoints |
|--------|-----------|
| **Recommendations** | `GET /recommendations/{user_id}` · `/venues` · `/people` · `POST /interest` · `GET /group/{user_ids}` |
| **Bookings** | list/get · `POST /{user_id}/create` · cancel · auto-book by venue |
| **Simulation** | start · pause · resume · stop · reset · speed · scenario · state · metrics |
| **Admin / Streaming** | stats · SSE subscribe (per/all channel) · history · seed · reset |
| **GNN** | `POST /admin/gnn/train` · `GET /admin/gnn/status` |

---

## 🚀 Getting Started

### Prerequisites
`Python 3.10+` · `Node.js 18+` · Redis *(optional — in-memory fallback)* · PyTorch *(optional — for GNN training)*

### 1️⃣ Backend
```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # add your OpenRouter / Qwen keys (optional)
uvicorn app.main:app --reload --port 8000
```

### 2️⃣ Admin Dashboard
```bash
cd frontend
npm install
npm run dev                     # → http://localhost:5173
```

### 3️⃣ User App
```bash
cd user-app
npm install
npm run dev                     # → http://localhost:3000
```

### 4️⃣ Try it
1. Open the dashboard → **Seed Demo Data**
2. *(optional)* Train the GNN: `POST /api/v1/admin/gnn/train`
3. **Start** the simulation, adjust speed & scenario
4. Explore the **Agent Views** to watch recommendation & booking logic live

> 💡 The system runs fully on rule-based recommendations with **zero external dependencies**. GNN training and LLM explanations are optional enhancements.

---

## 🗂️ Project Structure

```
socialplate/
├── backend/                    # FastAPI async backend
│   ├── app/
│   │   ├── api/routes/         # REST endpoints (recommendations, bookings, voice…)
│   │   ├── agents/             # Recommendation · Booking · Simulator · Voice
│   │   ├── ml_models/          # LightGCN architecture
│   │   ├── models/             # SQLAlchemy models
│   │   ├── services/           # Engine, GNN trainer, streaming, LLM, intent…
│   │   └── core/               # Config & database
│   └── tests/                  # Unit + integration tests
├── frontend/                   # React + Vite admin dashboard
├── user-app/                   # Next.js PWA (user-facing)
├── hathora_inference/          # Qwen Omni voice inference harness
├── docs/                       # Architecture, GNN guide, testing plan
└── tests/                      # Layered test suite (inference → agents → backend → API)
```

---

## 🧪 Testing

A **layered** test suite spans the stack — from pure inference math up to full API integration scenarios:

```bash
pytest                          # run everything
pytest tests/layer1_inference   # distance, scoring, compatibility
pytest tests/layer4_api         # end-to-end API scenarios
```

---

## 🛣️ Roadmap

- [ ] LLM co-pilot for natural-language recommendations
- [ ] Vector database for semantic venue/preference search
- [ ] Incremental GNN training + cached graphs + hyperparameter tuning
- [ ] Production Redis streaming + JWT auth
- [ ] Complete User View PWA (offline, gesture, voice)

---

## 🤝 Contributing

Issues and PRs are welcome. Fork the repo, create a feature branch, and open a pull request.

## 📄 License

Released under the [MIT License](LICENSE).

---

<div align="center">

*Built with FastAPI, PyTorch Geometric, React, and Next.js.*

</div>
