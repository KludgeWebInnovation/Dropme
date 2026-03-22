import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlmodel import Session, select

from app.config import Settings, get_settings
from app.control_tower import build_control_tower_snapshot
from app.models import (
    Agent,
    AgentRun,
    ApprovalGate,
    Decision,
    EvidenceItem,
    Experiment,
    GitHubFileSyncFields,
    GitHubIssueSyncFields,
    LaunchReadinessChecklist,
    MarketDecisionPack,
    MarketStudy,
    ProductOpportunity,
    SiteBuildSpec,
    StorefrontBrief,
    Supplier,
    SyncStatus,
    ValidationSprint,
    WorkItem,
    utc_now,
)


class GitHubSyncError(RuntimeError):
    pass


@dataclass
class IssueSyncPayload:
    title: str
    body: str
    labels: list[str]


@dataclass
class FileSyncPayload:
    path: str
    content: str
    message: str


@dataclass
class IssueSyncResponse:
    number: int
    html_url: str


@dataclass
class FileSyncResponse:
    path: str
    sha: str


@dataclass
class SyncOutcome:
    resource_type: str
    record_id: int
    sync_status: SyncStatus
    message: str
    github_issue_url: str | None = None
    github_path: str | None = None
    last_synced_at: Any | None = None


def slugify(value: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "-" for ch in value)
    collapsed = "-".join(part for part in cleaned.split("-") if part)
    return collapsed or "record"


class GitHubClient:
    def __init__(self, settings: Settings):
        self.settings = settings
        if not settings.github_sync_configured:
            raise GitHubSyncError("GitHub sync not configured. Set GITHUB_OWNER, GITHUB_REPO, and GITHUB_TOKEN.")
        self.repo_api = f"https://api.github.com/repos/{settings.github_owner}/{settings.github_repo}"

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        request = urllib.request.Request(
            f"{self.repo_api}{path}",
            data=data,
            method=method,
            headers={
                "Authorization": f"Bearer {self.settings.github_token}",
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
                "User-Agent": "dropship-os",
            },
        )
        try:
            with urllib.request.urlopen(request) as response:
                body = response.read().decode("utf-8")
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8")
            raise GitHubSyncError(detail or f"GitHub API error {exc.code}") from exc

    def upsert_issue(self, payload: IssueSyncPayload, issue_number: int | None = None) -> IssueSyncResponse:
        body = {
            "title": payload.title,
            "body": payload.body,
            "labels": payload.labels,
        }
        if issue_number:
            response = self._request("PATCH", f"/issues/{issue_number}", body)
        else:
            response = self._request("POST", "/issues", body)
        return IssueSyncResponse(number=response["number"], html_url=response["html_url"])

    def get_file_sha(self, path: str) -> str | None:
        encoded_path = urllib.parse.quote(path)
        try:
            response = self._request("GET", f"/contents/{encoded_path}?ref={self.settings.github_branch}")
        except GitHubSyncError as exc:
            message = str(exc)
            if '"status":"404"' in message or '"status": "404"' in message or "404" in message:
                return None
            raise
        return response.get("sha")

    def upsert_file(self, payload: FileSyncPayload, sha: str | None = None) -> FileSyncResponse:
        encoded_path = urllib.parse.quote(payload.path)
        resolved_sha = sha or self.get_file_sha(payload.path)
        body = {
            "message": payload.message,
            "content": base64.b64encode(payload.content.encode("utf-8")).decode("ascii"),
            "branch": self.settings.github_branch,
        }
        if resolved_sha:
            body["sha"] = resolved_sha
        response = self._request("PUT", f"/contents/{encoded_path}", body)
        return FileSyncResponse(path=response["content"]["path"], sha=response["content"]["sha"])


