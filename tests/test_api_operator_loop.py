from datetime import UTC, date, datetime

from fastapi.testclient import TestClient
from sqlmodel import select

from app.evidence_fetch import EvidenceFetchError
from app.database import get_session
from app.github_sync import FileSyncResponse, GitHubSyncService, IssueSyncResponse
from app.main import create_app
from app.models import Agent, EvidenceCaptureStatus
from app.services import get_sync_service


class FakeGitHubClient:
    def __init__(self):
        self.issue_calls = []
        self.file_calls = []

    def upsert_issue(self, payload, issue_number=None):
        self.issue_calls.append((payload, issue_number))
        return IssueSyncResponse(number=issue_number or 101, html_url="https://github.com/example/issues/101")

    def upsert_file(self, payload, sha=None):
        self.file_calls.append((payload, sha))
        return FileSyncResponse(path=payload.path, sha="blob-sha-123")


def build_client_with_fake_sync(session):
    app = create_app(run_startup=False)
    fake_client = FakeGitHubClient()

    def override_get_session():
        yield session

    def override_sync_service():
        return GitHubSyncService(client=fake_client)

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_sync_service] = override_sync_service
    return TestClient(app), fake_client


def test_product_opportunity_detail_patch_transition_and_sync(session):
    client, fake_client = build_client_with_fake_sync(session)
    with client:
        create_response = client.post(
            "/api/v1/product-opportunities",
            json={
                "name": "Cord Organizer Clips",
                "category": "home_utility",
                "brand_angle": "cable management wins for tidy desks",
                "target_market": "dual_track",
                "product_type": "physical",
                "problem_statement": "People want a fast way to keep charging cables and small cords under control.",
                "selling_price_target_zar": 199.0,
                "landed_cost_estimate_zar": 54.0,
                "gross_margin_estimate_pct": 72.0,
                "score": 79.0,
                "risk_level": "low",
                "notes": "Strong demonstration creative potential.",
            },
        )
        assert create_response.status_code == 201
        created = create_response.json()
        assert created["sync_status"] == "synced"
        assert created["github_issue_number"] == 101

        detail_response = client.get(f"/api/v1/product-opportunities/{created['id']}")
        assert detail_response.status_code == 200
        assert detail_response.json()["name"] == "Cord Organizer Clips"

        patch_response = client.patch(
            f"/api/v1/product-opportunities/{created['id']}",
            json={"score": 82.0, "notes": "Updated after quick offer review."},
        )
        assert patch_response.status_code == 200
        assert patch_response.json()["score"] == 82.0

        transition_response = client.post(
            f"/api/v1/product-opportunities/{created['id']}/transition",
            json={"status": "researching"},
        )
        assert transition_response.status_code == 200
        assert transition_response.json()["status"] == "researching"

        sync_response = client.post(f"/api/v1/product-opportunities/{created['id']}/sync")
        assert sync_response.status_code == 200
        assert sync_response.json()["sync_status"] == "synced"
        assert fake_client.issue_calls


def test_experiment_and_gate_transitions(session):
    client, _ = build_client_with_fake_sync(session)
    with client:
        experiment_response = client.get("/api/v1/experiments")
        experiment_id = experiment_response.json()[0]["id"]
        running_response = client.post(
            f"/api/v1/experiments/{experiment_id}/transition",
            json={"status": "running"},
        )
        assert running_response.status_code == 200
        assert running_response.json()["status"] == "running"
        assert running_response.json()["started_at"] is not None

        gate_response = client.get("/api/v1/approval-gates")
        gate_id = gate_response.json()[0]["id"]
        approve_response = client.post(
            f"/api/v1/approval-gates/{gate_id}/transition",
            json={"gate_status": "approved", "notes": "Sample passed review."},
        )
        assert approve_response.status_code == 200
        assert approve_response.json()["gate_status"] == "approved"
        assert approve_response.json()["decided_at"] is not None


