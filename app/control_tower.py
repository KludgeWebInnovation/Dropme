from datetime import UTC, date, datetime, timedelta

from sqlmodel import Session, select

from app.models import (
    Agent,
    AgentRun,
    AgentStatus,
    ApprovalGate,
    Decision,
    Experiment,
    ExperimentStatus,
    FinanceSnapshot,
    GateStatus,
    MarketStudy,
    OpportunityStatus,
    ProductOpportunity,
    Supplier,
    SyncStatus,
    ValidationSprint,
    ValidationSprintStatus,
    WorkItem,
    WorkItemPriority,
    WorkItemStatus,
    Workflow,
    WorkflowStatus,
)
from app.schemas import (
    AgentRead,
    AgentRunRead,
    ApprovalGateRead,
    ControlTowerSnapshot,
    DecisionRead,
    FinanceSnapshotRead,
    NextActionRead,
    ProductOpportunityRead,
    SyncFailureRead,
    ValidationSprintRead,
    WorkItemRead,
    WorkflowRead,
)

SYNC_FAILURE_MODELS = (
    ("product opportunity", "product-opportunities", ProductOpportunity),
    ("market study", "market-studies", MarketStudy),
    ("supplier", "suppliers", Supplier),
    ("experiment", "experiments", Experiment),
    ("approval gate", "approval-gates", ApprovalGate),
    ("decision", "decisions", Decision),
    ("validation sprint", "validation-sprints", ValidationSprint),
    ("agent run", "agent-runs", AgentRun),
)

PRIORITY_RANK = {
    WorkItemPriority.HIGH: 0,
    WorkItemPriority.MEDIUM: 1,
    WorkItemPriority.LOW: 2,
}


def build_sync_failures(session: Session) -> list[SyncFailureRead]:
    items: list[SyncFailureRead] = []
    for resource_type, resource_key, model in SYNC_FAILURE_MODELS:
        records = session.exec(select(model).where(model.sync_status == SyncStatus.SYNC_FAILED)).all()
        for record in records:
            title = (
                getattr(record, "name", None)
                or getattr(record, "title", None)
                or getattr(record, "gate_name", None)
                or getattr(record, "sprint_name", None)
                or getattr(record, "summary", None)
            )
            items.append(
                SyncFailureRead(
                    resource_type=resource_type,
                    record_id=record.id,
                    title=title or f"{resource_type.title()} #{record.id}",
                    detail=record.last_sync_error or "Last GitHub sync failed.",
                    href=f"/records/{resource_key}/{record.id}",
                )
            )
    return items