def render_product_opportunity_issue(opportunity: ProductOpportunity) -> IssueSyncPayload:
    title = f"[Opportunity] {opportunity.name}"
    body = f"""## Product Opportunity

- Name: {opportunity.name}
- Category: {opportunity.category}
- Brand angle: {opportunity.brand_angle}
- Target market: {opportunity.target_market.value}
- Status: {opportunity.status.value}
- Risk level: {opportunity.risk_level.value}
- Score: {opportunity.score}

## Economics

- Selling price target (ZAR): {opportunity.selling_price_target_zar}
- Landed cost estimate (ZAR): {opportunity.landed_cost_estimate_zar}
- Gross margin estimate (%): {opportunity.gross_margin_estimate_pct}

## Problem Statement

{opportunity.problem_statement}

## Notes

{opportunity.notes or "No notes yet."}
"""
    return IssueSyncPayload(
        title=title,
        body=body,
        labels=["opportunity", opportunity.status.value, opportunity.target_market.value],
    )


def render_experiment_issue(experiment: Experiment, opportunity: ProductOpportunity | None) -> IssueSyncPayload:
    title = f"[Experiment] {opportunity.name if opportunity else 'Unlinked'} - {experiment.channel}"
    body = f"""## Experiment

- Product: {opportunity.name if opportunity else 'Unknown'}
- Market: {experiment.market.value}
- Channel: {experiment.channel}
- Status: {experiment.status.value}

## Hypothesis

{experiment.hypothesis}

## Metrics

- Budget allocated (ZAR): {experiment.budget_allocated_zar}
- Spend to date (ZAR): {experiment.spend_to_date_zar}
- Revenue to date (ZAR): {experiment.revenue_to_date_zar}
- Conversion rate (%): {experiment.conversion_rate_pct}
- CPA (ZAR): {experiment.cost_per_acquisition_zar}

## Learnings

{experiment.learnings or "No learnings captured yet."}
"""
    return IssueSyncPayload(title=title, body=body, labels=["experiment", experiment.status.value])


def render_gate_issue(gate: ApprovalGate, opportunity: ProductOpportunity | None) -> IssueSyncPayload:
    title = f"[Gate] {gate.gate_name}"
    body = f"""## Approval Gate

- Product: {opportunity.name if opportunity else 'Unknown'}
- Owner role: {gate.owner_role}
- Status: {gate.gate_status.value}
- Due date: {gate.due_date}

## Criteria

{gate.criteria_summary}

## Notes

{gate.notes or "No notes yet."}
"""
    return IssueSyncPayload(title=title, body=body, labels=["approval-gate", gate.gate_status.value])


def render_market_study_markdown(study: MarketStudy, opportunity: ProductOpportunity | None) -> FileSyncPayload:
    slug = slugify(opportunity.name if opportunity else f"study-{study.id}")
    path = f"ops/market-studies/generated/{study.id:04d}-{slug}-{study.market.value}.md"
    content = f"""# Market Study

- Product: {opportunity.name if opportunity else 'Unknown'}
- Market: {study.market.value}
- Status: {study.status.value}
- Confidence score: {study.confidence_score}

## Demand Signal Summary

{study.demand_signal_summary}

## Competition Summary

{study.competition_summary}

## Logistics Summary

{study.logistics_summary}

## Regulatory Summary

{study.regulatory_summary}

## Recommendation

{study.recommendation}
"""
    return FileSyncPayload(path=path, content=content, message=f"Sync market study #{study.id}")


def render_supplier_markdown(supplier: Supplier, opportunity: ProductOpportunity | None) -> FileSyncPayload:
    path = f"ops/supplier-reviews/generated/{supplier.id:04d}-{slugify(supplier.name)}.md"
    content = f"""# Supplier Review

- Product: {opportunity.name if opportunity else 'Unknown'}
- Supplier: {supplier.name}
- Country: {supplier.country}
- Status: {supplier.status.value}
- MOQ: {supplier.moq_units}
- Sample cost (ZAR): {supplier.sample_cost_zar}
- Unit cost (ZAR): {supplier.unit_cost_zar}
- Lead time (days): {supplier.lead_time_days}

## Reliability

- Trade assurance: {supplier.trade_assurance}
- Reliability score: {supplier.reliability_score}

## Shipping Notes

{supplier.shipping_notes or "No shipping notes yet."}

## Notes

{supplier.notes or "No notes yet."}
"""
    return FileSyncPayload(path=path, content=content, message=f"Sync supplier review #{supplier.id}")


