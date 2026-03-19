from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlmodel import Session, select

from app.control_tower import build_control_tower_snapshot
from app.database import get_session
from app.github_sync import GitHubSyncService
from app.models import (
    Agent,
    AgentRun,
    ApprovalGate,
    Decision,
    Experiment,
    FinanceSnapshot,
    MarketStudy,
    ProductOpportunity,
    Supplier,
    ValidationSprint,
    WorkItem,
    Workflow,
)
from app.schemas import (
    AgentRead,
    AgentRunCreate,
    AgentRunRead,
    AgentRunUpdate,
    ApprovalGateCreate,
    ApprovalGateRead,
    ApprovalGateTransition,
    ApprovalGateUpdate,
    ControlTowerSnapshot,
    DecisionCreate,
    DecisionRead,
    DecisionUpdate,
    ExperimentCreate,
    ExperimentRead,
    ExperimentTransition,
    ExperimentUpdate,
    FinanceSnapshotCreate,
    FinanceSnapshotRead,
    FinanceSnapshotUpdate,
    GitHubSyncResultRead,
    MarketStudyCreate,
    MarketStudyRead,
    MarketStudyUpdate,
    OpportunityTransition,
    ProductOpportunityCreate,
    ProductOpportunityRead,
    ProductOpportunityUpdate,
    SupplierCreate,
    SupplierRead,
    SupplierUpdate,
    ValidationSprintCreate,
    ValidationSprintRead,
    ValidationSprintTransition,
    ValidationSprintUpdate,
    WorkItemCreate,
    WorkItemRead,
    WorkItemTransition,
    WorkItemUpdate,
    WorkflowRead,
)
from app.services import (
    apply_partial_update,
    get_record_or_404,
    get_sync_service,
    manual_sync,
    persist_and_maybe_sync,
    persist_record,
    persist_validation_sprint,
    transition_approval_gate,
    transition_experiment,
    transition_product_opportunity,
    transition_validation_sprint,
    transition_work_item,
)

SessionDep = Annotated[Session, Depends(get_session)]
SyncServiceDep = Annotated[GitHubSyncService, Depends(get_sync_service)]

router = APIRouter(prefix="/api/v1", tags=["dropship-os"])


def to_sync_response(outcome) -> GitHubSyncResultRead:
    return GitHubSyncResultRead(
        sync_status=outcome.sync_status,
        message=outcome.message,
        resource_type=outcome.resource_type,
        record_id=outcome.record_id,
        github_issue_url=outcome.github_issue_url,
        github_path=outcome.github_path,
        last_synced_at=outcome.last_synced_at,
    )


@router.get("/control-tower", response_model=ControlTowerSnapshot)
def get_control_tower(session: SessionDep) -> ControlTowerSnapshot:
    return build_control_tower_snapshot(session)


@router.get("/product-opportunities", response_model=list[ProductOpportunityRead])
def list_product_opportunities(session: SessionDep):
    return session.exec(
        select(ProductOpportunity).order_by(ProductOpportunity.score.desc(), ProductOpportunity.created_at.desc())
    ).all()


@router.post("/product-opportunities", response_model=ProductOpportunityRead, status_code=status.HTTP_201_CREATED)
def create_product_opportunity(payload: ProductOpportunityCreate, session: SessionDep, sync_service: SyncServiceDep):
    opportunity = ProductOpportunity.model_validate(payload)
    record, _ = persist_and_maybe_sync(session, opportunity, sync_service)
    return record


@router.get("/product-opportunities/{record_id}", response_model=ProductOpportunityRead)
def get_product_opportunity(record_id: int, session: SessionDep):
    return get_record_or_404(session, ProductOpportunity, record_id)


@router.patch("/product-opportunities/{record_id}", response_model=ProductOpportunityRead)
def patch_product_opportunity(
    record_id: int,
    payload: ProductOpportunityUpdate,
    session: SessionDep,
    sync_service: SyncServiceDep,
):
    opportunity = get_record_or_404(session, ProductOpportunity, record_id)
    apply_partial_update(opportunity, payload)
    record, _ = persist_and_maybe_sync(session, opportunity, sync_service)
    return record


