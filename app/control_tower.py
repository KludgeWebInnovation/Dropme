from datetime import UTC, date, datetime, timedelta

from sqlmodel import Session, select

from app.models import (
    Agent,
    AgentRun,
    AgentStatus,
    ApprovalGate,
    ArtifactType,
    Decision,
    EvidenceCaptureStatus,
    EvidenceItem,
    EvidenceKind,
    Experiment,
    ExperimentStatus,
    FinanceSnapshot,
    GateStatus,
    LaunchReadinessChecklist,
    MarketDecisionPack,
    MarketDecisionStatus,
    MarketStudy,
    Market,
    OpportunityStatus,
    ProductOpportunity,
    SiteBuildSpec,
    StorefrontBrief,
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
    EvidenceItemRead,
    FinanceSnapshotRead,
    LaunchReadinessChecklistRead,
    LaunchReadinessSummary,
    MarketDecisionPackRead,
    MarketDecisionSummary,
    MarketStudyRead,
    NextActionRead,
    PipelineStageRead,
    ProductOpportunityRead,
    SiteBuildSpecRead,
    SprintCommandSnapshot,
    StorefrontBriefRead,
    SupplierRead,
    SyncFailureRead,
    ValidationPipelineCardRead,
    ValidationPipelineSnapshot,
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
    ("market decision pack", "market-decision-packs", MarketDecisionPack),
    ("launch readiness checklist", "launch-readiness-checklists", LaunchReadinessChecklist),
    ("storefront brief", "storefront-briefs", StorefrontBrief),
    ("site build spec", "site-build-specs", SiteBuildSpec),
    ("evidence item", "evidence-items", EvidenceItem),
)

PRIORITY_RANK = {
    WorkItemPriority.HIGH: 0,
    WorkItemPriority.MEDIUM: 1,
    WorkItemPriority.LOW: 2,
}

PIPELINE_STAGE_ORDER = (
    ("backlog", "Backlog"),
    ("research", "Research"),
    ("triage", "Triage"),
    ("supplier_economics", "Supplier & Economics"),
    ("offer_creative", "Offer & Creative"),
    ("sprint", "Sprint"),
    ("review", "Review"),
    ("live", "Live"),
)

READINESS_LABELS = {
    "supplier_ready": "supplier",
    "offer_ready": "offer",
    "creative_ready": "creative",
    "site_ready": "site",
    "analytics_ready": "analytics",
    "legal_ready": "legal and policy",
    "payment_ready": "payment flow",
    "fulfillment_ready": "fulfilment",
    "support_ready": "support",
}

STALE_EVIDENCE_DAYS = 14


def _latest_record(session: Session, model, *, product_opportunity_id: int | None = None, validation_sprint_id: int | None = None):
    statement = select(model)
    if product_opportunity_id is not None and hasattr(model, "product_opportunity_id"):
        statement = statement.where(model.product_opportunity_id == product_opportunity_id)
    if validation_sprint_id is not None and hasattr(model, "validation_sprint_id"):
        statement = statement.where(model.validation_sprint_id == validation_sprint_id)
    if hasattr(model, "updated_at"):
        statement = statement.order_by(model.updated_at.desc(), model.id.desc())
    elif hasattr(model, "created_at"):
        statement = statement.order_by(model.created_at.desc(), model.id.desc())
    return session.exec(statement).first()


def get_current_validation_sprint(session: Session) -> ValidationSprint | None:
    active_like = session.exec(
        select(ValidationSprint)
        .where(ValidationSprint.status.notin_([ValidationSprintStatus.COMPLETED, ValidationSprintStatus.KILLED]))
        .order_by(ValidationSprint.created_at.desc())
    ).all()
    return active_like[0] if active_like else None