def test_validation_sprint_creation_generates_work_items_and_syncs(session):
    client, fake_client = build_client_with_fake_sync(session)
    with client:
        response = client.post(
            "/api/v1/validation-sprints",
            json={
                "product_opportunity_id": 1,
                "experiment_id": 1,
                "sprint_name": "Backup Validation Sprint",
                "primary_market": "united_states",
                "channel": "store_plus_organic",
                "objective": "Validate the backup product path if the primary product fails.",
                "hypothesis": "A simple utility product can earn early demand signal through store plus organic content.",
                "budget_cap_zar": 600.0,
                "organic_content_count_target": 7,
                "micro_paid_test_enabled": False,
                "success_criteria": "Continue only if the signal quality is strong enough to justify more work.",
                "review_summary": "New sprint opened for structured testing.",
                "status": "planned",
                "founder_decision": "pending",
                "sprint_start_on": "2026-03-19",
                "sprint_end_on": "2026-04-02",
            },
        )

        assert response.status_code == 201
        created = response.json()
        assert created["sync_status"] == "synced"

        work_items_response = client.get("/api/v1/work-items")
        sprint_items = [item for item in work_items_response.json() if item["validation_sprint_id"] == created["id"]]
        assert len(sprint_items) == 14
        titles = {item["title"] for item in sprint_items}
        assert "Produce the market decision pack" in titles
        assert "Prepare the storefront brief" in titles
        assert fake_client.file_calls


def test_market_decision_launch_readiness_and_storefront_records_support_detail_patch_and_sync(session):
    client, fake_client = build_client_with_fake_sync(session)
    with client:
        pack_response = client.post(
            "/api/v1/market-decision-packs",
            json={
                "product_opportunity_id": 1,
                "validation_sprint_id": 1,
                "recommended_market": "south_africa",
                "status": "recommended",
                "confidence_score": 0.81,
                "south_africa_weighted_score": 8.8,
                "united_states_weighted_score": 7.3,
                "demand_quality_notes": "Demand is strong enough for a local first launch.",
                "competition_intensity_notes": "South Africa keeps the bar manageable for a solo founder.",
                "delivery_complexity_notes": "Local fulfilment is simpler than the first US launch.",
                "payment_provider_notes": "Payment setup is more straightforward locally.",
                "support_burden_notes": "Support load should stay narrow for the first site.",
                "margin_resilience_notes": "Margin survives an organic-first launch.",
                "recommendation_summary": "Launch South Africa first.",
            },
        )
        assert pack_response.status_code == 201
        pack_id = pack_response.json()["id"]

        patch_pack = client.patch(
            f"/api/v1/market-decision-packs/{pack_id}",
            json={"status": "founder_approved"},
        )
        assert patch_pack.status_code == 200
        assert patch_pack.json()["approved_market"] == "south_africa"

        checklist_response = client.post(
            "/api/v1/launch-readiness-checklists",
            json={
                "product_opportunity_id": 1,
                "validation_sprint_id": 1,
                "market_decision_pack_id": pack_id,
                "supplier_ready": True,
                "offer_ready": True,
                "creative_ready": True,
                "site_ready": False,
                "analytics_ready": False,
                "legal_ready": False,
                "payment_ready": False,
                "fulfillment_ready": True,
                "support_ready": False,
                "status": "in_progress",
                "blocking_summary": "Site stack is still incomplete.",
                "next_step": "Finish the storefront blockers.",
            },
        )
        assert checklist_response.status_code == 201
        checklist_id = checklist_response.json()["id"]
        assert checklist_response.json()["readiness_score_pct"] > 0

        brief_response = client.post(
            "/api/v1/storefront-briefs",
            json={
                "product_opportunity_id": 1,
                "validation_sprint_id": 1,
                "market_decision_pack_id": pack_id,
                "chosen_market": "south_africa",
                "storefront_name": "FurReset",
                "target_customer": "Pet owners in South Africa",
                "primary_problem": "Pet hair is difficult to remove from fabric surfaces.",
                "primary_offer": "Reusable roller with clear proof.",
                "pricing_summary": "One hero product and one bundle.",
                "headline_direction": "Show visible results quickly.",
                "page_strategy": "Single-product landing page plus policy pages.",
                "content_funnel": "Faceless clips into one checkout path.",
                "status": "draft",
            },
        )
        assert brief_response.status_code == 201
        brief_id = brief_response.json()["id"]

        spec_response = client.post(
            "/api/v1/site-build-specs",
            json={
                "product_opportunity_id": 1,
                "validation_sprint_id": 1,
                "storefront_brief_id": brief_id,
                "launch_readiness_checklist_id": checklist_id,
                "build_name": "FurReset MVP",
                "theme_direction": "Utility-first and clean.",
                "page_inventory": "Landing page, product page, FAQ, policies.",
                "copy_inputs": "Problem, proof, offer, objections.",
                "media_inputs": "Before-and-after clips and demo stills.",
                "analytics_requirements": "Track page view to purchase.",
                "policy_requirements": "Shipping, returns, privacy, terms.",
                "checkout_requirements": "Simple mobile checkout.",
                "fulfillment_requirements": "Local delivery promise.",
                "status": "draft",
            },
        )
        assert spec_response.status_code == 201

        sync_response = client.post(f"/api/v1/site-build-specs/{spec_response.json()['id']}/sync")
        assert sync_response.status_code == 200
        assert sync_response.json()["sync_status"] == "synced"
        assert fake_client.file_calls


