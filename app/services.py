from collections.abc import Iterable
from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlmodel import Session, select

from app.github_sync import GitHubSyncService, SyncOutcome
from app.models import (
    Agent,
    AgentRun,
    AgentRunStatus,
    ApprovalGate,
    ArtifactType,
    Decision,
    EvidenceCaptureStatus,
    EvidenceItem,
    Experiment,
    ExperimentStatus,
    FinanceSnapshot,
    GateStatus,
    LaunchReadinessChecklist,
    LaunchReadinessStatus,
    MarketStudy,
    MarketDecisionPack,
    MarketDecisionStatus,
    OpportunityStatus,
    ProductOpportunity,
    SprintDecision,
    SiteBuildSpec,
    StorefrontBrief,
    StorefrontBriefStatus,
    Supplier,
    ValidationSprint,
    ValidationSprintStatus,
    WorkItem,
    WorkItemPriority,
    WorkItemStatus,
    utc_now,
)

SYNCABLE_MODELS = (
    ProductOpportunity,
    MarketStudy,
    Supplier,
    Experiment,
    ApprovalGate,
    Decision,
    ValidationSprint,
    AgentRun,
    EvidenceItem,
    MarketDecisionPack,
    LaunchReadinessChecklist,
    StorefrontBrief,
    SiteBuildSpec,
)

OPPORTUNITY_TRANSITIONS = {
    OpportunityStatus.BACKLOG: {OpportunityStatus.RESEARCHING, OpportunityStatus.REJECTED},
    OpportunityStatus.RESEARCHING: {OpportunityStatus.GATE_REVIEW, OpportunityStatus.BACKLOG, OpportunityStatus.REJECTED},
    OpportunityStatus.GATE_REVIEW: {
        OpportunityStatus.APPROVED_FOR_TEST,
        OpportunityStatus.RESEARCHING,
        OpportunityStatus.REJECTED,
    },
    OpportunityStatus.APPROVED_FOR_TEST: {
        OpportunityStatus.TESTING,
        OpportunityStatus.GATE_REVIEW,
        OpportunityStatus.REJECTED,
    },
    OpportunityStatus.TESTING: {OpportunityStatus.LIVE, OpportunityStatus.APPROVED_FOR_TEST, OpportunityStatus.REJECTED},
    OpportunityStatus.LIVE: {OpportunityStatus.REJECTED},
    OpportunityStatus.REJECTED: {OpportunityStatus.RESEARCHING},
}

EXPERIMENT_TRANSITIONS = {
    ExperimentStatus.PLANNED: {ExperimentStatus.RUNNING, ExperimentStatus.KILLED},
    ExperimentStatus.RUNNING: {ExperimentStatus.PAUSED, ExperimentStatus.COMPLETED, ExperimentStatus.KILLED},
    ExperimentStatus.PAUSED: {ExperimentStatus.RUNNING, ExperimentStatus.KILLED},
    ExperimentStatus.COMPLETED: set(),
    ExperimentStatus.KILLED: set(),
}

APPROVAL_GATE_TRANSITIONS = {
    GateStatus.PENDING: {GateStatus.APPROVED, GateStatus.REJECTED, GateStatus.BLOCKED},
    GateStatus.BLOCKED: {GateStatus.PENDING, GateStatus.APPROVED, GateStatus.REJECTED},
    GateStatus.APPROVED: set(),
    GateStatus.REJECTED: set(),
}

VALIDATION_SPRINT_TRANSITIONS = {
    ValidationSprintStatus.PLANNED: {ValidationSprintStatus.READY_FOR_APPROVAL, ValidationSprintStatus.KILLED},
    ValidationSprintStatus.READY_FOR_APPROVAL: {
        ValidationSprintStatus.ACTIVE,
        ValidationSprintStatus.PLANNED,
        ValidationSprintStatus.KILLED,
    },
    ValidationSprintStatus.ACTIVE: {ValidationSprintStatus.REVIEW, ValidationSprintStatus.KILLED},
    ValidationSprintStatus.REVIEW: {
        ValidationSprintStatus.ITERATING,
        ValidationSprintStatus.COMPLETED,
        ValidationSprintStatus.KILLED,
    },
    ValidationSprintStatus.ITERATING: {
        ValidationSprintStatus.READY_FOR_APPROVAL,
        ValidationSprintStatus.ACTIVE,
        ValidationSprintStatus.KILLED,
    },
    ValidationSprintStatus.COMPLETED: set(),
    ValidationSprintStatus.KILLED: set(),
}