def get_latest_market_decision_pack(session: Session, *, sprint: ValidationSprint | None = None) -> MarketDecisionPack | None:
    if sprint:
        pack = _latest_record(
            session,
            MarketDecisionPack,
            product_opportunity_id=sprint.product_opportunity_id,
            validation_sprint_id=sprint.id,
        )
        if pack:
            return pack
    if sprint:
        return _latest_record(session, MarketDecisionPack, product_opportunity_id=sprint.product_opportunity_id)
    return _latest_record(session, MarketDecisionPack)


def get_latest_launch_readiness(session: Session, *, sprint: ValidationSprint | None = None) -> LaunchReadinessChecklist | None:
    if sprint:
        checklist = _latest_record(
            session,
            LaunchReadinessChecklist,
            product_opportunity_id=sprint.product_opportunity_id,
            validation_sprint_id=sprint.id,
        )
        if checklist:
            return checklist
    if sprint:
        return _latest_record(session, LaunchReadinessChecklist, product_opportunity_id=sprint.product_opportunity_id)
    return _latest_record(session, LaunchReadinessChecklist)


def get_latest_storefront_brief(session: Session, *, sprint: ValidationSprint | None = None) -> StorefrontBrief | None:
    if sprint:
        brief = _latest_record(
            session,
            StorefrontBrief,
            product_opportunity_id=sprint.product_opportunity_id,
            validation_sprint_id=sprint.id,
        )
        if brief:
            return brief
    if sprint:
        return _latest_record(session, StorefrontBrief, product_opportunity_id=sprint.product_opportunity_id)
    return _latest_record(session, StorefrontBrief)


def get_latest_site_build_spec(session: Session, *, sprint: ValidationSprint | None = None) -> SiteBuildSpec | None:
    if sprint:
        spec = _latest_record(
            session,
            SiteBuildSpec,
            product_opportunity_id=sprint.product_opportunity_id,
            validation_sprint_id=sprint.id,
        )
        if spec:
            return spec
    if sprint:
        return _latest_record(session, SiteBuildSpec, product_opportunity_id=sprint.product_opportunity_id)
    return _latest_record(session, SiteBuildSpec)


def _evidence_reference_date(item: EvidenceItem) -> date:
    if item.freshness_date:
        return item.freshness_date
    if item.last_fetched_at:
        return item.last_fetched_at.date()
    return item.created_at.date()


def is_stale_evidence(item: EvidenceItem) -> bool:
    return _evidence_reference_date(item) < (date.today() - timedelta(days=STALE_EVIDENCE_DAYS))


def get_latest_evidence_backed_agent_run(session: Session, *, sprint: ValidationSprint | None = None) -> AgentRun | None:
    statement = select(AgentRun).order_by(AgentRun.updated_at.desc(), AgentRun.id.desc())
    if sprint:
        statement = statement.where(AgentRun.validation_sprint_id == sprint.id)
    runs = session.exec(statement).all()
    for run in runs:
        if run.evidence_items:
            return run
    return None


def _evidence_for_product(session: Session, product_id: int) -> list[EvidenceItem]:
    return session.exec(
        select(EvidenceItem)
        .where(EvidenceItem.product_opportunity_id == product_id)
        .order_by(EvidenceItem.updated_at.desc(), EvidenceItem.id.desc())
    ).all()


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
                or getattr(record, "storefront_name", None)
                or getattr(record, "build_name", None)
                or getattr(record, "source_title", None)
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
    stale_evidence_count: int,
    evidence_needs_review_count: int,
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

    if stale_evidence_count:
        queue.append(
            NextActionRead(
                title="Refresh stale evidence",
                detail=f"{stale_evidence_count} evidence item(s) are older than the current freshness threshold.",
                href="/evidence-inbox?stale=yes",
                priority="medium",
            )
        )

    if evidence_needs_review_count:
        queue.append(
            NextActionRead(
                title="Review newly fetched evidence",
                detail=f"{evidence_needs_review_count} evidence item(s) still need founder review.",
                href="/evidence-inbox?capture_status=needs_review",
                priority="medium",
            )
        )

    for item in actionable_work_items[:5]:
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

    return queue[:10]


