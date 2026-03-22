from sqlmodel import select

from app.control_tower import build_control_tower_snapshot
from app.github_sync import (
    FileSyncResponse,
    GitHubSyncService,
    GitHubSyncError,
    IssueSyncResponse,
    render_agent_run_markdown,
    render_weekly_review_markdown,
)
from app.models import Agent, AgentRun, EvidenceItem, FinanceSnapshot, MarketStudy, ProductOpportunity, SyncStatus, ValidationSprint, WorkItem
from app.models import LaunchReadinessChecklist, MarketDecisionPack, SiteBuildSpec, StorefrontBrief


class FakeGitHubClient:
    def __init__(self):
        self.issue_calls = []
        self.file_calls = []

    def upsert_issue(self, payload, issue_number=None):
        self.issue_calls.append((payload, issue_number))
        return IssueSyncResponse(number=issue_number or 77, html_url="https://github.com/example/issues/77")

    def upsert_file(self, payload, sha=None):
        self.file_calls.append((payload, sha))
        return FileSyncResponse(path=payload.path, sha="blob-sha-321")


class BrokenGitHubClient(FakeGitHubClient):
    def upsert_issue(self, payload, issue_number=None):
        raise GitHubSyncError("GitHub unavailable")


def test_sync_service_marks_product_opportunity_synced(session):
    opportunity = session.exec(select(ProductOpportunity)).first()
    service = GitHubSyncService(client=FakeGitHubClient())

    outcome = service.sync_record(session, opportunity)

    assert outcome.sync_status == SyncStatus.SYNCED
    assert opportunity.github_issue_number == 77
    assert opportunity.github_issue_url.endswith("/77")


def test_sync_service_marks_failure_when_client_raises(session):
    opportunity = session.exec(select(ProductOpportunity)).first()
    service = GitHubSyncService(client=BrokenGitHubClient())

    outcome = service.sync_record(session, opportunity)

    assert outcome.sync_status == SyncStatus.SYNC_FAILED
    assert "GitHub unavailable" in opportunity.last_sync_error


def test_market_study_sync_writes_generated_markdown_path(session):
    study = session.exec(select(MarketStudy)).first()
    service = GitHubSyncService(client=FakeGitHubClient())

    outcome = service.sync_record(session, study)

    assert outcome.sync_status == SyncStatus.SYNCED
    assert study.github_path.startswith("ops/market-studies/generated/")
    assert study.github_blob_sha == "blob-sha-321"


def test_validation_sprint_sync_writes_generated_markdown_path(session):
    sprint = session.exec(select(ValidationSprint)).first()
    service = GitHubSyncService(client=FakeGitHubClient())

    outcome = service.sync_record(session, sprint)

    assert outcome.sync_status == SyncStatus.SYNCED
    assert sprint.github_path.startswith("ops/validation-sprints/generated/")
    assert sprint.github_blob_sha == "blob-sha-321"


def test_agent_run_sync_writes_generated_markdown_path(session):
    run = session.exec(select(AgentRun)).first()
    service = GitHubSyncService(client=FakeGitHubClient())

    outcome = service.sync_record(session, run)

    assert outcome.sync_status == SyncStatus.SYNCED
    assert run.github_path.startswith("ops/agent-runs/generated/")
    assert run.github_blob_sha == "blob-sha-321"


def test_agent_run_markdown_includes_structured_reasoning_and_evidence(session):
    run = session.exec(select(AgentRun)).first()
    payload = render_agent_run_markdown(
        run,
        session.get(Agent, run.agent_id),
        session.get(ProductOpportunity, run.product_opportunity_id),
        session.get(ValidationSprint, run.validation_sprint_id),
        session.get(WorkItem, run.work_item_id),
    )

    assert "Key Evidence" in payload.content
    assert "Linked Evidence" in payload.content
    assert "Confidence score" in payload.content


def test_evidence_item_sync_writes_generated_markdown_path(session):
    item = session.exec(select(EvidenceItem)).first()
    service = GitHubSyncService(client=FakeGitHubClient())

    outcome = service.sync_record(session, item)

    assert outcome.sync_status == SyncStatus.SYNCED
    assert item.github_path.startswith("ops/evidence/generated/")
    assert item.github_blob_sha == "blob-sha-321"


def test_new_cockpit_artifacts_sync_to_generated_markdown_paths(session):
    service = GitHubSyncService(client=FakeGitHubClient())

    market_pack = session.exec(select(MarketDecisionPack)).first()
    readiness = session.exec(select(LaunchReadinessChecklist)).first()
    brief = session.exec(select(StorefrontBrief)).first()
    spec = session.exec(select(SiteBuildSpec)).first()

    market_outcome = service.sync_record(session, market_pack)
    readiness_outcome = service.sync_record(session, readiness)
    brief_outcome = service.sync_record(session, brief)
    spec_outcome = service.sync_record(session, spec)

    assert market_outcome.sync_status == SyncStatus.SYNCED
    assert market_pack.github_path.startswith("ops/market-decisions/generated/")
    assert readiness_outcome.sync_status == SyncStatus.SYNCED
    assert readiness.github_path.startswith("ops/launch-readiness/generated/")
    assert brief_outcome.sync_status == SyncStatus.SYNCED
    assert brief.github_path.startswith("ops/storefront-briefs/generated/")
    assert spec_outcome.sync_status == SyncStatus.SYNCED
    assert spec.github_path.startswith("ops/site-build-specs/generated/")


def test_control_tower_exposes_sync_failures_and_budget_warning(session):
    opportunity = session.exec(select(ProductOpportunity)).first()
    opportunity.sync_status = SyncStatus.SYNC_FAILED
    opportunity.last_sync_error = "Issue sync failed."
    session.add(opportunity)

    finance_snapshot = session.exec(select(FinanceSnapshot)).first()
    finance_snapshot.ad_spend_zar = 2900.0
    finance_snapshot.software_spend_zar = 250.0
    finance_snapshot.sample_spend_zar = 200.0
    session.add(finance_snapshot)
    session.commit()

    snapshot = build_control_tower_snapshot(session)

    assert snapshot.sync_failures
    assert snapshot.sync_failures[0].title == opportunity.name
    assert snapshot.budget_warning is not None
    assert snapshot.next_action_queue
    assert snapshot.active_validation_sprints
    assert snapshot.blocked_work_items
    assert snapshot.last_decision is not None


def test_weekly_review_markdown_contains_next_actions(session):
    payload = render_weekly_review_markdown(session)

    assert payload.path.startswith("ops/reporting/generated/")
    assert "Weekly Operating Review" in payload.content
    assert "Next Actions" in payload.content
    assert "Active Validation Sprints" in payload.content
    assert "Last Decision" in payload.content
    assert "Evidence Health" in payload.content