WORK_ITEM_TRANSITIONS = {
    WorkItemStatus.TODO: {WorkItemStatus.IN_PROGRESS, WorkItemStatus.BLOCKED, WorkItemStatus.DONE, WorkItemStatus.CANCELLED},
    WorkItemStatus.IN_PROGRESS: {
        WorkItemStatus.BLOCKED,
        WorkItemStatus.DONE,
        WorkItemStatus.CANCELLED,
    },
    WorkItemStatus.BLOCKED: {WorkItemStatus.TODO, WorkItemStatus.IN_PROGRESS, WorkItemStatus.CANCELLED},
    WorkItemStatus.DONE: set(),
    WorkItemStatus.CANCELLED: set(),
}

DEFAULT_SPRINT_WORK_ITEMS = (
    {
        "title": "Run dual-market research sweep",
        "description": "Produce an opportunity brief comparing South Africa and the United States for {product_name}.",
        "agent_name": "Market Research Agent",
        "artifact_type": ArtifactType.OPPORTUNITY_BRIEF,
        "priority": WorkItemPriority.HIGH,
        "due_offset_days": 1,
        "next_step": "Update the market evidence and call out the strongest launch market signal.",
        "requires_founder_approval": False,
    },
    {
        "title": "Score and shortlist the validation candidate",
        "description": "Convert the research into a scored shortlist and explain why {product_name} is primary or backup.",
        "agent_name": "Product Triage Agent",
        "artifact_type": ArtifactType.OPPORTUNITY_SCORECARD,
        "priority": WorkItemPriority.HIGH,
        "due_offset_days": 2,
        "next_step": "Apply the product-opportunity scorecard and reject weak options explicitly.",
        "requires_founder_approval": False,
    },
    {
        "title": "Founder shortlist approval",
        "description": "Approve one primary product and one backup before more spend is released.",
        "agent_name": None,
        "artifact_type": None,
        "priority": WorkItemPriority.HIGH,
        "due_offset_days": 2,
        "next_step": "Confirm the primary product for the sprint and keep a backup on hold.",
        "requires_founder_approval": True,
    },
    {
        "title": "Validate supplier and unit economics",
        "description": "Pressure-test landed cost, delivery promise, and contribution margin for {product_name}.",
        "agent_name": "Supplier & Unit Economics Agent",
        "artifact_type": ArtifactType.SUPPLIER_ECONOMICS_SHEET,
        "priority": WorkItemPriority.HIGH,
        "due_offset_days": 4,
        "next_step": "Kill the sprint early if the economics or supplier reliability are weak.",
        "requires_founder_approval": False,
    },
    {
        "title": "Founder go or no-go on sourcing and launch prep",
        "description": "Release or stop sample, supplier, and launch-prep spend for the active validation sprint.",
        "agent_name": None,
        "artifact_type": None,
        "priority": WorkItemPriority.HIGH,
        "due_offset_days": 5,
        "next_step": "Approve only if the product clears the low-risk and margin gates.",
        "requires_founder_approval": True,
    },
    {
        "title": "Draft offer and positioning brief",
        "description": "Define the angle, bundle, pricing, and objections for {product_name}.",
        "agent_name": "Offer & Positioning Agent",
        "artifact_type": ArtifactType.OFFER_BRIEF,
        "priority": WorkItemPriority.MEDIUM,
        "due_offset_days": 6,
        "next_step": "Focus the offer around a single pain point and proof mechanism.",
        "requires_founder_approval": False,
    },
    {
        "title": "Draft faceless creative brief",
        "description": "Prepare 7-10 organic content hooks and 2-3 creative variants for {product_name}.",
        "agent_name": "Creative Brief Agent",
        "artifact_type": ArtifactType.CREATIVE_BRIEF,
        "priority": WorkItemPriority.MEDIUM,
        "due_offset_days": 7,
        "next_step": "Prioritize demonstration-style content the founder can publish without being on camera.",
        "requires_founder_approval": False,
    },
    {
        "title": "Produce the market decision pack",
        "description": "Compare South Africa and the United States and recommend one launch market for {product_name}.",
        "agent_name": "Weekly Control Tower Agent",
        "artifact_type": ArtifactType.MARKET_DECISION_PACK,
        "priority": WorkItemPriority.HIGH,
        "due_offset_days": 8,
        "next_step": "Force the evidence into one market recommendation with confidence and tradeoffs.",
        "requires_founder_approval": False,
    },
    {
        "title": "Founder market approval",
        "description": "Approve one launch market only before any storefront work starts.",
        "agent_name": None,
        "artifact_type": None,
        "priority": WorkItemPriority.HIGH,
        "due_offset_days": 9,
        "next_step": "Choose one market and lock it for the first live site.",
        "requires_founder_approval": True,
    },
    {
        "title": "Update launch readiness checklist",
        "description": "Track supplier, offer, creative, analytics, policy, payment, and support readiness for {product_name}.",
        "agent_name": "Weekly Control Tower Agent",
        "artifact_type": ArtifactType.LAUNCH_READINESS_CHECKLIST,
        "priority": WorkItemPriority.HIGH,
        "due_offset_days": 10,
        "next_step": "Call out every missing item that blocks site build or launch.",
        "requires_founder_approval": False,
    },
    {
        "title": "Prepare the storefront brief",
        "description": "Create the handoff from the internal OS to the separate storefront for {product_name}.",
        "agent_name": "Offer & Positioning Agent",
        "artifact_type": ArtifactType.STOREFRONT_BRIEF,
        "priority": WorkItemPriority.MEDIUM,
        "due_offset_days": 11,
        "next_step": "Lock the market, offer, page strategy, and support details before build starts.",
        "requires_founder_approval": False,
    },
    {
        "title": "Publish the site build spec",
        "description": "Package the page list, copy inputs, media inputs, and tracking requirements for the first real site.",
        "agent_name": "Weekly Control Tower Agent",
        "artifact_type": ArtifactType.SITE_BUILD_SPEC,
        "priority": WorkItemPriority.MEDIUM,
        "due_offset_days": 12,
        "next_step": "Make the separate storefront buildable without redoing strategy work.",
        "requires_founder_approval": False,
    },
    {
        "title": "Publish the validation sprint plan",
        "description": "Package the 14-day store plus organic test plan before launch.",
        "agent_name": "Weekly Control Tower Agent",
        "artifact_type": ArtifactType.VALIDATION_SPRINT_PLAN,
        "priority": WorkItemPriority.MEDIUM,
        "due_offset_days": 8,
        "next_step": "Confirm budget cap, launch sequence, and the explicit kill, iterate, continue criteria.",
        "requires_founder_approval": False,
    },
    {
        "title": "Route the weekly review decision",
        "description": "Close the weekly review with a kill, iterate, or continue decision for {product_name}.",
        "agent_name": "Weekly Control Tower Agent",
        "artifact_type": ArtifactType.WEEKLY_REVIEW,
        "priority": WorkItemPriority.HIGH,
        "due_offset_days": 14,
        "next_step": "Summarize signal quality, blockers, and the next founder call.",
        "requires_founder_approval": True,
    },
)