def _pipeline_stage_for_product(
    opportunity: ProductOpportunity,
    *,
    current_sprint: ValidationSprint | None,
    work_items: list[WorkItem],
) -> str:
    if opportunity.status == OpportunityStatus.LIVE:
        return "live"
    if opportunity.status == OpportunityStatus.BACKLOG:
        return "backlog"

    work_titles = {item.title: item for item in work_items}

    if opportunity.status == OpportunityStatus.RESEARCHING:
        if "Score and shortlist the validation candidate" in work_titles:
            return "triage"
        return "research"

    if work_titles.get("Validate supplier and unit economics") and work_titles["Validate supplier and unit economics"].status in {
        WorkItemStatus.TODO,
        WorkItemStatus.IN_PROGRESS,
        WorkItemStatus.BLOCKED,
    }:
        return "supplier_economics"

    if any(
        title in work_titles
        and work_titles[title].status in {WorkItemStatus.TODO, WorkItemStatus.IN_PROGRESS, WorkItemStatus.BLOCKED}
        for title in (
            "Draft offer and positioning brief",
            "Draft faceless creative brief",
            "Produce the market decision pack",
        )
    ):
        return "offer_creative"

    if current_sprint and current_sprint.status in {
        ValidationSprintStatus.PLANNED,
        ValidationSprintStatus.READY_FOR_APPROVAL,
        ValidationSprintStatus.ACTIVE,
        ValidationSprintStatus.ITERATING,
    }:
        return "sprint"

    if current_sprint and current_sprint.status == ValidationSprintStatus.REVIEW:
        return "review"

    if opportunity.status in {OpportunityStatus.GATE_REVIEW, OpportunityStatus.APPROVED_FOR_TEST}:
        return "supplier_economics"
    if opportunity.status == OpportunityStatus.TESTING:
        return "sprint"
    return "review"


def build_validation_pipeline_snapshot(session: Session) -> ValidationPipelineSnapshot:
    opportunities = session.exec(
        select(ProductOpportunity).order_by(ProductOpportunity.score.desc(), ProductOpportunity.created_at.desc())
    ).all()
    sprints = session.exec(select(ValidationSprint)).all()
    work_items = session.exec(select(WorkItem)).all()

    sprints_by_product: dict[int, list[ValidationSprint]] = {}
    for sprint in sprints:
        sprints_by_product.setdefault(sprint.product_opportunity_id, []).append(sprint)

    work_items_by_product: dict[int, list[WorkItem]] = {}
    for item in work_items:
        if item.product_opportunity_id is not None:
            work_items_by_product.setdefault(item.product_opportunity_id, []).append(item)

    stages_map: dict[str, list[ValidationPipelineCardRead]] = {stage_key: [] for stage_key, _ in PIPELINE_STAGE_ORDER}
    for opportunity in opportunities:
        product_sprints = sprints_by_product.get(opportunity.id, [])
        product_sprints.sort(key=lambda sprint: sprint.created_at, reverse=True)
        current_sprint = product_sprints[0] if product_sprints else None
        product_work_items = work_items_by_product.get(opportunity.id, [])
        blocked_count = len([item for item in product_work_items if item.status == WorkItemStatus.BLOCKED])
        stage_key = _pipeline_stage_for_product(opportunity, current_sprint=current_sprint, work_items=product_work_items)
        stages_map[stage_key].append(
            ValidationPipelineCardRead(
                id=opportunity.id,
                name=opportunity.name,
                status=opportunity.status,
                score=opportunity.score,
                target_market=opportunity.target_market,
                active_sprint_count=len(
                    [
                        sprint
                        for sprint in product_sprints
                        if sprint.status not in {ValidationSprintStatus.COMPLETED, ValidationSprintStatus.KILLED}
                    ]
                ),
                blocked_work_item_count=blocked_count,
            )
        )

    pipeline_stages = [
        PipelineStageRead(key=stage_key, label=label, items=stages_map[stage_key])
        for stage_key, label in PIPELINE_STAGE_ORDER
    ]
    current_sprint = get_current_validation_sprint(session)
    blocked_work_items = session.exec(
        select(WorkItem).where(WorkItem.status == WorkItemStatus.BLOCKED).order_by(WorkItem.updated_at.desc())
    ).all()

    return ValidationPipelineSnapshot(
        as_of=datetime.now(UTC),
        stages=pipeline_stages,
        active_sprint=ValidationSprintRead.model_validate(current_sprint) if current_sprint else None,
        blocked_work_items=[WorkItemRead.model_validate(item) for item in blocked_work_items],
    )


