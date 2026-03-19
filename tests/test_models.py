from sqlmodel import select

from app.control_tower import build_control_tower_snapshot
from app.models import ApprovalGate, MarketStudy, ProductOpportunity, Workflow


def test_seeded_relationships(session):
    opportunity = session.exec(select(ProductOpportunity)).first()

    assert opportunity is not None
    assert opportunity.name == "Reusable Pet Hair Remover Roller"

    studies = session.exec(
        select(MarketStudy).where(MarketStudy.product_opportunity_id == opportunity.id)
    ).all()
    gates = session.exec(
        select(ApprovalGate).where(ApprovalGate.product_opportunity_id == opportunity.id)
    ).all()

    assert len(studies) == 2
    assert len(gates) == 2


def test_control_tower_rollup(session):
    snapshot = build_control_tower_snapshot(session)

    assert snapshot.research_candidate_count == 2
    assert snapshot.live_product_count == 0
    assert snapshot.active_experiment_count == 1
    assert snapshot.active_validation_sprint_count == 1
    assert snapshot.monthly_spend_used_zar == 1280.0
    assert snapshot.monthly_budget_remaining_zar == 2720.0
    assert snapshot.blocked_work_items
    assert snapshot.recent_agent_runs
    assert snapshot.last_decision is not None


def test_seeded_workflows_exist(session):
    workflows = session.exec(select(Workflow)).all()

    assert len(workflows) == 7
    assert any(item.name == "Weekly Control Tower Review" for item in workflows)
    assert any(item.name == "Validation Sprint Loop" for item in workflows)
