from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlmodel import Session, select

from app.control_tower import build_control_tower_snapshot
from app.database import get_session
from app.models import (
    Agent,
    ApprovalGate,
    Decision,
    Experiment,
    FinanceSnapshot,
    MarketStudy,
    ProductOpportunity,
    Supplier,
    Workflow,
    utc_now,
)
from app.schemas import (
    AgentCreate,
    AgentRead,
    ApprovalGateCreate,
    ApprovalGateRead,
    ControlTowerSnapshot,
    DecisionCreate,
    DecisionRead,
    ExperimentCreate,
    ExperimentRead,
    FinanceSnapshotCreate,
    FinanceSnapshotRead,
    MarketStudyCreate,
    MarketStudyRead,
    ProductOpportunityCreate,
    ProductOpportunityRead,
    SupplierCreate,
    SupplierRead,
    WorkflowCreate,
    WorkflowRead,
)

SessionDep = Annotated[Session, Depends(get_session)]

router = APIRouter(prefix="/api/v1", tags=["dropship-os"])


@router.get("/control-tower", response_model=ControlTowerSnapshot)
def get_control_tower(session: SessionDep) -> ControlTowerSnapshot:
    return build_control_tower_snapshot(session)


@router.get("/product-opportunities", response_model=list[ProductOpportunityRead])
def list_product_opportunities(session: SessionDep):
    return session.exec(
        select(ProductOpportunity).order_by(ProductOpportunity.score.desc(), ProductOpportunity.created_at.desc())
    ).all()


@router.post(
    "/product-opportunities",
    response_model=ProductOpportunityRead,
    status_code=status.HTTP_201_CREATED,
)
def create_product_opportunity(payload: ProductOpportunityCreate, session: SessionDep):
    opportunity = ProductOpportunity.model_validate(payload)
    opportunity.updated_at = utc_now()
    session.add(opportunity)
    session.commit()
    session.refresh(opportunity)
    return opportunity


@router.get("/market-studies", response_model=list[MarketStudyRead])
def list_market_studies(session: SessionDep):
    return session.exec(select(MarketStudy).order_by(MarketStudy.created_at.desc())).all()


@router.post("/market-studies", response_model=MarketStudyRead, status_code=status.HTTP_201_CREATED)
def create_market_study(payload: MarketStudyCreate, session: SessionDep):
    study = MarketStudy.model_validate(payload)
    session.add(study)
    session.commit()
    session.refresh(study)
    return study


@router.get("/suppliers", response_model=list[SupplierRead])
def list_suppliers(session: SessionDep):
    return session.exec(select(Supplier).order_by(Supplier.created_at.desc())).all()


@router.post("/suppliers", response_model=SupplierRead, status_code=status.HTTP_201_CREATED)
def create_supplier(payload: SupplierCreate, session: SessionDep):
    supplier = Supplier.model_validate(payload)
    session.add(supplier)
    session.commit()
    session.refresh(supplier)
    return supplier


@router.get("/experiments", response_model=list[ExperimentRead])
def list_experiments(session: SessionDep):
    return session.exec(select(Experiment).order_by(Experiment.created_at.desc())).all()


@router.post("/experiments", response_model=ExperimentRead, status_code=status.HTTP_201_CREATED)
def create_experiment(payload: ExperimentCreate, session: SessionDep):
    experiment = Experiment.model_validate(payload)
    session.add(experiment)
    session.commit()
    session.refresh(experiment)
    return experiment


@router.get("/finance-snapshots", response_model=list[FinanceSnapshotRead])
def list_finance_snapshots(session: SessionDep):
    return session.exec(
        select(FinanceSnapshot).order_by(FinanceSnapshot.recorded_on.desc(), FinanceSnapshot.created_at.desc())
    ).all()


@router.post(
    "/finance-snapshots",
    response_model=FinanceSnapshotRead,
    status_code=status.HTTP_201_CREATED,
)
def create_finance_snapshot(payload: FinanceSnapshotCreate, session: SessionDep):
    snapshot = FinanceSnapshot.model_validate(payload)
    session.add(snapshot)
    session.commit()
    session.refresh(snapshot)
    return snapshot


@router.get("/approval-gates", response_model=list[ApprovalGateRead])
def list_approval_gates(session: SessionDep):
    return session.exec(select(ApprovalGate).order_by(ApprovalGate.created_at.desc())).all()


@router.post("/approval-gates", response_model=ApprovalGateRead, status_code=status.HTTP_201_CREATED)
def create_approval_gate(payload: ApprovalGateCreate, session: SessionDep):
    gate = ApprovalGate.model_validate(payload)
    session.add(gate)
    session.commit()
    session.refresh(gate)
    return gate


@router.get("/decisions", response_model=list[DecisionRead])
def list_decisions(session: SessionDep):
    return session.exec(select(Decision).order_by(Decision.created_at.desc())).all()


@router.post("/decisions", response_model=DecisionRead, status_code=status.HTTP_201_CREATED)
def create_decision(payload: DecisionCreate, session: SessionDep):
    decision = Decision.model_validate(payload)
    session.add(decision)
    session.commit()
    session.refresh(decision)
    return decision


@router.get("/agents", response_model=list[AgentRead])
def list_agents(session: SessionDep):
    return session.exec(select(Agent).order_by(Agent.name)).all()


@router.post("/agents", response_model=AgentRead, status_code=status.HTTP_201_CREATED)
def create_agent(payload: AgentCreate, session: SessionDep):
    agent = Agent.model_validate(payload)
    session.add(agent)
    session.commit()
    session.refresh(agent)
    return agent


@router.get("/workflows", response_model=list[WorkflowRead])
def list_workflows(session: SessionDep):
    return session.exec(select(Workflow).order_by(Workflow.name)).all()


@router.post("/workflows", response_model=WorkflowRead, status_code=status.HTTP_201_CREATED)
def create_workflow(payload: WorkflowCreate, session: SessionDep):
    workflow = Workflow.model_validate(payload)
    session.add(workflow)
    session.commit()
    session.refresh(workflow)
    return workflow