def test_validation_sprint_transition_prevents_second_active_sprint(session):
    client, _ = build_client_with_fake_sync(session)
    with client:
        seed_transition = client.post("/api/v1/validation-sprints/1/transition", json={"status": "active"})
        assert seed_transition.status_code == 200

        create_response = client.post(
            "/api/v1/validation-sprints",
            json={
                "product_opportunity_id": 1,
                "experiment_id": 1,
                "sprint_name": "Second Active Sprint Attempt",
                "primary_market": "south_africa",
                "channel": "store_plus_organic",
                "objective": "Try to force a second live sprint.",
                "hypothesis": "This should fail because one sprint is already active.",
                "budget_cap_zar": 300.0,
                "organic_content_count_target": 5,
                "micro_paid_test_enabled": False,
                "status": "ready_for_approval",
                "founder_decision": "pending",
            },
        )
        second_sprint_id = create_response.json()["id"]

        transition_response = client.post(
            f"/api/v1/validation-sprints/{second_sprint_id}/transition",
            json={"status": "active"},
        )

        assert transition_response.status_code == 400
        assert "Only one validation sprint can be active" in transition_response.json()["detail"]


def test_work_item_transition_requires_blocked_reason(client):
    work_items = client.get("/api/v1/work-items").json()
    candidate = next(item for item in work_items if item["status"] == "todo")

    response = client.post(
        f"/api/v1/work-items/{candidate['id']}/transition",
        json={"status": "blocked"},
    )

    assert response.status_code == 400
    assert "Blocked work items must include a blocked reason" in response.json()["detail"]


def test_finance_snapshot_sync_endpoint_rejects_non_syncable_resource(client):
    finance_id = client.get("/api/v1/finance-snapshots").json()[0]["id"]
    response = client.post(f"/api/v1/finance-snapshots/{finance_id}/sync")

    assert response.status_code == 400
    assert "not configured for GitHub sync" in response.json()["detail"]


