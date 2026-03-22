from fastapi.testclient import TestClient

from app.database import get_session
from app.github_sync import FileSyncResponse, GitHubSyncService, IssueSyncResponse
from app.main import create_app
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


def build_web_client_with_fake_sync(session):
    app = create_app(run_startup=False)
    fake_client = FakeGitHubClient()

    def override_get_session():
        yield session

    def override_sync_service():
        return GitHubSyncService(client=fake_client)

    app.dependency_overrides[get_session] = override_get_session
    app.dependency_overrides[get_sync_service] = override_sync_service
    return TestClient(app), fake_client


def test_resource_list_and_detail_pages_render(session):
    client, _ = build_web_client_with_fake_sync(session)
    with client:
        list_response = client.get("/records/product-opportunities")
        assert list_response.status_code == 200
        assert "Product Opportunities" in list_response.text

        detail_response = client.get("/records/product-opportunities/1")
        assert detail_response.status_code == 200
        assert "Edit Record #1" in detail_response.text


def test_create_product_opportunity_through_founder_form(session):
    client, _ = build_web_client_with_fake_sync(session)
    with client:
        response = client.post(
            "/records/product-opportunities",
            data={
                "name": "Magnetic Cable Holder",
                "category": "desk_utility",
                "brand_angle": "simple desk reset brand",
                "target_market": "dual_track",
                "product_type": "physical",
                "problem_statement": "People want charging cables to stay fixed in place at the desk.",
                "selling_price_target_zar": "179",
                "landed_cost_estimate_zar": "49",
                "gross_margin_estimate_pct": "72",
                "score": "81",
                "risk_level": "low",
                "notes": "Good fit for short-form demonstration content.",
            },
            follow_redirects=False,
        )
        assert response.status_code == 303
        assert "/records/product-opportunities/" in response.headers["location"]


def test_validation_sprint_and_work_item_pages_render(session):
    client, _ = build_web_client_with_fake_sync(session)
    with client:
        sprint_response = client.get("/records/validation-sprints")
        assert sprint_response.status_code == 200
        assert "Validation Sprints" in sprint_response.text

        work_items_response = client.get("/records/work-items")
        assert work_items_response.status_code == 200
        assert "Work Items" in work_items_response.text

        agent_runs_response = client.get("/records/agent-runs")
        assert agent_runs_response.status_code == 200
        assert "Agent Runs" in agent_runs_response.text


def test_founder_cockpit_pages_render(session):
    client, _ = build_web_client_with_fake_sync(session)
    with client:
        pipeline_response = client.get("/pipeline")
        assert pipeline_response.status_code == 200
        assert "One-Product Flow Board" in pipeline_response.text

        market_response = client.get("/market-decision")
        assert market_response.status_code == 200
        assert "South Africa vs United States" in market_response.text

        sprint_command_response = client.get("/sprint-command")
        assert sprint_command_response.status_code == 200
        assert "Active Validation Sprint" in sprint_command_response.text
        assert "Evidence Requirements" in sprint_command_response.text

        readiness_response = client.get("/launch-readiness")
        assert readiness_response.status_code == 200
        assert "Site Build And Launch Checklist" in readiness_response.text

        evidence_response = client.get("/evidence-inbox")
        assert evidence_response.status_code == 200
        assert "Live Evidence Inbox" in evidence_response.text
        assert "South Africa marketplace scan for reusable pet hair removers" in evidence_response.text


def test_weekly_review_sync_fails_soft_without_config(client):
    response = client.post("/weekly-review/sync", follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"].startswith("/weekly-review?message=")