@router.post("/product-opportunities/{record_id}/transition", response_model=ProductOpportunityRead)
def transition_product_opportunity_route(
    record_id: int,
    payload: OpportunityTransition,
    session: SessionDep,
    sync_service: SyncServiceDep,
):
    opportunity = get_record_or_404(session, ProductOpportunity, record_id)
    transition_product_opportunity(opportunity, payload.status)
    record, _ = persist_and_maybe_sync(session, opportunity, sync_service)
    return record


@router.post("/product-opportunities/{record_id}/sync", response_model=GitHubSyncResultRead)
def sync_product_opportunity(record_id: int, session: SessionDep, sync_service: SyncServiceDep):
    opportunity = get_record_or_404(session, ProductOpportunity, record_id)
    return to_sync_response(manual_sync(session, opportunity, sync_service))


@router.get("/market-studies", response_model=list[MarketStudyRead])
def list_market_studies(session: SessionDep):
    return session.exec(select(MarketStudy).order_by(MarketStudy.created_at.desc())).all()


@router.post("/market-studies", response_model=MarketStudyRead, status_code=status.HTTP_201_CREATED)
def create_market_study(payload: MarketStudyCreate, session: SessionDep, sync_service: SyncServiceDep):
    study = MarketStudy.model_validate(payload)
    record, _ = persist_and_maybe_sync(session, study, sync_service)
    return record


@router.get("/market-studies/{record_id}", response_model=MarketStudyRead)
def get_market_study(record_id: int, session: SessionDep):
    return get_record_or_404(session, MarketStudy, record_id)


@router.patch("/market-studies/{record_id}", response_model=MarketStudyRead)
def patch_market_study(record_id: int, payload: MarketStudyUpdate, session: SessionDep, sync_service: SyncServiceDep):
    study = get_record_or_404(session, MarketStudy, record_id)
    apply_partial_update(study, payload)
    record, _ = persist_and_maybe_sync(session, study, sync_service)
    return record


@router.post("/market-studies/{record_id}/sync", response_model=GitHubSyncResultRead)
def sync_market_study(record_id: int, session: SessionDep, sync_service: SyncServiceDep):
    study = get_record_or_404(session, MarketStudy, record_id)
    return to_sync_response(manual_sync(session, study, sync_service))


@router.get("/suppliers", response_model=list[SupplierRead])
def list_suppliers(session: SessionDep):
    return session.exec(select(Supplier).order_by(Supplier.created_at.desc())).all()


@router.post("/suppliers", response_model=SupplierRead, status_code=status.HTTP_201_CREATED)
def create_supplier(payload: SupplierCreate, session: SessionDep, sync_service: SyncServiceDep):
    supplier = Supplier.model_validate(payload)
    record, _ = persist_and_maybe_sync(session, supplier, sync_service)
    return record


@router.get("/suppliers/{record_id}", response_model=SupplierRead)
def get_supplier(record_id: int, session: SessionDep):
    return get_record_or_404(session, Supplier, record_id)


@router.patch("/suppliers/{record_id}", response_model=SupplierRead)
def patch_supplier(record_id: int, payload: SupplierUpdate, session: SessionDep, sync_service: SyncServiceDep):
    supplier = get_record_or_404(session, Supplier, record_id)
    apply_partial_update(supplier, payload)
    record, _ = persist_and_maybe_sync(session, supplier, sync_service)
    return record


@router.post("/suppliers/{record_id}/sync", response_model=GitHubSyncResultRead)
def sync_supplier(record_id: int, session: SessionDep, sync_service: SyncServiceDep):
    supplier = get_record_or_404(session, Supplier, record_id)
    return to_sync_response(manual_sync(session, supplier, sync_service))


@router.get("/experiments", response_model=list[ExperimentRead])
def list_experiments(session: SessionDep):
    return session.exec(select(Experiment).order_by(Experiment.created_at.desc())).all()