def build_market_decision_summary(session: Session) -> MarketDecisionSummary:
    current_sprint = get_current_validation_sprint(session)
    current_pack = get_latest_market_decision_pack(session, sprint=current_sprint)
    product_id = None
    if current_pack:
        product_id = current_pack.product_opportunity_id
    elif current_sprint:
        product_id = current_sprint.product_opportunity_id

    south_africa_study = None
    united_states_study = None
    supplier_options: list[Supplier] = []
    south_africa_evidence: list[EvidenceItem] = []
    united_states_evidence: list[EvidenceItem] = []
    supplier_evidence: list[EvidenceItem] = []
    open_gates: list[ApprovalGate] = []
    supporting_runs: list[AgentRun] = []

    if product_id is not None:
        south_africa_study = session.exec(
            select(MarketStudy)
            .where(MarketStudy.product_opportunity_id == product_id)
            .where(MarketStudy.market == Market.SOUTH_AFRICA)
            .order_by(MarketStudy.created_at.desc())
        ).first()
        united_states_study = session.exec(
            select(MarketStudy)
            .where(MarketStudy.product_opportunity_id == product_id)
            .where(MarketStudy.market == Market.UNITED_STATES)
            .order_by(MarketStudy.created_at.desc())
        ).first()
        supplier_options = session.exec(
            select(Supplier).where(Supplier.product_opportunity_id == product_id).order_by(Supplier.created_at.desc())
        ).all()
        product_evidence = _evidence_for_product(session, product_id)
        south_africa_evidence = [
            item for item in product_evidence if item.target_market == Market.SOUTH_AFRICA and item.capture_status != EvidenceCaptureStatus.ARCHIVED
        ]
        united_states_evidence = [
            item for item in product_evidence if item.target_market == Market.UNITED_STATES and item.capture_status != EvidenceCaptureStatus.ARCHIVED
        ]
        supplier_evidence = [
            item
            for item in product_evidence
            if item.evidence_kind in {EvidenceKind.SUPPLIER_PAGE, EvidenceKind.SUPPLIER_QUOTE}
            and item.capture_status != EvidenceCaptureStatus.ARCHIVED
        ]
        open_gates = session.exec(
            select(ApprovalGate)
            .where(ApprovalGate.product_opportunity_id == product_id)
            .where(ApprovalGate.gate_status.in_([GateStatus.PENDING, GateStatus.BLOCKED]))
            .order_by(ApprovalGate.created_at.desc())
        ).all()
        supporting_runs = session.exec(
            select(AgentRun)
            .where(AgentRun.product_opportunity_id == product_id)
            .where(
                AgentRun.artifact_type.in_(
                    [
                        ArtifactType.OPPORTUNITY_BRIEF,
                        ArtifactType.OPPORTUNITY_SCORECARD,
                        ArtifactType.SUPPLIER_ECONOMICS_SHEET,
                        ArtifactType.OFFER_BRIEF,
                        ArtifactType.MARKET_DECISION_PACK,
                    ]
                )
            )
            .order_by(AgentRun.created_at.desc())
        ).all()

    return MarketDecisionSummary(
        as_of=datetime.now(UTC),
        current_pack=MarketDecisionPackRead.model_validate(current_pack) if current_pack else None,
        south_africa_study=MarketStudyRead.model_validate(south_africa_study) if south_africa_study else None,
        united_states_study=MarketStudyRead.model_validate(united_states_study) if united_states_study else None,
        supplier_options=[SupplierRead.model_validate(item) for item in supplier_options],
        south_africa_evidence=[EvidenceItemRead.model_validate(item) for item in south_africa_evidence],
        united_states_evidence=[EvidenceItemRead.model_validate(item) for item in united_states_evidence],
        supplier_evidence=[EvidenceItemRead.model_validate(item) for item in supplier_evidence],
        supporting_agent_runs=[AgentRunRead.model_validate(item) for item in supporting_runs],
        open_gates=[ApprovalGateRead.model_validate(item) for item in open_gates],
    )


