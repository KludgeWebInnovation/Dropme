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

Set these environment variables if you want the app to write opportunities, experiments, gates, studies, supplier reviews, decisions, market decision packs, launch readiness checklists, storefront briefs, site build specs, and weekly reviews back into GitHub:

```bash
set GITHUB_OWNER=KludgeWebInnovation
set GITHUB_REPO=Dropme
set GITHUB_TOKEN=your_token_here
```

Optional:

```bash
set GITHUB_BRANCH=main
set PRIVATE_APP_URL=https://your-private-cockpit.example.com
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
- `Executive cockpit views`: cockpit, validation pipeline, market decision, sprint command, launch readiness, and weekly review.
- `Storefront handoff artifacts`: market decision pack, launch readiness checklist, storefront brief, and site build spec.

## Core Endpoints

- `GET /dashboard`: internal HTML executive cockpit.
- `GET /pipeline`: pipeline board across research, triage, supplier validation, offer and creative, sprint, review, and live stages.
- `GET /market-decision`: SA vs US decision page with evidence, confidence, and recommendation.
- `GET /sprint-command`: active-sprint command page for work items, approvals, and agent outputs.
- `GET /launch-readiness`: pre-storefront and pre-launch readiness page.
- `GET /weekly-review`: founder weekly review page with next actions and GitHub report sync.
- `GET /records/*`: server-rendered list/detail/create/edit pages for founder-managed records.
- `GET /health`: health check.
- `GET /api/v1/control-tower`: JSON operating summary.
- `GET /api/v1/pipeline`: JSON validation pipeline snapshot.
- `GET /api/v1/market-decision`: JSON market-decision summary.
- `GET /api/v1/sprint-command`: JSON active-sprint command snapshot.
- `GET /api/v1/launch-readiness`: JSON launch-readiness summary.
- `GET/PATCH/POST /api/v1/*`: detail, update, transition, and manual sync endpoints for the founder-managed records.
- `GET/PATCH/POST /api/v1/validation-sprints/*`: sprint planning and active-sprint routing.
- `GET/PATCH/POST /api/v1/work-items/*`: founder and agent queue management.
- `GET/PATCH/POST /api/v1/agent-runs/*`: reviewable agent output logging with GitHub writeback.
- `GET/PATCH/POST /api/v1/market-decision-packs/*`: market recommendation records with founder approval state.
- `GET/PATCH/POST /api/v1/launch-readiness-checklists/*`: readiness state for the first real site.
- `GET/PATCH/POST /api/v1/storefront-briefs/*`: handoff records for the separate storefront.
- `GET/PATCH/POST /api/v1/site-build-specs/*`: page, copy, media, analytics, and checkout build requirements.

## Separate Storefront Architecture

- Keep this repo as the internal operating system and private founder cockpit.
- Build the first public storefront as a separate app or repo after the founder approves one launch market.
- Use the `Storefront Brief` plus `Site Build Spec` records as the handoff source; do not rebuild strategy manually in the public storefront.
- Treat the business as launch-ready only when the storefront exists, the payment flow works, analytics events fire, fulfilment is defined, and support contact paths are live.

## Operating Rule

No product should move into scale mode until margins, conversion, refund risk, and operational load are acceptable at small-test volume.