def get_sync_service() -> GitHubSyncService:
    return GitHubSyncService()


READINESS_CHECK_FIELDS = (
    "supplier_ready",
    "offer_ready",
    "creative_ready",
    "site_ready",
    "analytics_ready",
    "legal_ready",
    "payment_ready",
    "fulfillment_ready",
    "support_ready",
)

EVIDENCE_REQUIRED_ARTIFACTS = {
    ArtifactType.SUPPLIER_ECONOMICS_SHEET,
    ArtifactType.MARKET_DECISION_PACK,
}


def get_record_or_404(session: Session, model, record_id: int):
    record = session.get(model, record_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{model.__name__} {record_id} not found.")
    return record


def apply_partial_update(record, payload) -> None:
    updates = payload.model_dump(exclude_unset=True)
    for field_name, value in updates.items():
        setattr(record, field_name, value)
    if hasattr(record, "updated_at"):
        record.updated_at = utc_now()


def refresh_launch_readiness(checklist: LaunchReadinessChecklist) -> LaunchReadinessChecklist:
    readiness_points = sum(1 for field_name in READINESS_CHECK_FIELDS if getattr(checklist, field_name))
    checklist.readiness_score_pct = round((readiness_points / len(READINESS_CHECK_FIELDS)) * 100, 1)
    return checklist


def prepare_record_for_persist(record) -> None:
    if isinstance(record, LaunchReadinessChecklist):
        refresh_launch_readiness(record)
    if isinstance(record, EvidenceItem):
        if record.capture_status != EvidenceCaptureStatus.PENDING and record.captured_at is None:
            record.captured_at = utc_now()
        if record.last_fetched_at is not None and record.freshness_date is None:
            record.freshness_date = record.last_fetched_at.date()
    if isinstance(record, MarketDecisionPack):
        if record.status == MarketDecisionStatus.FOUNDER_APPROVED:
            if record.approved_market is None:
                record.approved_market = record.recommended_market
            if record.approved_at is None:
                record.approved_at = utc_now()
        elif record.status != MarketDecisionStatus.FOUNDER_APPROVED:
            record.approved_at = None
    if isinstance(record, StorefrontBrief):
        if record.status == StorefrontBriefStatus.READY_FOR_BUILD and record.ready_for_build_at is None:
            record.ready_for_build_at = utc_now()
    if hasattr(record, "updated_at") and getattr(record, "updated_at", None) is None:
        record.updated_at = utc_now()


def persist_record(session: Session, record):
    prepare_record_for_persist(record)
    session.add(record)
    session.commit()
    session.refresh(record)
    return record


def should_sync(record) -> bool:
    return isinstance(record, SYNCABLE_MODELS)


def persist_and_maybe_sync(session: Session, record, sync_service: GitHubSyncService) -> tuple[object, SyncOutcome | None]:
    persist_record(session, record)
    if should_sync(record):
        return record, sync_service.sync_record(session, record)
    return record, None


def _resolve_evidence_items(session: Session, evidence_item_ids: list[int]) -> list[EvidenceItem]:
    if not evidence_item_ids:
        return []
    items = session.exec(select(EvidenceItem).where(EvidenceItem.id.in_(evidence_item_ids))).all()
    found_ids = {item.id for item in items}
    missing_ids = [item_id for item_id in evidence_item_ids if item_id not in found_ids]
    if missing_ids:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Evidence items not found: {', '.join(str(item_id) for item_id in missing_ids)}.",
        )
    items_by_id = {item.id: item for item in items}
    return [items_by_id[item_id] for item_id in evidence_item_ids if item_id in items_by_id]


