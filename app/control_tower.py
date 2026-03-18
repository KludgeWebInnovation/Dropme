from datetime import UTC, datetime

from sqlmodel import Session, select

from app.models import (
    Agent,
    AgentStatus,
    ApprovalGate,
    Experiment,
    ExperimentStatus,
    FinanceSnapshot,
    GateStatus,
    OpportunityStatus,
    ProductOpportunity,
    Workflow,
    WorkflowStatus,
)
from app.schemas import (
    AgentRead,
    ApprovalGateRead,
    ControlTowerSnapshot,
    FinanceSnapshotRead,
    ProductOpportunityRead,
    WorkflowRead,
)


def build_control_tower_snapshot(session: Session) -> ControlTowerSnapshot:
    latest_finance = session.exec(
        select(FinanceSnapshot).order_by(FinanceSnapshot.recorded_on.desc(), FinanceSnapshot.id.desc())
    ).first()
    top_opportunities = session.exec(
        select(ProductOpportunity).order_by(ProductOpportunity.score.desc(), ProductOpportunity.created_at.desc()).limit(5)
    ).all()
    open_gates = session.exec(
        select(ApprovalGate)
        .where(ApprovalGate.gate_status.in_([GateStatus.PENDING, GateStatus.BLOCKED]))
        .order_by(ApprovalGate.created_at.desc())
    ).all()
    active_agents = session.exec(
        select(Agent).where(Agent.status == AgentStatus.ACTIVE).order_by(Agent.name)
    ).all()
    active_workflows = session.exec(
        select(Workflow).where(Workflow.status == WorkflowStatus.ACTIVE).order_by(Workflow.name)
    ).all()

    active_experiment_count = len(
        session.exec(
            select(Experiment).where(Experiment.status.in_([ExperimentStatus.PLANNED, ExperimentStatus.RUNNING]))
        ).all()
    )
    live_product_count = len(
        session.exec(select(ProductOpportunity).where(ProductOpportunity.status == OpportunityStatus.LIVE)).all()
    )
    research_candidate_count = len(
        session.exec(
            select(ProductOpportunity).where(
                ProductOpportunity.status.in_(
                    [
                        OpportunityStatus.RESEARCHING,
                        OpportunityStatus.GATE_REVIEW,
                        OpportunityStatus.APPROVED_FOR_TEST,
                        OpportunityStatus.TESTING,
                    ]
                )
            )
        ).all()
    )
    budget_used = 0.0
    budget_cap = 0.0
    if latest_finance:
        budget_used = (
            latest_finance.ad_spend_zar
            + latest_finance.software_spend_zar
            + latest_finance.sample_spend_zar
        )
        budget_cap = latest_finance.monthly_budget_cap_zar

    return ControlTowerSnapshot(
        as_of=datetime.now(UTC),
        monthly_budget_cap_zar=budget_cap,
        monthly_spend_used_zar=budget_used,
        monthly_budget_remaining_zar=max(budget_cap - budget_used, 0.0),
        active_experiment_count=active_experiment_count,
        live_product_count=live_product_count,
        research_candidate_count=research_candidate_count,
        open_gate_count=len(open_gates),
        finance_snapshot=FinanceSnapshotRead.model_validate(latest_finance) if latest_finance else None,
        top_opportunities=[ProductOpportunityRead.model_validate(item) for item in top_opportunities],
        open_gates=[ApprovalGateRead.model_validate(item) for item in open_gates],
        active_agents=[AgentRead.model_validate(item) for item in active_agents],
        active_workflows=[WorkflowRead.model_validate(item) for item in active_workflows],
    )