def _next_founder_decision(actionable_work_items: list[WorkItem], due_gates: list[ApprovalGate]) -> NextActionRead | None:
    founder_items = [item for item in actionable_work_items if item.requires_founder_approval]
    founder_items.sort(key=lambda item: (PRIORITY_RANK[item.priority], item.due_date or date.max, item.created_at))
    if founder_items:
        lead = founder_items[0]
        return NextActionRead(
            title=lead.title,
            detail=lead.next_step or lead.description,
            href=f"/records/work-items/{lead.id}",
            priority=lead.priority.value,
        )
    if due_gates:
        gate = due_gates[0]
        return NextActionRead(
            title=f"Founder review for {gate.gate_name}",
            detail=gate.criteria_summary,
            href=f"/records/approval-gates/{gate.id}",
            priority="high",
        )
    return None


def build_sprint_command_snapshot(session: Session) -> SprintCommandSnapshot:
    active_sprint = get_current_validation_sprint(session)
    if not active_sprint:
        return SprintCommandSnapshot(
            as_of=datetime.now(UTC),
            active_sprint=None,
            linked_product=None,
            work_items=[],
            agent_runs=[],
            approval_gates=[],
            evidence_items=[],
            market_decision_pack=None,
            launch_readiness_checklist=None,
            storefront_brief=None,
            evidence_requirements=[],
            latest_evidence_backed_agent_run=None,
            next_founder_decision=None,
        )

    product = session.get(ProductOpportunity, active_sprint.product_opportunity_id)
    work_items = session.exec(
        select(WorkItem)
        .where(WorkItem.validation_sprint_id == active_sprint.id)
        .order_by(WorkItem.created_at.asc())
    ).all()
    work_items.sort(key=lambda item: (PRIORITY_RANK[item.priority], item.due_date or date.max, item.created_at))
    agent_runs = session.exec(
        select(AgentRun)
        .where(AgentRun.validation_sprint_id == active_sprint.id)
        .order_by(AgentRun.created_at.desc())
    ).all()
    approval_gates = session.exec(
        select(ApprovalGate)
        .where(ApprovalGate.product_opportunity_id == active_sprint.product_opportunity_id)
        .order_by(ApprovalGate.created_at.desc())
    ).all()
    evidence_items = session.exec(
        select(EvidenceItem)
        .where(EvidenceItem.product_opportunity_id == active_sprint.product_opportunity_id)
        .order_by(EvidenceItem.updated_at.desc(), EvidenceItem.id.desc())
    ).all()
    due_gates = [gate for gate in approval_gates if gate.gate_status in {GateStatus.PENDING, GateStatus.BLOCKED}]
    pack = get_latest_market_decision_pack(session, sprint=active_sprint)
    checklist = get_latest_launch_readiness(session, sprint=active_sprint)
    brief = get_latest_storefront_brief(session, sprint=active_sprint)
    latest_evidence_backed_run = get_latest_evidence_backed_agent_run(session, sprint=active_sprint)

    evidence_requirements: list[str] = []
    if not any(item.target_market == Market.SOUTH_AFRICA for item in evidence_items):
        evidence_requirements.append("Capture South Africa market evidence.")
    if not any(item.target_market == Market.UNITED_STATES for item in evidence_items):
        evidence_requirements.append("Capture United States market evidence.")
    if not any(item.evidence_kind in {EvidenceKind.SUPPLIER_PAGE, EvidenceKind.SUPPLIER_QUOTE} for item in evidence_items):
        evidence_requirements.append("Capture supplier evidence or quotes.")
    if not any(run.artifact_type == ArtifactType.MARKET_DECISION_PACK and run.evidence_items for run in agent_runs):
        evidence_requirements.append("Link evidence to the market decision recommendation.")
    if not any(run.artifact_type == ArtifactType.SUPPLIER_ECONOMICS_SHEET and run.evidence_items for run in agent_runs):
        evidence_requirements.append("Link evidence to the supplier and unit economics review.")

    return SprintCommandSnapshot(
        as_of=datetime.now(UTC),
        active_sprint=ValidationSprintRead.model_validate(active_sprint),
        linked_product=ProductOpportunityRead.model_validate(product) if product else None,
        work_items=[WorkItemRead.model_validate(item) for item in work_items],
        agent_runs=[AgentRunRead.model_validate(item) for item in agent_runs],
        approval_gates=[ApprovalGateRead.model_validate(item) for item in approval_gates],
        evidence_items=[EvidenceItemRead.model_validate(item) for item in evidence_items],
        market_decision_pack=MarketDecisionPackRead.model_validate(pack) if pack else None,
        launch_readiness_checklist=LaunchReadinessChecklistRead.model_validate(checklist) if checklist else None,
        storefront_brief=StorefrontBriefRead.model_validate(brief) if brief else None,
        evidence_requirements=evidence_requirements,
        latest_evidence_backed_agent_run=AgentRunRead.model_validate(latest_evidence_backed_run) if latest_evidence_backed_run else None,
        next_founder_decision=_next_founder_decision(work_items, due_gates),
    )


