# Operating System Map

GitHub is the operating system of record for this business. Use the FastAPI dashboard for live visibility, but store decisions, briefs, scorecards, workflows, and reviews in this repository.

## Folder Rules

- `ops/strategy/`: phase-level strategy and constraints.
- `ops/agent-prompts/`: prompts for Codex and ChatGPT-powered operator agents.
- `ops/scorecards/`: repeatable evaluation frameworks before capital is released.
- `ops/workflows/`: operating procedures and gate logic.
- `ops/decisions/`: decision log with one file per meaningful decision.
- `ops/reporting/`: weekly and monthly reporting templates.
- `ops/templates/`: reusable working-doc templates for briefs, scorecards, supplier reviews, and validation sprint plans.

## Source Of Truth Rule

- New opportunities start as GitHub issues created from the product-opportunity issue form.
- Market studies, supplier reviews, offer briefs, creative briefs, sprint plans, and weekly reviews should land in pull requests or linked markdown docs.
- No approval gate changes to `approved` without a written rationale and evidence trail.
- Every validation sprint should produce a clear weekly route: `kill`, `iterate`, or `continue`.