def render_evidence_item_markdown(item: EvidenceItem, opportunity: ProductOpportunity | None) -> FileSyncPayload:
    slug_source = item.source_title or item.source_domain or f"evidence-{item.id}"
    path = f"ops/evidence/generated/{item.id:04d}-{slugify(slug_source)}.md"
    content = f"""# Evidence Item

- Product: {opportunity.name if opportunity else 'Unknown'}
- Evidence kind: {item.evidence_kind.value}
- Target market: {item.target_market.value if item.target_market else 'unassigned'}
- Capture status: {item.capture_status.value}
- Founder verdict: {item.founder_verdict.value if item.founder_verdict else 'unreviewed'}
- Source title: {item.source_title or 'Untitled source'}
- Source domain: {item.source_domain or 'Unknown'}
- Source URL: {item.source_url or 'Manual evidence'}
- Canonical URL: {item.canonical_url or 'Not captured'}
- Freshness date: {item.freshness_date or 'Unknown'}
- Last fetched at: {item.last_fetched_at or 'Never'}

## Normalized Summary

{item.extracted_summary or 'No extracted summary yet.'}

## Structured Notes

{item.structured_notes or 'No structured notes yet.'}

## Signals

- Price signal (ZAR): {item.price_signal_zar if item.price_signal_zar is not None else 'n/a'}
- Shipping signal: {item.shipping_signal or 'n/a'}
- MOQ units: {item.moq_units if item.moq_units is not None else 'n/a'}
- Supplier lead time (days): {item.supplier_lead_time_days if item.supplier_lead_time_days is not None else 'n/a'}
- Meta description: {item.meta_description or 'n/a'}
"""
    return FileSyncPayload(path=path, content=content, message=f"Sync evidence item #{item.id}")


def render_market_decision_markdown(pack: MarketDecisionPack, opportunity: ProductOpportunity | None) -> FileSyncPayload:
    path = f"ops/market-decisions/generated/{pack.id:04d}-{slugify(opportunity.name if opportunity else 'market-decision')}.md"
    content = f"""# Market Decision Pack

- Product: {opportunity.name if opportunity else 'Unknown'}
- Recommended market: {pack.recommended_market.value}
- Approved market: {pack.approved_market.value if pack.approved_market else 'Pending founder approval'}
- Status: {pack.status.value}
- Confidence score: {pack.confidence_score}
- South Africa weighted score: {pack.south_africa_weighted_score}
- United States weighted score: {pack.united_states_weighted_score}

## Demand Quality

{pack.demand_quality_notes}

## Competition Intensity

{pack.competition_intensity_notes}

## Delivery Complexity

{pack.delivery_complexity_notes}

## Payment Provider Complexity

{pack.payment_provider_notes}

## Support Burden

{pack.support_burden_notes}

## Margin Resilience

{pack.margin_resilience_notes}

## Recommendation

{pack.recommendation_summary}

## Founder Notes

{pack.founder_notes or 'No founder notes yet.'}
"""
    return FileSyncPayload(path=path, content=content, message=f"Sync market decision pack #{pack.id}")


def render_launch_readiness_markdown(
    checklist: LaunchReadinessChecklist,
    opportunity: ProductOpportunity | None,
) -> FileSyncPayload:
    path = f"ops/launch-readiness/generated/{checklist.id:04d}-{slugify(opportunity.name if opportunity else 'launch-readiness')}.md"
    content = f"""# Launch Readiness Checklist

- Product: {opportunity.name if opportunity else 'Unknown'}
- Status: {checklist.status.value}
- Readiness score: {checklist.readiness_score_pct}

## Readiness Flags

- Supplier ready: {checklist.supplier_ready}
- Offer ready: {checklist.offer_ready}
- Creative ready: {checklist.creative_ready}
- Site ready: {checklist.site_ready}
- Analytics ready: {checklist.analytics_ready}
- Legal ready: {checklist.legal_ready}
- Payment ready: {checklist.payment_ready}
- Fulfillment ready: {checklist.fulfillment_ready}
- Support ready: {checklist.support_ready}

## Blocking Summary

{checklist.blocking_summary or 'No blocking summary yet.'}

## Next Step

{checklist.next_step or 'No next step captured yet.'}

## Notes

{checklist.notes or 'No notes yet.'}
"""
    return FileSyncPayload(path=path, content=content, message=f"Sync launch readiness checklist #{checklist.id}")