@router.post("/experiments", response_model=ExperimentRead, status_code=status.HTTP_201_CREATED)
def create_experiment(payload: ExperimentCreate, session: SessionDep, sync_service: SyncServiceDep):
    experiment = Experiment.model_validate(payload)
    record, _ = persist_and_maybe_sync(session, experiment, sync_service)
    return record


@router.get("/experiments/{record_id}", response_model=ExperimentRead)
def get_experiment(record_id: int, session: SessionDep):
    return get_record_or_404(session, Experiment, record_id)


@router.patch("/experiments/{record_id}", response_model=ExperimentRead)
def patch_experiment(record_id: int, payload: ExperimentUpdate, session: SessionDep, sync_service: SyncServiceDep):
    experiment = get_record_or_404(session, Experiment, record_id)
    apply_partial_update(experiment, payload)
    record, _ = persist_and_maybe_sync(session, experiment, sync_service)
    return record


@router.post("/experiments/{record_id}/transition", response_model=ExperimentRead)
def transition_experiment_route(
    record_id: int,
    payload: ExperimentTransition,
    session: SessionDep,
    sync_service: SyncServiceDep,
):
    experiment = get_record_or_404(session, Experiment, record_id)
    transition_experiment(experiment, payload.status)
    record, _ = persist_and_maybe_sync(session, experiment, sync_service)
    return record


@router.post("/experiments/{record_id}/sync", response_model=GitHubSyncResultRead)
def sync_experiment(record_id: int, session: SessionDep, sync_service: SyncServiceDep):
    experiment = get_record_or_404(session, Experiment, record_id)
    return to_sync_response(manual_sync(session, experiment, sync_service))


@router.get("/finance-snapshots", response_model=list[FinanceSnapshotRead])
def list_finance_snapshots(session: SessionDep):
    return session.exec(
        select(FinanceSnapshot).order_by(FinanceSnapshot.recorded_on.desc(), FinanceSnapshot.created_at.desc())
    ).all()


@router.post("/finance-snapshots", response_model=FinanceSnapshotRead, status_code=status.HTTP_201_CREATED)
def create_finance_snapshot(payload: FinanceSnapshotCreate, session: SessionDep):
    snapshot = FinanceSnapshot.model_validate(payload)
    return persist_record(session, snapshot)


@router.get("/finance-snapshots/{record_id}", response_model=FinanceSnapshotRead)
def get_finance_snapshot(record_id: int, session: SessionDep):
    return get_record_or_404(session, FinanceSnapshot, record_id)


@router.patch("/finance-snapshots/{record_id}", response_model=FinanceSnapshotRead)
def patch_finance_snapshot(record_id: int, payload: FinanceSnapshotUpdate, session: SessionDep):
    snapshot = get_record_or_404(session, FinanceSnapshot, record_id)
    apply_partial_update(snapshot, payload)
    return persist_record(session, snapshot)


@router.post("/finance-snapshots/{record_id}/sync", response_model=GitHubSyncResultRead)
def sync_finance_snapshot(record_id: int, session: SessionDep, sync_service: SyncServiceDep):
    snapshot = get_record_or_404(session, FinanceSnapshot, record_id)
    return to_sync_response(manual_sync(session, snapshot, sync_service))


@router.get("/approval-gates", response_model=list[ApprovalGateRead])
def list_approval_gates(session: SessionDep):
    return session.exec(select(ApprovalGate).order_by(ApprovalGate.created_at.desc())).all()


@router.post("/approval-gates", response_model=ApprovalGateRead, status_code=status.HTTP_201_CREATED)
def create_approval_gate(payload: ApprovalGateCreate, session: SessionDep, sync_service: SyncServiceDep):
    gate = ApprovalGate.model_validate(payload)
    record, _ = persist_and_maybe_sync(session, gate, sync_service)
    return record


@router.get("/approval-gates/{record_id}", response_model=ApprovalGateRead)
def get_approval_gate(record_id: int, session: SessionDep):
    return get_record_or_404(session, ApprovalGate, record_id)


