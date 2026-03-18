from datetime import datetime

from sqlmodel import SQLModel

from app.models import (
    AgentBase,
    ApprovalGateBase,
    DecisionBase,
    ExperimentBase,
    FinanceSnapshotBase,
    MarketStudyBase,
    ProductOpportunityBase,
    SupplierBase,
    WorkflowBase,
)


class ProductOpportunityCreate(ProductOpportunityBase):
    pass


class ProductOpportunityRead(ProductOpportunityBase):
    id: int
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}


class MarketStudyCreate(MarketStudyBase):
    pass


class MarketStudyRead(MarketStudyBase):
    id: int
    created_at: datetime
    model_config = {"from_attributes": True}


class SupplierCreate(SupplierBase):
    pass


class SupplierRead(SupplierBase):
    id: int
    created_at: datetime
    model_config = {"from_attributes": True}


class ExperimentCreate(ExperimentBase):
    pass


class ExperimentRead(ExperimentBase):
    id: int
    created_at: datetime
    model_config = {"from_attributes": True}


class FinanceSnapshotCreate(FinanceSnapshotBase):
    pass


class FinanceSnapshotRead(FinanceSnapshotBase):
    id: int
    created_at: datetime
    model_config = {"from_attributes": True}


class ApprovalGateCreate(ApprovalGateBase):
    pass


class ApprovalGateRead(ApprovalGateBase):
    id: int
    created_at: datetime
    model_config = {"from_attributes": True}


class DecisionCreate(DecisionBase):
    pass


class DecisionRead(DecisionBase):
    id: int
    created_at: datetime
    model_config = {"from_attributes": True}


class AgentCreate(AgentBase):
    pass


class AgentRead(AgentBase):
    id: int
    created_at: datetime
    model_config = {"from_attributes": True}


class WorkflowCreate(WorkflowBase):
    pass


class WorkflowRead(WorkflowBase):
    id: int
    created_at: datetime
    model_config = {"from_attributes": True}


class ControlTowerSnapshot(SQLModel):
    as_of: datetime
    monthly_budget_cap_zar: float
    monthly_spend_used_zar: float
    monthly_budget_remaining_zar: float
    active_experiment_count: int
    live_product_count: int
    research_candidate_count: int
    open_gate_count: int
    finance_snapshot: FinanceSnapshotRead | None = None
    top_opportunities: list[ProductOpportunityRead]
    open_gates: list[ApprovalGateRead]
    active_agents: list[AgentRead]
    active_workflows: list[WorkflowRead]