def render_decision_markdown(decision: Decision, opportunity: ProductOpportunity | None) -> FileSyncPayload:
    path = f"ops/decisions/generated/{decision.id:04d}-{slugify(decision.title)}.md"
    content = f"""# Decision

- Title: {decision.title}
- Type: {decision.decision_type}
- Status: {decision.status.value}
- Owner role: {decision.owner_role}
- Decided on: {decision.decided_on}
- Next review on: {decision.next_review_on}
- Related product: {opportunity.name if opportunity else 'None'}

## Rationale

{decision.rationale}

## Implementation Notes

{decision.implementation_notes or "No implementation notes yet."}
"""
    return FileSyncPayload(path=path, content=content, message=f"Sync decision #{decision.id}")


def render_storefront_brief_markdown(brief: StorefrontBrief, opportunity: ProductOpportunity | None) -> FileSyncPayload:
    path = f"ops/storefront-briefs/generated/{brief.id:04d}-{slugify(brief.storefront_name)}.md"
    content = f"""# Storefront Brief

- Product: {opportunity.name if opportunity else 'Unknown'}
- Chosen market: {brief.chosen_market.value}
- Storefront name: {brief.storefront_name}
- Status: {brief.status.value}
- Domain plan: {brief.domain_plan or 'TBD'}
- Support contact: {brief.support_contact or 'TBD'}

## Target Customer

{brief.target_customer}

## Primary Problem

{brief.primary_problem}

## Primary Offer

{brief.primary_offer}

## Pricing Summary

{brief.pricing_summary}

## Headline Direction

{brief.headline_direction}

## Page Strategy

{brief.page_strategy}

## Content Funnel

{brief.content_funnel}

## Handoff Notes

{brief.handoff_notes or 'No handoff notes yet.'}
"""
    return FileSyncPayload(path=path, content=content, message=f"Sync storefront brief #{brief.id}")


def render_site_build_spec_markdown(
    spec: SiteBuildSpec,
    opportunity: ProductOpportunity | None,
    storefront_brief: StorefrontBrief | None,
) -> FileSyncPayload:
    path = f"ops/site-build-specs/generated/{spec.id:04d}-{slugify(spec.build_name)}.md"
    content = f"""# Site Build Spec

- Product: {opportunity.name if opportunity else 'Unknown'}
- Build name: {spec.build_name}
- Storefront brief: {storefront_brief.storefront_name if storefront_brief else 'Unknown'}
- Status: {spec.status.value}
- Theme direction: {spec.theme_direction}

## Page Inventory

{spec.page_inventory}

## Copy Inputs

{spec.copy_inputs}

## Media Inputs

{spec.media_inputs}

## Analytics Requirements

{spec.analytics_requirements}

## Policy Requirements

{spec.policy_requirements}

## Checkout Requirements

{spec.checkout_requirements}

## Fulfillment Requirements

{spec.fulfillment_requirements}

## Build Notes

{spec.build_notes or 'No build notes yet.'}
"""
    return FileSyncPayload(path=path, content=content, message=f"Sync site build spec #{spec.id}")