@router.patch("/approval-gates/{record_id}", response_model=ApprovalGateRead)
def patch_approval_gate(record_id: int, payload: ApprovalGateUpdate, session: SessionDep, sync_service: SyncServiceDep):
    gate = get_record_or_404(session, ApprovalGate, record_id)
    apply_partial_update(gate, payload)
    record, _ = persist_and_maybe_sync(session, gate, sync_service)
    return record


@router.post("/approval-gates/{record_id}/transition", response_model=ApprovalGateRead)
def transition_approval_gate_route(
    record_id: int,
    payload: ApprovalGateTransition,
    session: SessionDep,
    sync_service: SyncServiceDep,
):
    gate = get_record_or_404(session, ApprovalGate, record_id)
    transition_approval_gate(gate, payload.gate_status, payload.notes)
    record, _ = persist_and_maybe_sync(session, gate, sync_service)
    return record


@router.post("/approval-gates/{record_id}/sync", response_model=GitHubSyncResultRead)
def sync_approval_gate(record_id: int, session: SessionDep, sync_service: SyncServiceDep):
    gate = get_record_or_404(session, ApprovalGate, record_id)
    return to_sync_response(manual_sync(session, gate, sync_service))


@router.get("/decisions", response_model=list[DecisionRead])
def list_decisions(session: SessionDep):
    return session.exec(select(Decision).order_by(Decision.created_at.desc())).all()


@router.post("/decisions", response_model=DecisionRead, status_code=status.HTTP_201_CREATED)
def create_decision(payload: DecisionCreate, session: SessionDep, sync_service: SyncServiceDep):
    decision = Decision.model_validate(payload)
    record, _ = persist_and_maybe_sync(session, decision, sync_service)
    return record


@router.get("/decisions/{record_id}", response_model=DecisionRead)
def get_decision(record_id: int, session: SessionDep):
    return get_record_or_404(session, Decision, record_id)


@router.patch("/decisions/{record_id}", response_model=DecisionRead)
def patch_decision(record_id: int, payload: DecisionUpdate, session: SessionDep, sync_service: SyncServiceDep):
    decision = get_record_or_404(session, Decision, record_id)
    apply_partial_update(decision, payload)
    record, _ = persist_and_maybe_sync(session, decision, sync_service)
    return record


@router.post("/decisions/{record_id}/sync", response_model=GitHubSyncResultRead)
def sync_decision(record_id: int, session: SessionDep, sync_service: SyncServiceDep):
    decision = get_record_or_404(session, Decision, record_id)
    return to_sync_response(manual_sync(session, decision, sync_service))


@router.get("/validation-sprints", response_model=list[ValidationSprintRead])
def list_validation_sprints(session: SessionDep):
    return session.exec(select(ValidationSprint).order_by(ValidationSprint.created_at.desc())).all()


@router.post("/validation-sprints", response_model=ValidationSprintRead, status_code=status.HTTP_201_CREATED)
def create_validation_sprint(payload: ValidationSprintCreate, session: SessionDep, sync_service: SyncServiceDep):
    sprint = ValidationSprint.model_validate(payload)
    record, _ = persist_validation_sprint(session, sprint, sync_service)
    return record


@router.get("/validation-sprints/{record_id}", response_model=ValidationSprintRead)
def get_validation_sprint(record_id: int, session: SessionDep):
    return get_record_or_404(session, ValidationSprint, record_id)


@router.patch("/validation-sprints/{record_id}", response_model=ValidationSprintRead)
def patch_validation_sprint(
    record_id: int,
    payload: ValidationSprintUpdate,
    session: SessionDep,
    sync_service: SyncServiceDep,
):
    sprint = get_record_or_404(session, ValidationSprint, record_id)
    apply_partial_update(sprint, payload)
    record, _ = persist_and_maybe_sync(session, sprint, sync_service)
    return record