def validate_agent_run_evidence(run: AgentRun, evidence_item_ids: list[int]) -> None:
    if run.artifact_type in EVIDENCE_REQUIRED_ARTIFACTS and run.run_status != AgentRunStatus.DRAFT and not evidence_item_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This agent run requires linked evidence items before it can move beyond draft.",
        )


def persist_agent_run(session: Session, run: AgentRun, evidence_item_ids: list[int] | None = None) -> AgentRun:
    resolved_ids = evidence_item_ids if evidence_item_ids is not None else [item.id for item in run.evidence_items if item.id is not None]
    validate_agent_run_evidence(run, resolved_ids)
    persist_record(session, run)
    if evidence_item_ids is not None:
        run.evidence_items = _resolve_evidence_items(session, evidence_item_ids)
        session.add(run)
        session.commit()
        session.refresh(run)
    return run


def persist_agent_run_and_maybe_sync(
    session: Session,
    run: AgentRun,
    evidence_item_ids: list[int] | None,
    sync_service: GitHubSyncService,
) -> tuple[AgentRun, SyncOutcome | None]:
    run = persist_agent_run(session, run, evidence_item_ids)
    if should_sync(run):
        return run, sync_service.sync_record(session, run)
    return run, None


def persist_validation_sprint(
    session: Session,
    sprint: ValidationSprint,
    sync_service: GitHubSyncService,
) -> tuple[ValidationSprint, SyncOutcome | None]:
    persist_record(session, sprint)
    ensure_default_work_items(session, sprint)
    session.refresh(sprint)
    if should_sync(sprint):
        return sprint, sync_service.sync_record(session, sprint)
    return sprint, None


def manual_sync(session: Session, record, sync_service: GitHubSyncService) -> SyncOutcome:
    if not should_sync(record):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"{type(record).__name__} is not configured for GitHub sync.",
        )
    return sync_service.sync_record(session, record)


def _assert_transition(current, target, allowed_targets: dict) -> None:
    allowed = allowed_targets.get(current, set())
    if target not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Transition from {current.value} to {target.value} is not allowed.",
        )


def transition_product_opportunity(opportunity: ProductOpportunity, next_status: OpportunityStatus) -> ProductOpportunity:
    _assert_transition(opportunity.status, next_status, OPPORTUNITY_TRANSITIONS)
    opportunity.status = next_status
    opportunity.updated_at = utc_now()
    return opportunity


def transition_experiment(experiment: Experiment, next_status: ExperimentStatus) -> Experiment:
    _assert_transition(experiment.status, next_status, EXPERIMENT_TRANSITIONS)
    experiment.status = next_status
    if next_status == ExperimentStatus.RUNNING and experiment.started_at is None:
        experiment.started_at = utc_now()
    if next_status in {ExperimentStatus.COMPLETED, ExperimentStatus.KILLED}:
        experiment.ended_at = utc_now()
    return experiment