def render_validation_sprint_markdown(
    sprint: ValidationSprint,
    opportunity: ProductOpportunity | None,
    work_items: list[WorkItem],
) -> FileSyncPayload:
    path = f"ops/validation-sprints/generated/{sprint.id:04d}-{slugify(sprint.sprint_name)}.md"
    lines = [
        "# Validation Sprint Plan",
        "",
        f"- Sprint: {sprint.sprint_name}",
        f"- Product: {opportunity.name if opportunity else 'Unknown'}",
        f"- Market: {sprint.primary_market.value}",
        f"- Channel: {sprint.channel}",
        f"- Status: {sprint.status.value}",
        f"- Founder decision: {sprint.founder_decision.value}",
        f"- Budget cap (ZAR): {sprint.budget_cap_zar}",
        f"- Organic content target: {sprint.organic_content_count_target}",
        f"- Micro paid test enabled: {sprint.micro_paid_test_enabled}",
        f"- Start date: {sprint.sprint_start_on}",
        f"- End date: {sprint.sprint_end_on}",
        f"- Store URL: {sprint.store_url or 'TBD'}",
        "",
        "## Objective",
        "",
        sprint.objective,
        "",
        "## Hypothesis",
        "",
        sprint.hypothesis,
        "",
        "## Success Criteria",
        "",
        sprint.success_criteria or "Define explicit kill, iterate, and continue thresholds before launch.",
        "",
        "## Work Items",
        "",
    ]
    if work_items:
        for item in work_items:
            lines.append(f"- [{item.status.value}] {item.title} ({item.priority.value})")
    else:
        lines.append("- No work items linked yet.")
    lines.extend(
        [
            "",
            "## Review Summary",
            "",
            sprint.review_summary or "No review summary yet.",
        ]
    )
    return FileSyncPayload(path=path, content="\n".join(lines), message=f"Sync validation sprint #{sprint.id}")


def render_agent_run_markdown(
    run: AgentRun,
    agent: Agent | None,
    opportunity: ProductOpportunity | None,
    sprint: ValidationSprint | None,
    work_item: WorkItem | None,
) -> FileSyncPayload:
    agent_slug = slugify(agent.name if agent else "agent")
    product_slug = slugify(opportunity.name if opportunity else "general")
    path = f"ops/agent-runs/generated/{run.artifact_type.value}/{run.id:04d}-{agent_slug}-{product_slug}.md"
    evidence_lines = []
    for item in run.evidence_items:
        label = item.source_title or f"Evidence #{item.id}"
        reference = item.source_url or f"internal://evidence/{item.id}"
        evidence_lines.append(f"- {label} ({item.evidence_kind.value}) -> {reference}")
    evidence_block = "\n".join(evidence_lines) if evidence_lines else "- No linked evidence items."
    content = f"""# Agent Run

- Agent: {agent.name if agent else 'Unknown'}
- Artifact type: {run.artifact_type.value}
- Status: {run.run_status.value}
- Product: {opportunity.name if opportunity else 'Unknown'}
- Validation sprint: {sprint.sprint_name if sprint else 'None'}
- Work item: {work_item.title if work_item else 'None'}
- Conclusion: {run.conclusion or 'No conclusion recorded.'}
- Confidence score: {run.confidence_score if run.confidence_score is not None else 'n/a'}
- Freshness warning: {run.freshness_warning or 'None'}
- Recommended next action: {run.recommended_next_action or 'None'}
- Recommendation: {run.recommendation or 'No recommendation provided.'}
- Reviewed by: {run.reviewed_by or 'Unreviewed'}
- Reviewed at: {run.reviewed_at}

## Summary

{run.summary}

## Key Evidence

{run.key_evidence_bullets or 'No key evidence bullets recorded.'}

## Tradeoffs

{run.tradeoffs or 'No explicit tradeoffs recorded.'}

## Linked Evidence

{evidence_block}

## Output

{run.output_markdown}

## Source Notes

{run.source_notes or 'No source notes recorded.'}
"""
    return FileSyncPayload(path=path, content=content, message=f"Sync agent run #{run.id}")