def build_launch_readiness_summary(session: Session) -> LaunchReadinessSummary:
    active_sprint = get_current_validation_sprint(session)
    checklist = get_latest_launch_readiness(session, sprint=active_sprint)
    pack = get_latest_market_decision_pack(session, sprint=active_sprint)
    brief = get_latest_storefront_brief(session, sprint=active_sprint)
    spec = get_latest_site_build_spec(session, sprint=active_sprint)

    missing_items: list[str] = []
    if not pack:
        missing_items.append("market decision pack")
    elif pack.status != MarketDecisionStatus.FOUNDER_APPROVED:
        missing_items.append("founder market approval")

    if checklist:
        for field_name, label in READINESS_LABELS.items():
            if not getattr(checklist, field_name):
                missing_items.append(label)
    else:
        missing_items.extend(["launch readiness checklist", "supplier", "offer", "creative"])

    if not brief:
        missing_items.append("storefront brief")
    if not spec:
        missing_items.append("site build spec")

    ready_for_site_build = bool(
        pack
        and pack.status == MarketDecisionStatus.FOUNDER_APPROVED
        and checklist
        and checklist.supplier_ready
        and checklist.offer_ready
        and checklist.creative_ready
        and brief
    )
    ready_for_launch = bool(
        ready_for_site_build
        and checklist
        and checklist.site_ready
        and checklist.analytics_ready
        and checklist.legal_ready
        and checklist.payment_ready
        and checklist.fulfillment_ready
        and checklist.support_ready
        and spec
    )

    return LaunchReadinessSummary(
        as_of=datetime.now(UTC),
        checklist=LaunchReadinessChecklistRead.model_validate(checklist) if checklist else None,
        market_decision_pack=MarketDecisionPackRead.model_validate(pack) if pack else None,
        storefront_brief=StorefrontBriefRead.model_validate(brief) if brief else None,
        site_build_spec=SiteBuildSpecRead.model_validate(spec) if spec else None,
        missing_items=missing_items,
        ready_for_site_build=ready_for_site_build,
        ready_for_launch=ready_for_launch,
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
    evidence_items = session.exec(select(EvidenceItem).order_by(EvidenceItem.updated_at.desc(), EvidenceItem.id.desc())).all()

    current_sprint = active_validation_sprints[0] if active_validation_sprints else None
    market_pack = get_latest_market_decision_pack(session, sprint=current_sprint)
    checklist = get_latest_launch_readiness(session, sprint=current_sprint)
    storefront_brief = get_latest_storefront_brief(session, sprint=current_sprint)
    site_build_spec = get_latest_site_build_spec(session, sprint=current_sprint)
    latest_evidence_backed_agent_run = get_latest_evidence_backed_agent_run(session, sprint=current_sprint)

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
    cash_runway_months = None
    if latest_finance:
        budget_used = latest_finance.ad_spend_zar + latest_finance.software_spend_zar + latest_finance.sample_spend_zar
        budget_cap = latest_finance.monthly_budget_cap_zar
        if latest_finance.cash_on_hand_zar and budget_cap:
            cash_runway_months = round(latest_finance.cash_on_hand_zar / budget_cap, 1)

    budget_warning = None
    if budget_cap:
        spend_ratio = budget_used / budget_cap
        if spend_ratio >= 1:
            budget_warning = "Monthly spend has reached or exceeded the current cap. Freeze new spend until founder review."
        elif spend_ratio >= 0.8:
            budget_warning = "Monthly spend is above 80 percent of the cap. Keep new tests tightly constrained."

    sync_failures = build_sync_failures(session)
    stale_evidence_count = len([item for item in evidence_items if is_stale_evidence(item)])
    evidence_needs_review_count = len(
        [item for item in evidence_items if item.capture_status == EvidenceCaptureStatus.NEEDS_REVIEW]
    )
    next_action_queue = build_next_action_queue(
        actionable_work_items=actionable_work_items,
        blocked_work_items=blocked_work_items,
        due_gates=due_gates,
        sync_failures=sync_failures,
        budget_warning=budget_warning,
        top_opportunities=top_opportunities,
        active_validation_sprints=active_validation_sprints,
        stale_evidence_count=stale_evidence_count,
        evidence_needs_review_count=evidence_needs_review_count,
    )
    top_blocker = next_action_queue[0] if next_action_queue else None
    next_founder_decision = _next_founder_decision(actionable_work_items, due_gates)

    return ControlTowerSnapshot(
        as_of=datetime.now(UTC),
        monthly_budget_cap_zar=budget_cap,
        monthly_spend_used_zar=budget_used,
        monthly_budget_remaining_zar=max(budget_cap - budget_used, 0.0),
        cash_runway_months=cash_runway_months,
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
        evidence_item_count=len(evidence_items),
        stale_evidence_count=stale_evidence_count,
        evidence_needs_review_count=evidence_needs_review_count,
        sync_failures=sync_failures,
        next_action_queue=next_action_queue,
        last_decision=DecisionRead.model_validate(last_decision) if last_decision else None,
        current_validation_sprint=ValidationSprintRead.model_validate(current_sprint) if current_sprint else None,
        market_decision_pack=MarketDecisionPackRead.model_validate(market_pack) if market_pack else None,
        launch_readiness_checklist=LaunchReadinessChecklistRead.model_validate(checklist) if checklist else None,
        storefront_brief=StorefrontBriefRead.model_validate(storefront_brief) if storefront_brief else None,
        site_build_spec=SiteBuildSpecRead.model_validate(site_build_spec) if site_build_spec else None,
        launch_readiness_score_pct=checklist.readiness_score_pct if checklist else None,
        market_decision_status=market_pack.status if market_pack else None,
        recommended_market=market_pack.recommended_market if market_pack else None,
        approved_market=market_pack.approved_market if market_pack else None,
        latest_evidence_backed_agent_run=AgentRunRead.model_validate(latest_evidence_backed_agent_run) if latest_evidence_backed_agent_run else None,
        top_blocker=top_blocker,
        next_founder_decision=next_founder_decision,
        budget_warning=budget_warning,
    )