@router.post("/validation-sprints/{record_id}/transition", response_model=ValidationSprintRead)
def transition_validation_sprint_route(
    record_id: int,
    payload: ValidationSprintTransition,
    session: SessionDep,
    sync_service: SyncServiceDep,
):
    sprint = get_record_or_404(session, ValidationSprint, record_id)
    transition_validation_sprint(session, sprint, payload.status)
    record, _ = persist_and_maybe_sync(session, sprint, sync_service)
    return record


@router.post("/validation-sprints/{record_id}/sync", response_model=GitHubSyncResultRead)
def sync_validation_sprint(record_id: int, session: SessionDep, sync_service: SyncServiceDep):
    sprint = get_record_or_404(session, ValidationSprint, record_id)
    return to_sync_response(manual_sync(session, sprint, sync_service))


@router.get("/work-items", response_model=list[WorkItemRead])
def list_work_items(session: SessionDep):
    return session.exec(select(WorkItem).order_by(WorkItem.created_at.desc())).all()


@router.post("/work-items", response_model=WorkItemRead, status_code=status.HTTP_201_CREATED)
def create_work_item(payload: WorkItemCreate, session: SessionDep):
    work_item = WorkItem.model_validate(payload)
    return persist_record(session, work_item)


@router.get("/work-items/{record_id}", response_model=WorkItemRead)
def get_work_item(record_id: int, session: SessionDep):
    return get_record_or_404(session, WorkItem, record_id)


@router.patch("/work-items/{record_id}", response_model=WorkItemRead)
def patch_work_item(record_id: int, payload: WorkItemUpdate, session: SessionDep):
    work_item = get_record_or_404(session, WorkItem, record_id)
    apply_partial_update(work_item, payload)
    return persist_record(session, work_item)


@router.post("/work-items/{record_id}/transition", response_model=WorkItemRead)
def transition_work_item_route(record_id: int, payload: WorkItemTransition, session: SessionDep):
    work_item = get_record_or_404(session, WorkItem, record_id)
    transition_work_item(work_item, payload.status, payload.blocked_reason)
    return persist_record(session, work_item)


@router.post("/work-items/{record_id}/sync", response_model=GitHubSyncResultRead)
def sync_work_item(record_id: int, session: SessionDep, sync_service: SyncServiceDep):
    work_item = get_record_or_404(session, WorkItem, record_id)
    return to_sync_response(manual_sync(session, work_item, sync_service))


@router.get("/agent-runs", response_model=list[AgentRunRead])
def list_agent_runs(session: SessionDep):
    return session.exec(select(AgentRun).order_by(AgentRun.created_at.desc())).all()


@router.post("/agent-runs", response_model=AgentRunRead, status_code=status.HTTP_201_CREATED)
def create_agent_run(payload: AgentRunCreate, session: SessionDep, sync_service: SyncServiceDep):
    run = AgentRun.model_validate(payload)
    record, _ = persist_and_maybe_sync(session, run, sync_service)
    return record


@router.get("/agent-runs/{record_id}", response_model=AgentRunRead)
def get_agent_run(record_id: int, session: SessionDep):
    return get_record_or_404(session, AgentRun, record_id)


@router.patch("/agent-runs/{record_id}", response_model=AgentRunRead)
def patch_agent_run(record_id: int, payload: AgentRunUpdate, session: SessionDep, sync_service: SyncServiceDep):
    run = get_record_or_404(session, AgentRun, record_id)
    apply_partial_update(run, payload)
    record, _ = persist_and_maybe_sync(session, run, sync_service)
    return record


@router.post("/agent-runs/{record_id}/sync", response_model=GitHubSyncResultRead)
def sync_agent_run(record_id: int, session: SessionDep, sync_service: SyncServiceDep):
    run = get_record_or_404(session, AgentRun, record_id)
    return to_sync_response(manual_sync(session, run, sync_service))


@router.get("/agents", response_model=list[AgentRead])
def list_agents(session: SessionDep):
    return session.exec(select(Agent).order_by(Agent.name)).all()


@router.get("/workflows", response_model=list[WorkflowRead])
def list_workflows(session: SessionDep):
    return session.exec(select(Workflow).order_by(Workflow.name)).all()