def render_weekly_review_markdown(session: Session) -> FileSyncPayload:
    snapshot = build_control_tower_snapshot(session)
    review_date = date.today().isoformat()
    path = f"ops/reporting/generated/{review_date}-weekly-operating-review.md"
    top_name = snapshot.top_opportunities[0].name if snapshot.top_opportunities else "No opportunity yet"
    lines = [
        "# Weekly Operating Review",
        "",
        f"- Review date: {review_date}",
        f"- Budget cap (ZAR): {snapshot.monthly_budget_cap_zar}",
        f"- Spend used (ZAR): {snapshot.monthly_spend_used_zar}",
        f"- Budget remaining (ZAR): {snapshot.monthly_budget_remaining_zar}",
        "",
        "## Control Tower Summary",
        "",
        f"- Top opportunity: {top_name}",
        f"- Active experiments: {snapshot.active_experiment_count}",
        f"- Active validation sprints: {snapshot.active_validation_sprint_count}",
        f"- Open approval gates: {snapshot.open_gate_count}",
        f"- Evidence items: {snapshot.evidence_item_count}",
        f"- Stale evidence items: {snapshot.stale_evidence_count}",
        f"- Sync failures: {len(snapshot.sync_failures)}",
        f"- Market decision status: {snapshot.market_decision_status.value if snapshot.market_decision_status else 'not started'}",
        f"- Launch readiness score: {snapshot.launch_readiness_score_pct if snapshot.launch_readiness_score_pct is not None else 'n/a'}",
        "",
        "## Active Validation Sprints",
        "",
    ]
    if snapshot.active_validation_sprints:
        for sprint in snapshot.active_validation_sprints:
            lines.append(
                f"- {sprint.sprint_name}: {sprint.status.value} in {sprint.primary_market.value} with founder decision {sprint.founder_decision.value}"
            )
    else:
        lines.append("- No active validation sprints.")
    lines.extend(["", "## Blocked Work Items", ""])
    if snapshot.blocked_work_items:
        for item in snapshot.blocked_work_items:
            lines.append(f"- {item.title}: {item.blocked_reason or item.description}")
    else:
        lines.append("- No blocked work items.")
    lines.extend(["", "## Next Actions", ""])
    if snapshot.next_action_queue:
        for item in snapshot.next_action_queue:
            lines.append(f"- {item.title}: {item.detail}")
    else:
        lines.append("- No urgent actions were generated.")
    lines.extend(["", "## Due Gates", ""])
    if snapshot.due_gates:
        for gate in snapshot.due_gates:
            lines.append(f"- {gate.gate_name} ({gate.gate_status.value}) due {gate.due_date}")
    else:
        lines.append("- No due gates in the next 7 days.")
    lines.extend(["", "## Evidence Health", ""])
    lines.append(f"- Total evidence items: {snapshot.evidence_item_count}")
    lines.append(f"- Stale evidence items: {snapshot.stale_evidence_count}")
    lines.append(f"- Evidence waiting for founder review: {snapshot.evidence_needs_review_count}")
    if snapshot.latest_evidence_backed_agent_run:
        lines.append(
            f"- Latest evidence-backed recommendation: {snapshot.latest_evidence_backed_agent_run.artifact_type.value} -> {snapshot.latest_evidence_backed_agent_run.recommended_next_action or snapshot.latest_evidence_backed_agent_run.recommendation or snapshot.latest_evidence_backed_agent_run.summary}"
        )
    else:
        lines.append("- No evidence-backed agent recommendation captured yet.")
    lines.extend(["", "## Market Decision", ""])
    if snapshot.market_decision_pack:
        lines.append(
            f"- Recommended market: {snapshot.market_decision_pack.recommended_market.value} | Approved market: {snapshot.market_decision_pack.approved_market.value if snapshot.market_decision_pack.approved_market else 'pending'} | Confidence: {snapshot.market_decision_pack.confidence_score}"
        )
        lines.append(f"- Recommendation: {snapshot.market_decision_pack.recommendation_summary}")
    else:
        lines.append("- No market decision pack captured yet.")
    lines.extend(["", "## Launch Readiness", ""])
    if snapshot.launch_readiness_checklist:
        lines.append(f"- Score: {snapshot.launch_readiness_checklist.readiness_score_pct}")
        lines.append(f"- Status: {snapshot.launch_readiness_checklist.status.value}")
        lines.append(
            f"- Blocking summary: {snapshot.launch_readiness_checklist.blocking_summary or 'No blocking summary yet.'}"
        )
    else:
        lines.append("- No launch readiness checklist captured yet.")
    lines.extend(["", "## Last Decision", ""])
    if snapshot.last_decision:
        lines.append(f"- {snapshot.last_decision.title}: {snapshot.last_decision.rationale}")
    else:
        lines.append("- No decision logged yet.")
    return FileSyncPayload(path=path, content="\n".join(lines), message=f"Sync weekly operating review {review_date}")


