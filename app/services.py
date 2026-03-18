from collections.abc import Iterable

from fastapi import HTTPException, status
from sqlmodel import Session

from app.github_sync import GitHubSyncService, SyncOutcome
from app.models import (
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
    utc_now,
)

SYNCABLE_MODELS = (ProductOpportunity, MarketStudy, Supplier, Experiment, ApprovalGate, Decision)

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


def get_sync_service() -> GitHubSyncService:
    return GitHubSyncService()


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


def persist_record(session: Session, record):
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


def sorted_read_only(items: Iterable):
    return list(items)