def build_next_action_queue(
    *,
    actionable_work_items: list[WorkItem],
    blocked_work_items: list[WorkItem],
    due_gates: list[ApprovalGate],
    sync_failures: list[SyncFailureRead],
    budget_warning: str | None,
    top_opportunities: list[ProductOpportunity],
    active_validation_sprints: list[ValidationSprint],
) -> list[NextActionRead]:
    queue: list[NextActionRead] = []

    for item in blocked_work_items[:3]:
        queue.append(
            NextActionRead(
                title=f"Unblock: {item.title}",
                detail=item.blocked_reason or item.description,
                href=f"/records/work-items/{item.id}",
                priority="high",
            )
        )

    for failure in sync_failures[:3]:
        queue.append(
            NextActionRead(
                title=f"Resolve GitHub sync failure for {failure.title}",
                detail=failure.detail,
                href=failure.href,
                priority="high",
            )
        )

    for gate in due_gates[:3]:
        queue.append(
            NextActionRead(
                title=f"Review gate: {gate.gate_name}",
                detail=f"Gate is {gate.gate_status.value.replace('_', ' ')} and due on {gate.due_date or 'unscheduled'}.",
                href=f"/records/approval-gates/{gate.id}",
                priority="high",
            )
        )

    if budget_warning:
        queue.append(
            NextActionRead(
                title="Review monthly budget burn",
                detail=budget_warning,
                href="/records/finance-snapshots",
                priority="high",
            )
        )

    for item in actionable_work_items[:4]:
        queue.append(
            NextActionRead(
                title=item.title,
                detail=item.next_step or item.description,
                href=f"/records/work-items/{item.id}",
                priority=item.priority.value,
            )
        )

    if not active_validation_sprints and top_opportunities:
        lead = top_opportunities[0]
        queue.append(
            NextActionRead(
                title=f"Start a validation sprint for {lead.name}",
                detail="No active sprint is moving through the 1-product factory. Convert the strongest opportunity into the next sprint.",
                href=f"/records/product-opportunities/{lead.id}",
                priority="medium",
            )
        )

    return queue[:8]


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
    due_cutoff = date.today() + timedelta(days=7)
    due_gates = session.exec(
        select(ApprovalGate)
        .where(ApprovalGate.gate_status.in_([GateStatus.PENDING, GateStatus.BLOCKED]))
        .where(ApprovalGate.due_date.is_not(None))
        .where(ApprovalGate.due_date <= due_cutoff)
        .order_by(ApprovalGate.due_date.asc())
    ).all()
    active_agents = session.exec(select(Agent).where(Agent.status == AgentStatus.ACTIVE).order_by(Agent.name)).all()
    active_workflows = session.exec(
        select(Workflow).where(Workflow.status == WorkflowStatus.ACTIVE).order_by(Workflow.name)
    ).all()
    active_validation_sprints = session.exec(
        select(ValidationSprint)
        .where(ValidationSprint.status.notin_([ValidationSprintStatus.COMPLETED, ValidationSprintStatus.KILLED]))
        .order_by(ValidationSprint.created_at.desc())
    ).all()
    blocked_work_items = session.exec(
        select(WorkItem)
        .where(WorkItem.status == WorkItemStatus.BLOCKED)
        .order_by(WorkItem.updated_at.desc())
    ).all()
    actionable_work_items = session.exec(
        select(WorkItem)
        .where(WorkItem.status.in_([WorkItemStatus.TODO, WorkItemStatus.IN_PROGRESS]))
        .order_by(WorkItem.created_at.asc())
    ).all()
    actionable_work_items.sort(
        key=lambda item: (
            PRIORITY_RANK[item.priority],
            item.due_date or date.max,
            0 if item.requires_founder_approval else 1,
            item.created_at,
        )
    )
    recent_agent_runs = session.exec(select(AgentRun).order_by(AgentRun.created_at.desc()).limit(5)).all()
    last_decision = session.exec(select(Decision).order_by(Decision.decided_on.desc(), Decision.created_at.desc())).first()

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
        budget_used = latest_finance.ad_spend_zar + latest_finance.software_spend_zar + latest_finance.sample_spend_zar
        budget_cap = latest_finance.monthly_budget_cap_zar

    budget_warning = None
    if budget_cap:
        spend_ratio = budget_used / budget_cap
        if spend_ratio >= 1:
            budget_warning = "Monthly spend has reached or exceeded the current cap. Freeze new spend until founder review."
        elif spend_ratio >= 0.8:
            budget_warning = "Monthly spend is above 80 percent of the cap. Keep new tests tightly constrained."

    sync_failures = build_sync_failures(session)
    next_action_queue = build_next_action_queue(
        actionable_work_items=actionable_work_items,
        blocked_work_items=blocked_work_items,
        due_gates=due_gates,
        sync_failures=sync_failures,
        budget_warning=budget_warning,
        top_opportunities=top_opportunities,
        active_validation_sprints=active_validation_sprints,
    )

    return ControlTowerSnapshot(
        as_of=datetime.now(UTC),
        monthly_budget_cap_zar=budget_cap,
        monthly_spend_used_zar=budget_used,
        monthly_budget_remaining_zar=max(budget_cap - budget_used, 0.0),
        active_experiment_count=active_experiment_count,
        active_validation_sprint_count=len(active_validation_sprints),
        live_product_count=live_product_count,
        research_candidate_count=research_candidate_count,
        open_gate_count=len(open_gates),
        finance_snapshot=FinanceSnapshotRead.model_validate(latest_finance) if latest_finance else None,
        top_opportunities=[ProductOpportunityRead.model_validate(item) for item in top_opportunities],
        open_gates=[ApprovalGateRead.model_validate(item) for item in open_gates],
        due_gates=[ApprovalGateRead.model_validate(item) for item in due_gates],
        active_validation_sprints=[ValidationSprintRead.model_validate(item) for item in active_validation_sprints],
        blocked_work_items=[WorkItemRead.model_validate(item) for item in blocked_work_items],
        recent_agent_runs=[AgentRunRead.model_validate(item) for item in recent_agent_runs],
        active_agents=[AgentRead.model_validate(item) for item in active_agents],
        active_workflows=[WorkflowRead.model_validate(item) for item in active_workflows],
        sync_failures=sync_failures,
        next_action_queue=next_action_queue,
        last_decision=DecisionRead.model_validate(last_decision) if last_decision else None,
        budget_warning=budget_warning,
    )