def get_resource_type(record: Any) -> str:
    if isinstance(record, ProductOpportunity):
        return "product opportunity"
    if isinstance(record, MarketStudy):
        return "market study"
    if isinstance(record, Supplier):
        return "supplier"
    if isinstance(record, EvidenceItem):
        return "evidence item"
    if isinstance(record, Experiment):
        return "experiment"
    if isinstance(record, ApprovalGate):
        return "approval gate"
    if isinstance(record, Decision):
        return "decision"
    if isinstance(record, ValidationSprint):
        return "validation sprint"
    if isinstance(record, AgentRun):
        return "agent run"
    if isinstance(record, MarketDecisionPack):
        return "market decision pack"
    if isinstance(record, LaunchReadinessChecklist):
        return "launch readiness checklist"
    if isinstance(record, StorefrontBrief):
        return "storefront brief"
    if isinstance(record, SiteBuildSpec):
        return "site build spec"
    return "record"


def _mark_sync_failure(record: GitHubIssueSyncFields | GitHubFileSyncFields, error: str) -> None:
    record.sync_status = SyncStatus.SYNC_FAILED
    record.last_sync_error = error


def _mark_sync_success(record: GitHubIssueSyncFields | GitHubFileSyncFields) -> None:
    record.sync_status = SyncStatus.SYNCED
    record.last_sync_error = None
    record.last_synced_at = utc_now()


