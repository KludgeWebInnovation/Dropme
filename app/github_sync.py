import base64
import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlmodel import Session

from app.config import Settings, get_settings
from app.control_tower import build_control_tower_snapshot
from app.models import (
    ApprovalGate,
    Decision,
    Experiment,
    GitHubFileSyncFields,
    GitHubIssueSyncFields,
    MarketStudy,
    ProductOpportunity,
    Supplier,
    SyncStatus,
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
        f"- Open approval gates: {snapshot.open_gate_count}",
        f"- Sync failures: {len(snapshot.sync_failures)}",
        "",
        "## Next Actions",
        "",
    ]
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
    return FileSyncPayload(path=path, content="\n".join(lines), message=f"Sync weekly operating review {review_date}")


def get_resource_type(record: Any) -> str:
    if isinstance(record, ProductOpportunity):
        return "product opportunity"
    if isinstance(record, MarketStudy):
        return "market study"
    if isinstance(record, Supplier):
        return "supplier"
    if isinstance(record, Experiment):
        return "experiment"
    if isinstance(record, ApprovalGate):
        return "approval gate"
    if isinstance(record, Decision):
        return "decision"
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
            elif isinstance(record, Decision):
                payload = render_decision_markdown(
                    record,
                    session.get(ProductOpportunity, record.product_opportunity_id) if record.product_opportunity_id else None,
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
