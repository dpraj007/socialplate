# SocialPlate Platform – Full Overview

## What the platform does
- AI-powered social dining network that recommends venues and compatible people, coordinates bookings, and streams live activity to an admin dashboard and (planned) user-facing app.
- Combines rule-based scoring, graph neural networks (LightGCN), and optional LLM explanations to keep recommendations interpretable and adaptive.
- Includes a simulation system with configurable personas and scenarios to demonstrate behavior, stress routes, and populate live dashboards.

## Experience surfaces
- **User View (planned)**: Personalized feed, venue discovery map, social dining coordination, one-tap bookings, real-time notifications, PWA-first.
- **Admin Dashboard (implemented)**: Real-time event feed, metrics, simulation controls (start/pause/speed/scenario), data seeding, GNN training/status, agent reasoning views.
- **APIs (FastAPI)**: Versioned `/api/v1` endpoints for recommendations, bookings, simulation control, streaming subscriptions, and GNN management.

## Core capabilities
- **Hybrid Recommendation Engine**
  - Rule-based scoring (distance, price fit, ratings, popularity, cuisine match, trending) weighted at 70%.
  - LightGCN collaborative filtering at 30% with graceful fallback if no trained model is present.
  - Spatial filtering (Haversine), social compatibility scoring, group venue optimization, contextual awareness (meal period, weekday/weekend).
- **AI Agents**
  - Recommendation Agent orchestrates context analysis, scoring calls, event publishing, and explanation generation.
  - Booking Agent automates reservation creation, invitations, confirmations, and status tracking.
  - Simulator Agent generates realistic user personas (7 archetypes) and actions for demos and load.
- **Simulation System**
  - Scenarios: Normal Day, Lunch Rush, Friday Night, Weekend Brunch, Concert Night.
  - Controls: start/stop/pause/resume, speed 1x–100x, scenario triggers, metrics streaming.
- **Real-time Streaming**
  - SSE/WebSocket-ready channels: `user_actions`, `recommendations`, `bookings`, `social`, `system`, `metrics`, `simulation`.
  - Redis Streams with in-memory fallback for zero-dependency demos.
- **Admin Views**
  - Event feed with color-coded channels, activity charts, simulation controls, seed/reset, GNN training interface, and agent reasoning visualizers (recommendation + booking).

## Architecture at a glance
- **Frontend**: React 18 + TypeScript, Tailwind, Recharts, Vite; Admin dashboard present, User app planned.
- **Backend**: FastAPI async services; agents + services layer; SSE endpoints; LangGraph-ready agent structure.
- **Data/ML**: SQLAlchemy ORM (SQLite/Postgres), PyTorch + PyTorch Geometric for LightGCN, cached embeddings/weights; Pydantic schemas.
- **Streaming**: Redis Streams or in-memory event bus; throttling to avoid duplicate recommendation events.
- **Persistence**: Models directory for saved LightGCN weights (`models/lightgcn.pt`) and metadata (`gnn_metadata.json`).

## Data model highlights
- **User**: profile, location, persona, activity/social scores.
- **UserPreferences**: cuisines, price range, ambiance, dietary, social openness/group size.
- **Venue**: location, category/cuisine, price level, rating, capacity/availability, tags, hours, popularity.
- **Booking**: user/venue refs, party size/time, status (pending/confirmed/cancelled/completed), group members, agent attribution.
- **Social Graph**: friendships with compatibility, venue interests, interaction history for learning.

## Key flows
- **Venue recommendation**: analyze context → rule score (distance/price/rating/popularity/cuisine/trending) → GNN score → weighted merge → sort → explanations (LLM or templated fallback).
- **Social match**: candidate filtering → batch fetch preferences/mutuals/interests → weighted compatibility (connections, similarity, shared interests, activity match, openness) → thresholding → reasons.
- **Group venue optimization**: compute group centroid, filter by radius, score venues against aggregate preferences, return best-fit venue with rationale.
- **Preference evolution**: adjust preferences by action (browse, interest, booking, cancel) plus social influence drift and seasonal modifiers.
- **Simulation**: persona behaviors + temporal event generator (meal period, weekend, holiday) drive action probabilities; events stream to dashboard.

## API surface (v1)
- **Recommendations**: `GET /recommendations/{user_id}`, `/venues`, `/people`, `POST /interest`, `GET /group/{user_ids}`.
- **Bookings**: list/get, `POST /{user_id}/create`, cancel, auto-book by venue.
- **Simulation**: start/pause/resume/stop/reset, set speed, trigger scenario, fetch state/metrics.
- **Admin/Streaming**: stats, SSE subscribe per/all channels, history, seed/reset data.
- **GNN**: train LightGCN, get model status.

## Machine learning details
- **LightGCN**: 64-d embeddings, 3 layers, BPR loss, dot-product affinity; trained on user-venue interactions plus friendships via GraphDataBuilder.
- **Scoring blend**: `final = 0.7 * rule_score + 0.3 * gnn_score`; rule subweights favor distance (30%), rating (20%), price (15%), cuisine (15%), popularity (10%), trending (10%).
- **Optimization**: batch fetches, early candidate filtering, spatial pre-filters, embedding caching; roadmap includes real-time embedding updates and contextual bandits.

## LLM usage
- Explanations via OpenRouter (configurable model, timeout, temperature, max tokens); falls back to templated reasons if unavailable.
- Generates venue rationales and social match reasons; keeps responses concise and friendly.

## Operations & config
- Key settings in `core/config.py` (distance limits, compatibility thresholds, LLM settings).
- Works fully in-memory for demos; production swap-in: Postgres + Redis.
- Dev setup: Python 3.10+ with FastAPI/uvicorn; Node 18+ for dashboard; `backend/requirements.txt` and `frontend/package.json` cover deps. Seed demo data, optionally train GNN, then start simulation for a live demo.

## Roadmap (from docs)
- LLM co-pilot for natural language recommendations; vector DB for semantic search.
- GNN improvements: incremental training, cached graphs, hyperparameter tuning, multi-GPU.
- Production-grade streaming (Redis), JWT auth, iOS frontend integration.
- Complete User View delivery (Next.js PWA) with offline/voice/gesture support.