class GitHubSyncService:
    def __init__(self, settings: Settings | None = None, client: GitHubClient | None = None):
        self.settings = settings or get_settings()
        self.client = client

    def _client(self) -> GitHubClient:
        if self.client is not None:
            return self.client
        return GitHubClient(self.settings)

    def sync_record(self, session: Session, record: Any) -> SyncOutcome:
        resource_type = get_resource_type(record)
        try:
            client = self._client()
            if isinstance(record, ProductOpportunity):
                payload = render_product_opportunity_issue(record)
                result = client.upsert_issue(payload, record.github_issue_number)
                record.github_issue_number = result.number
                record.github_issue_url = result.html_url
            elif isinstance(record, Experiment):
                payload = render_experiment_issue(record, session.get(ProductOpportunity, record.product_opportunity_id))
                result = client.upsert_issue(payload, record.github_issue_number)
                record.github_issue_number = result.number
                record.github_issue_url = result.html_url
            elif isinstance(record, ApprovalGate):
                payload = render_gate_issue(record, session.get(ProductOpportunity, record.product_opportunity_id))
                result = client.upsert_issue(payload, record.github_issue_number)
                record.github_issue_number = result.number
                record.github_issue_url = result.html_url
            elif isinstance(record, MarketStudy):
                payload = render_market_study_markdown(record, session.get(ProductOpportunity, record.product_opportunity_id))
                result = client.upsert_file(payload, record.github_blob_sha)
                record.github_path = result.path
                record.github_blob_sha = result.sha
            elif isinstance(record, Supplier):
                payload = render_supplier_markdown(record, session.get(ProductOpportunity, record.product_opportunity_id))
                result = client.upsert_file(payload, record.github_blob_sha)
                record.github_path = result.path
                record.github_blob_sha = result.sha
            elif isinstance(record, EvidenceItem):
                payload = render_evidence_item_markdown(record, session.get(ProductOpportunity, record.product_opportunity_id))
                result = client.upsert_file(payload, record.github_blob_sha)
                record.github_path = result.path
                record.github_blob_sha = result.sha
            elif isinstance(record, Decision):
                payload = render_decision_markdown(
                    record,
                    session.get(ProductOpportunity, record.product_opportunity_id) if record.product_opportunity_id else None,
                )
                result = client.upsert_file(payload, record.github_blob_sha)
                record.github_path = result.path
                record.github_blob_sha = result.sha
            elif isinstance(record, MarketDecisionPack):
                payload = render_market_decision_markdown(
                    record,
                    session.get(ProductOpportunity, record.product_opportunity_id),
                )
                result = client.upsert_file(payload, record.github_blob_sha)
                record.github_path = result.path
                record.github_blob_sha = result.sha
            elif isinstance(record, LaunchReadinessChecklist):
                payload = render_launch_readiness_markdown(
                    record,
                    session.get(ProductOpportunity, record.product_opportunity_id),
                )
                result = client.upsert_file(payload, record.github_blob_sha)
                record.github_path = result.path
                record.github_blob_sha = result.sha
            elif isinstance(record, StorefrontBrief):
                payload = render_storefront_brief_markdown(
                    record,
                    session.get(ProductOpportunity, record.product_opportunity_id),
                )
                result = client.upsert_file(payload, record.github_blob_sha)
                record.github_path = result.path
                record.github_blob_sha = result.sha
            elif isinstance(record, SiteBuildSpec):
                payload = render_site_build_spec_markdown(
                    record,
                    session.get(ProductOpportunity, record.product_opportunity_id),
                    session.get(StorefrontBrief, record.storefront_brief_id),
                )
                result = client.upsert_file(payload, record.github_blob_sha)
                record.github_path = result.path
                record.github_blob_sha = result.sha
            elif isinstance(record, ValidationSprint):
                work_items = session.exec(
                    select(WorkItem)
                    .where(WorkItem.validation_sprint_id == record.id)
                    .order_by(WorkItem.due_date.asc(), WorkItem.created_at.asc())
                ).all()
                payload = render_validation_sprint_markdown(
                    record,
                    session.get(ProductOpportunity, record.product_opportunity_id),
                    work_items,
                )
                result = client.upsert_file(payload, record.github_blob_sha)
                record.github_path = result.path
                record.github_blob_sha = result.sha
            elif isinstance(record, AgentRun):
                payload = render_agent_run_markdown(
                    record,
                    session.get(Agent, record.agent_id),
                    session.get(ProductOpportunity, record.product_opportunity_id) if record.product_opportunity_id else None,
                    session.get(ValidationSprint, record.validation_sprint_id) if record.validation_sprint_id else None,
                    session.get(WorkItem, record.work_item_id) if record.work_item_id else None,
                )
                result = client.upsert_file(payload, record.github_blob_sha)
                record.github_path = result.path
                record.github_blob_sha = result.sha
            else:
                raise GitHubSyncError(f"Sync is not supported for {resource_type}.")

            _mark_sync_success(record)
            session.add(record)
            session.commit()
            session.refresh(record)
            return SyncOutcome(
                resource_type=resource_type,
                record_id=record.id,
                sync_status=record.sync_status,
                message="GitHub sync succeeded.",
                github_issue_url=getattr(record, "github_issue_url", None),
                github_path=getattr(record, "github_path", None),
                last_synced_at=record.last_synced_at,
            )
        except Exception as exc:
            _mark_sync_failure(record, str(exc))
            session.add(record)
            session.commit()
            session.refresh(record)
            return SyncOutcome(
                resource_type=resource_type,
                record_id=record.id,
                sync_status=record.sync_status,
                message=str(exc),
                github_issue_url=getattr(record, "github_issue_url", None),
                github_path=getattr(record, "github_path", None),
                last_synced_at=record.last_synced_at,
            )

    def sync_weekly_review(self, session: Session) -> SyncOutcome:
        client = self._client()
        payload = render_weekly_review_markdown(session)
        result = client.upsert_file(payload)
        return SyncOutcome(
            resource_type="weekly review",
            record_id=0,
            sync_status=SyncStatus.SYNCED,
            message="Weekly review synced to GitHub.",
            github_path=result.path,
            last_synced_at=utc_now(),
        )
