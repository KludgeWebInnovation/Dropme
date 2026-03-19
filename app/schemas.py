from datetime import date, datetime

from sqlmodel import SQLModel

from app.models import (
    AgentBase,
    AgentRunBase,
    AgentRunStatus,
    ApprovalGateBase,
    ArtifactType,
    DecisionBase,
    DecisionStatus,
    ExperimentBase,
    ExperimentStatus,
    FinanceSnapshotBase,
    GateStatus,
    Market,
    MarketStudyBase,
    MarketStudyStatus,
    OpportunityStatus,
    ProductOpportunityBase,
    RiskLevel,
    SprintDecision,
    SupplierBase,
    SupplierStatus,
    SyncStatus,
    ValidationSprintBase,
    ValidationSprintStatus,
    WorkItemBase,
    WorkItemPriority,
    WorkItemStatus,
    WorkflowBase,
)


class IssueSyncMetadataRead(SQLModel):
    sync_status: SyncStatus
    last_synced_at: datetime | None = None
    last_sync_error: str | None = None
    github_issue_number: int | None = None
    github_issue_url: str | None = None

    model_config = {"from_attributes": True}


class FileSyncMetadataRead(SQLModel):
    sync_status: SyncStatus
    last_synced_at: datetime | None = None
    last_sync_error: str | None = None
    github_path: str | None = None
    github_blob_sha: str | None = None

    model_config = {"from_attributes": True}


class ProductOpportunityCreate(ProductOpportunityBase):
    pass


class ProductOpportunityUpdate(SQLModel):
    name: str | None = None
    category: str | None = None
    brand_angle: str | None = None
    target_market: Market | None = None
    product_type: str | None = None
    problem_statement: str | None = None
    selling_price_target_zar: float | None = None
    landed_cost_estimate_zar: float | None = None
    gross_margin_estimate_pct: float | None = None
    score: float | None = None
    risk_level: RiskLevel | None = None
    notes: str | None = None


class ProductOpportunityRead(ProductOpportunityBase, IssueSyncMetadataRead):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MarketStudyCreate(MarketStudyBase):
    pass


class MarketStudyUpdate(SQLModel):
    product_opportunity_id: int | None = None
    market: Market | None = None
    demand_signal_summary: str | None = None
    competition_summary: str | None = None
    logistics_summary: str | None = None
    regulatory_summary: str | None = None
    recommendation: str | None = None
    confidence_score: float | None = None
    status: MarketStudyStatus | None = None
    completed_at: datetime | None = None


class MarketStudyRead(MarketStudyBase, FileSyncMetadataRead):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}


class SupplierCreate(SupplierBase):
    pass


class SupplierUpdate(SQLModel):
    product_opportunity_id: int | None = None
    name: str | None = None
    country: str | None = None
    contact_name: str | None = None
    contact_email: str | None = None
    moq_units: int | None = None
    sample_cost_zar: float | None = None
    unit_cost_zar: float | None = None
    lead_time_days: int | None = None
    trade_assurance: bool | None = None
    reliability_score: float | None = None
    shipping_notes: str | None = None
    notes: str | None = None
    status: SupplierStatus | None = None


class SupplierRead(SupplierBase, FileSyncMetadataRead):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ExperimentCreate(ExperimentBase):
    pass


class ExperimentUpdate(SQLModel):
    product_opportunity_id: int | None = None
    market: Market | None = None
    channel: str | None = None
    hypothesis: str | None = None
    budget_allocated_zar: float | None = None
    spend_to_date_zar: float | None = None
    revenue_to_date_zar: float | None = None
    conversion_rate_pct: float | None = None
    cost_per_acquisition_zar: float | None = None
    learnings: str | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None


class ExperimentRead(ExperimentBase, IssueSyncMetadataRead):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}


class FinanceSnapshotCreate(FinanceSnapshotBase):
    pass


class FinanceSnapshotUpdate(SQLModel):
    recorded_on: date | None = None
    cash_on_hand_zar: float | None = None
    monthly_budget_cap_zar: float | None = None
    ad_spend_zar: float | None = None
    software_spend_zar: float | None = None
    sample_spend_zar: float | None = None
    revenue_zar: float | None = None
    cogs_zar: float | None = None
    gross_profit_zar: float | None = None
    net_profit_zar: float | None = None
    notes: str | None = None


class FinanceSnapshotRead(FinanceSnapshotBase):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ApprovalGateCreate(ApprovalGateBase):
    pass


class ApprovalGateUpdate(SQLModel):
    product_opportunity_id: int | None = None
    gate_name: str | None = None
    owner_role: str | None = None
    criteria_summary: str | None = None
    due_date: date | None = None
    decided_at: datetime | None = None
    notes: str | None = None
    decision_id: int | None = None


