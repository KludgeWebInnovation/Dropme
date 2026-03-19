# Dropship Operating System

This repository is the operating system for a self-funded dropshipping business. It is designed for a solo founder using GitHub as the source of truth, ChatGPT Plus and Codex as the main intelligence layer, and a lightweight FastAPI dashboard as the control tower.

## Phase-One Intent

- Prove one repeatable profitable product system before scaling.
- Keep founder effort inside 5-10 hours per week.
- Keep SaaS spend near zero and stay within an initial budget of roughly R4,000 per month.
- Research both South Africa and the United States before locking the launch market.
- Stay focused on low-risk physical products, organic-first acquisition, and small paid tests.
- Build long-term operating leverage through process, scorecards, workflows, and decision logs.
- Run a one-product validation factory before trying to build a wider brand portfolio.

## Quick Start

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
uvicorn app.main:create_app --factory --reload
```

The API and dashboard will create a local SQLite database in `data/dropship_os.db` and seed a starter operating dataset on first run.

## GitHub Sync Configuration

Set these environment variables if you want the app to write opportunities, experiments, gates, studies, supplier reviews, decisions, and weekly reviews back into GitHub:

```bash
set GITHUB_OWNER=KludgeWebInnovation
set GITHUB_REPO=Dropme
set GITHUB_TOKEN=your_token_here
```

Optional:

```bash
set GITHUB_BRANCH=main
```

## Project Layout

- `app/`: FastAPI app, SQLModel data model, dashboard routes, seed data, and control-tower logic.
- `tests/`: API and domain-model tests.
- `ops/`: Strategy docs, scorecards, agent prompts, decision logs, workflows, reporting templates, and operating templates.
- `.github/`: GitHub issue forms and pull-request templates so GitHub acts as the operating record.

## Validation Factory

The current app supports:

- `Validation Sprints`: one 14-day store plus organic test cycle tied to one product.
- `Work Items`: the founder and agent queue for research, triage, supplier validation, offer, creative, and weekly review.
- `Agent Runs`: reviewable agent outputs that sync back to GitHub as markdown artifacts.
- `6 core agents`: market research, product triage, supplier and unit economics, offer and positioning, creative brief, and weekly control tower.

## Core Endpoints

- `GET /dashboard`: internal HTML control tower.
- `GET /weekly-review`: founder weekly review page with next actions and GitHub report sync.
- `GET /records/*`: server-rendered list/detail/create/edit pages for founder-managed records.
- `GET /health`: health check.
- `GET /api/v1/control-tower`: JSON operating summary.
- `GET/PATCH/POST /api/v1/*`: detail, update, transition, and manual sync endpoints for the founder-managed records.
- `GET/PATCH/POST /api/v1/validation-sprints/*`: sprint planning and active-sprint routing.
- `GET/PATCH/POST /api/v1/work-items/*`: founder and agent queue management.
- `GET/PATCH/POST /api/v1/agent-runs/*`: reviewable agent output logging with GitHub writeback.

## Operating Rule

No product should move into scale mode until margins, conversion, refund risk, and operational load are acceptable at small-test volume.