def test_evidence_item_detail_patch_fetch_and_sync(session, monkeypatch):
    client, fake_client = build_client_with_fake_sync(session)

    def fake_fetch_into_record(self, item):
        item.source_title = "Fetched competitor page"
        item.source_domain = "example.com"
        item.canonical_url = item.source_url
        item.extracted_summary = "Fetched summary from a live-like source."
        item.capture_status = EvidenceCaptureStatus.NEEDS_REVIEW
        item.last_fetched_at = datetime.now(UTC)
        item.freshness_date = date(2026, 3, 22)

    monkeypatch.setattr("app.api.EvidenceFetchService.fetch_into_record", fake_fetch_into_record)

    with client:
        create_response = client.post(
            "/api/v1/evidence-items",
            json={
                "product_opportunity_id": 1,
                "validation_sprint_id": 1,
                "evidence_kind": "competitor_page",
                "target_market": "south_africa",
                "source_url": "https://example.com/source",
                "source_title": "Manual competitor page",
                "source_domain": "example.com",
                "capture_status": "pending",
                "structured_notes": "Initial note before fetch.",
            },
        )
        assert create_response.status_code == 201
        evidence_id = create_response.json()["id"]

        detail_response = client.get(f"/api/v1/evidence-items/{evidence_id}")
        assert detail_response.status_code == 200
        assert detail_response.json()["source_title"] == "Manual competitor page"

        patch_response = client.patch(
            f"/api/v1/evidence-items/{evidence_id}",
            json={"founder_verdict": "useful"},
        )
        assert patch_response.status_code == 200
        assert patch_response.json()["founder_verdict"] == "useful"

        fetch_response = client.post(f"/api/v1/evidence-items/{evidence_id}/fetch")
        assert fetch_response.status_code == 200
        assert fetch_response.json()["capture_status"] == "needs_review"
        assert fetch_response.json()["github_path"].startswith("ops/evidence/generated/")

        sync_response = client.post(f"/api/v1/evidence-items/{evidence_id}/sync")
        assert sync_response.status_code == 200
        assert sync_response.json()["sync_status"] == "synced"
        assert fake_client.file_calls


def test_evidence_fetch_failure_marks_record_failed(session, monkeypatch):
    client, _ = build_client_with_fake_sync(session)

    def fail_fetch(self, item):
        raise EvidenceFetchError("Unable to fetch source URL")

    monkeypatch.setattr("app.api.EvidenceFetchService.fetch_into_record", fail_fetch)

    with client:
        create_response = client.post(
            "/api/v1/evidence-items",
            json={
                "product_opportunity_id": 1,
                "validation_sprint_id": 1,
                "evidence_kind": "market_page",
                "target_market": "south_africa",
                "source_url": "https://example.com/unreachable",
                "source_title": "Unreachable source",
                "source_domain": "example.com",
                "capture_status": "pending",
                "structured_notes": "Will fail.",
            },
        )
        evidence_id = create_response.json()["id"]

        fetch_response = client.post(f"/api/v1/evidence-items/{evidence_id}/fetch")
        assert fetch_response.status_code == 400
        assert "Unable to fetch source URL" in fetch_response.json()["detail"]

        detail_response = client.get(f"/api/v1/evidence-items/{evidence_id}")
        assert detail_response.status_code == 200
        assert detail_response.json()["capture_status"] == "failed"


def test_agent_run_evidence_rules_require_links_for_market_decision(session):
    client, _ = build_client_with_fake_sync(session)
    weekly_control_tower_agent = session.exec(select(Agent).where(Agent.name == "Weekly Control Tower Agent")).first()
    with client:
        response = client.post(
            "/api/v1/agent-runs",
            json={
                "agent_id": weekly_control_tower_agent.id,
                "product_opportunity_id": 1,
                "validation_sprint_id": 1,
                "artifact_type": "market_decision_pack",
                "run_status": "ready_for_review",
                "summary": "Draft recommendation without evidence.",
                "output_markdown": "No evidence linked.",
            },
        )

        assert response.status_code == 400
        assert "requires linked evidence items" in response.json()["detail"]


def test_agent_run_accepts_evidence_links(session):
    client, _ = build_client_with_fake_sync(session)
    weekly_control_tower_agent = session.exec(select(Agent).where(Agent.name == "Weekly Control Tower Agent")).first()
    with client:
        evidence_id = client.get("/api/v1/evidence-items").json()[0]["id"]
        response = client.post(
            "/api/v1/agent-runs",
            json={
                "agent_id": weekly_control_tower_agent.id,
                "product_opportunity_id": 1,
                "validation_sprint_id": 1,
                "artifact_type": "market_decision_pack",
                "run_status": "ready_for_review",
                "summary": "Recommendation with evidence.",
                "output_markdown": "Evidence-linked recommendation.",
                "evidence_item_ids": [evidence_id],
            },
        )

        assert response.status_code == 201
        assert response.json()["evidence_item_ids"] == [evidence_id]