class ApprovalGateRead(ApprovalGateBase, IssueSyncMetadataRead):
    id: int
    created_at: datetime

    model_config = {"from_attributes": True}


class DecisionCreate(DecisionBase):
    pass


class DecisionUpdate(SQLModel):
    title: str | None = None
    decision_type: str | None = None
    rationale: str | None = None
    impact_level: str | None = None
    owner_role: str | None = None
    status: DecisionStatus | None = None
    decided_on: date | None = None
    next_review_on: date | None = None
    implementation_notes: str | None = None
    product_opportunity_id: int | None = None


class DecisionRead(DecisionBase, FileSyncMetadataRead):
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


class ValidationSprintCreate(ValidationSprintBase):
    pass


class ValidationSprintUpdate(SQLModel):
    product_opportunity_id: int | None = None
    experiment_id: int | None = None
    sprint_name: str | None = None
    primary_market: Market | None = None
    channel: str | None = None
    objective: str | None = None
    hypothesis: str | None = None
    budget_cap_zar: float | None = None
    organic_content_count_target: int | None = None
    micro_paid_test_enabled: bool | None = None
    store_url: str | None = None
    success_criteria: str | None = None
    review_summary: str | None = None
    founder_decision: SprintDecision | None = None
    sprint_start_on: date | None = None
    sprint_end_on: date | None = None
    launched_at: datetime | None = None
    reviewed_at: datetime | None = None


class ValidationSprintRead(ValidationSprintBase, FileSyncMetadataRead):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WorkItemCreate(WorkItemBase):
    pass


class WorkItemUpdate(SQLModel):
    title: str | None = None
    description: str | None = None
    product_opportunity_id: int | None = None
    validation_sprint_id: int | None = None
    agent_id: int | None = None
    owner_role: str | None = None
    artifact_type: ArtifactType | None = None
    priority: WorkItemPriority | None = None
    requires_founder_approval: bool | None = None
    due_date: date | None = None
    blocked_reason: str | None = None
    next_step: str | None = None


class WorkItemRead(WorkItemBase):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class AgentRunCreate(AgentRunBase):
    pass


class AgentRunUpdate(SQLModel):
    agent_id: int | None = None
    product_opportunity_id: int | None = None
    validation_sprint_id: int | None = None
    work_item_id: int | None = None
    artifact_type: ArtifactType | None = None
    run_status: AgentRunStatus | None = None
    summary: str | None = None
    recommendation: str | None = None
    output_markdown: str | None = None
    source_notes: str | None = None
    reviewed_by: str | None = None
    reviewed_at: datetime | None = None


class AgentRunRead(AgentRunBase, FileSyncMetadataRead):
    id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class OpportunityTransition(SQLModel):
    status: OpportunityStatus


class ExperimentTransition(SQLModel):
    status: ExperimentStatus


class ApprovalGateTransition(SQLModel):
    gate_status: GateStatus
    notes: str | None = None


class ValidationSprintTransition(SQLModel):
    status: ValidationSprintStatus


class WorkItemTransition(SQLModel):
    status: WorkItemStatus
    blocked_reason: str | None = None


class SyncFailureRead(SQLModel):
    resource_type: str
    record_id: int
    title: str
    detail: str
    href: str


class NextActionRead(SQLModel):
    title: str
    detail: str
    href: str
    priority: str


class GitHubSyncResultRead(SQLModel):
    sync_status: SyncStatus
    message: str
    resource_type: str
    record_id: int
    github_issue_url: str | None = None
    github_path: str | None = None
    last_synced_at: datetime | None = None


class ControlTowerSnapshot(SQLModel):
    as_of: datetime
    monthly_budget_cap_zar: float
    monthly_spend_used_zar: float
    monthly_budget_remaining_zar: float
    active_experiment_count: int
    active_validation_sprint_count: int
    live_product_count: int
    research_candidate_count: int
    open_gate_count: int
    finance_snapshot: FinanceSnapshotRead | None = None
    top_opportunities: list[ProductOpportunityRead]
    open_gates: list[ApprovalGateRead]
    due_gates: list[ApprovalGateRead]
    active_validation_sprints: list[ValidationSprintRead]
    blocked_work_items: list[WorkItemRead]
    recent_agent_runs: list[AgentRunRead]
    active_agents: list[AgentRead]
    active_workflows: list[WorkflowRead]
    sync_failures: list[SyncFailureRead]
    next_action_queue: list[NextActionRead]
    last_decision: DecisionRead | None = None
    budget_warning: str | None = None