def transition_approval_gate(gate: ApprovalGate, next_status: GateStatus, notes: str | None = None) -> ApprovalGate:
    _assert_transition(gate.gate_status, next_status, APPROVAL_GATE_TRANSITIONS)
    gate.gate_status = next_status
    if notes:
        gate.notes = f"{gate.notes}\n\n{notes}".strip() if gate.notes else notes
    if next_status in {GateStatus.APPROVED, GateStatus.REJECTED}:
        gate.decided_at = utc_now()
    else:
        gate.decided_at = None
    return gate


def transition_validation_sprint(
    session: Session,
    sprint: ValidationSprint,
    next_status: ValidationSprintStatus,
) -> ValidationSprint:
    _assert_transition(sprint.status, next_status, VALIDATION_SPRINT_TRANSITIONS)
    if next_status == ValidationSprintStatus.ACTIVE:
        active_sprint = session.exec(
            select(ValidationSprint)
            .where(ValidationSprint.status == ValidationSprintStatus.ACTIVE)
            .where(ValidationSprint.id != sprint.id)
        ).first()
        if active_sprint:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only one validation sprint can be active at a time.",
            )
        if sprint.launched_at is None:
            sprint.launched_at = utc_now()
    if next_status == ValidationSprintStatus.REVIEW:
        sprint.reviewed_at = utc_now()
    if next_status == ValidationSprintStatus.ITERATING:
        sprint.founder_decision = SprintDecision.ITERATE
        sprint.reviewed_at = utc_now()
    if next_status == ValidationSprintStatus.COMPLETED:
        sprint.founder_decision = SprintDecision.CONTINUE
        sprint.reviewed_at = utc_now()
    if next_status == ValidationSprintStatus.KILLED:
        sprint.founder_decision = SprintDecision.KILL
        sprint.reviewed_at = utc_now()
    sprint.status = next_status
    sprint.updated_at = utc_now()
    return sprint


def transition_work_item(work_item: WorkItem, next_status: WorkItemStatus, blocked_reason: str | None = None) -> WorkItem:
    _assert_transition(work_item.status, next_status, WORK_ITEM_TRANSITIONS)
    if next_status == WorkItemStatus.BLOCKED and not (blocked_reason or work_item.blocked_reason):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Blocked work items must include a blocked reason.",
        )
    work_item.status = next_status
    if next_status == WorkItemStatus.BLOCKED:
        work_item.blocked_reason = blocked_reason or work_item.blocked_reason
    else:
        work_item.blocked_reason = None
    work_item.updated_at = utc_now()
    return work_item


def ensure_default_work_items(session: Session, sprint: ValidationSprint) -> list[WorkItem]:
    existing_titles = {
        item.title
        for item in session.exec(select(WorkItem).where(WorkItem.validation_sprint_id == sprint.id)).all()
    }
    agents = {
        agent.name: agent
        for agent in session.exec(select(Agent).where(Agent.name.in_([item["agent_name"] for item in DEFAULT_SPRINT_WORK_ITEMS if item["agent_name"]]))).all()
    }
    product = session.get(ProductOpportunity, sprint.product_opportunity_id)
    base_date = sprint.sprint_start_on or date.today()
    created_items: list[WorkItem] = []

    for template in DEFAULT_SPRINT_WORK_ITEMS:
        if template["title"] in existing_titles:
            continue
        agent = agents.get(template["agent_name"]) if template["agent_name"] else None
        created_items.append(
            WorkItem(
                title=template["title"],
                description=template["description"].format(
                    product_name=product.name if product else "the selected product"
                ),
                product_opportunity_id=sprint.product_opportunity_id,
                validation_sprint_id=sprint.id,
                agent_id=agent.id if agent else None,
                owner_role="founder" if template["requires_founder_approval"] else "agent",
                artifact_type=template["artifact_type"],
                priority=template["priority"],
                status=WorkItemStatus.TODO,
                requires_founder_approval=template["requires_founder_approval"],
                due_date=base_date + timedelta(days=template["due_offset_days"]),
                next_step=template["next_step"],
            )
        )

    for item in created_items:
        session.add(item)
    if created_items:
        session.commit()
        for item in created_items:
            session.refresh(item)
    return created_items


def sorted_read_only(items: Iterable):
    return list(items)
