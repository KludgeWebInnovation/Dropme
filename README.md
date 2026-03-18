# Dropship Operating System

This repository is the operating system for a self-funded dropshipping business. It is designed for a solo founder using GitHub as the source of truth, ChatGPT Plus and Codex as the main intelligence layer, and a lightweight FastAPI dashboard as the control tower.

## Phase-One Intent

- Prove one repeatable profitable product system before scaling.
- Keep founder effort inside 5-10 hours per week.
- Keep SaaS spend near zero and stay within an initial budget of roughly R4,000 per month.
- Research both South Africa and the United States before locking the launch market.
- Stay focused on low-risk physical products, organic-first acquisition, and small paid tests.
- Build long-term operating leverage through process, scorecards, workflows, and decision logs.

## Quick Start

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
uvicorn app.main:create_app --factory --reload
```

The API and dashboard will create a local SQLite database in `data/dropship_os.db` and seed a starter operating dataset on first run.

## Project Layout

- `app/`: FastAPI app, SQLModel data model, dashboard routes, seed data, and control-tower logic.
- `tests/`: API and domain-model tests.
- `ops/`: Strategy docs, scorecards, agent prompts, decision logs, workflows, reporting templates, and operating templates.
- `.github/`: GitHub issue forms and pull-request templates so GitHub acts as the operating record.

## Core Endpoints

- `GET /dashboard`: internal HTML control tower.
- `GET /health`: health check.
- `GET /api/v1/control-tower`: JSON operating summary.
- `GET/POST /api/v1/*`: lightweight list/create endpoints for opportunities, studies, suppliers, experiments, finance snapshots, approval gates, decisions, agents, and workflows.

## Operating Rule

No product should move into scale mode until margins, conversion, refund risk, and operational load are acceptable at small-test volume.

