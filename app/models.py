from datetime import UTC, date, datetime
from enum import Enum

from sqlmodel import Field, Relationship, SQLModel


def utc_now() -> datetime:
    return datetime.now(UTC)


class Market(str, Enum):
    SOUTH_AFRICA = "south_africa"
    UNITED_STATES = "united_states"
    DUAL_TRACK = "dual_track"


class OpportunityStatus(str, Enum):
    BACKLOG = "backlog"
    RESEARCHING = "researching"
    GATE_REVIEW = "gate_review"
    APPROVED_FOR_TEST = "approved_for_test"
    TESTING = "testing"
    LIVE = "live"
    REJECTED = "rejected"


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class MarketStudyStatus(str, Enum):
    PLANNED = "planned"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class SupplierStatus(str, Enum):
    SOURCED = "sourced"
    SAMPLED = "sampled"
    APPROVED = "approved"
    REJECTED = "rejected"


class ExperimentStatus(str, Enum):
    PLANNED = "planned"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    KILLED = "killed"


class GateStatus(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    BLOCKED = "blocked"


class DecisionStatus(str, Enum):
    ACTIVE = "active"
    SUPERSEDED = "superseded"


class AgentStatus(str, Enum):
    ACTIVE = "active"
    STANDBY = "standby"
    PAUSED = "paused"


class WorkflowStatus(str, Enum):
    ACTIVE = "active"
    DRAFT = "draft"
    PAUSED = "paused"


class ValidationSprintStatus(str, Enum):
    PLANNED = "planned"
    READY_FOR_APPROVAL = "ready_for_approval"
    ACTIVE = "active"
    REVIEW = "review"
    ITERATING = "iterating"
    COMPLETED = "completed"
    KILLED = "killed"


class SprintDecision(str, Enum):
    PENDING = "pending"
    CONTINUE = "continue"
    ITERATE = "iterate"
    KILL = "kill"


class WorkItemStatus(str, Enum):
    TODO = "todo"
    IN_PROGRESS = "in_progress"
    BLOCKED = "blocked"
    DONE = "done"
    CANCELLED = "cancelled"


class WorkItemPriority(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ArtifactType(str, Enum):
    OPPORTUNITY_BRIEF = "opportunity_brief"
    OPPORTUNITY_SCORECARD = "opportunity_scorecard"
    SUPPLIER_ECONOMICS_SHEET = "supplier_economics_sheet"
    OFFER_BRIEF = "offer_brief"
    CREATIVE_BRIEF = "creative_brief"
    VALIDATION_SPRINT_PLAN = "validation_sprint_plan"
    WEEKLY_REVIEW = "weekly_review"
    DECISION_LOG = "decision_log"


class AgentRunStatus(str, Enum):
    DRAFT = "draft"
    READY_FOR_REVIEW = "ready_for_review"
    ACCEPTED = "accepted"
    SUPERSEDED = "superseded"


class SyncStatus(str, Enum):
    PENDING = "pending"
    SYNCED = "synced"
    SYNC_FAILED = "sync_failed"


class GitHubSyncFields(SQLModel):
    sync_status: SyncStatus = Field(default=SyncStatus.PENDING)
    last_synced_at: datetime | None = Field(default=None)
    last_sync_error: str | None = Field(default=None)


class GitHubIssueSyncFields(GitHubSyncFields):
    github_issue_number: int | None = Field(default=None)
    github_issue_url: str | None = Field(default=None)


class GitHubFileSyncFields(GitHubSyncFields):
    github_path: str | None = Field(default=None)
    github_blob_sha: str | None = Field(default=None)


class ProductOpportunityBase(SQLModel):
    name: str = Field(index=True)
    category: str
    brand_angle: str
    target_market: Market = Field(default=Market.DUAL_TRACK)
    product_type: str = Field(default="physical")
    problem_statement: str
    selling_price_target_zar: float | None = Field(default=None)
    landed_cost_estimate_zar: float | None = Field(default=None)
    gross_margin_estimate_pct: float | None = Field(default=None)
    score: float = Field(default=0.0)
    status: OpportunityStatus = Field(default=OpportunityStatus.BACKLOG)
    risk_level: RiskLevel = Field(default=RiskLevel.LOW)
    notes: str | None = Field(default=None)


class ProductOpportunity(ProductOpportunityBase, GitHubIssueSyncFields, table=True):
    __tablename__ = "product_opportunities"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    market_studies: list["MarketStudy"] = Relationship(back_populates="product_opportunity")
    suppliers: list["Supplier"] = Relationship(back_populates="product_opportunity")
    experiments: list["Experiment"] = Relationship(back_populates="product_opportunity")
    approval_gates: list["ApprovalGate"] = Relationship(back_populates="product_opportunity")
    decisions: list["Decision"] = Relationship(back_populates="product_opportunity")
    validation_sprints: list["ValidationSprint"] = Relationship(back_populates="product_opportunity")
    work_items: list["WorkItem"] = Relationship(back_populates="product_opportunity")
    agent_runs: list["AgentRun"] = Relationship(back_populates="product_opportunity")


class MarketStudyBase(SQLModel):
    product_opportunity_id: int = Field(foreign_key="product_opportunities.id")
    market: Market
    demand_signal_summary: str
    competition_summary: str
    logistics_summary: str
    regulatory_summary: str
    recommendation: str
    confidence_score: float = Field(default=0.0)
    status: MarketStudyStatus = Field(default=MarketStudyStatus.PLANNED)
    completed_at: datetime | None = Field(default=None)


class MarketStudy(MarketStudyBase, GitHubFileSyncFields, table=True):
    __tablename__ = "market_studies"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="market_studies")


class SupplierBase(SQLModel):
    product_opportunity_id: int = Field(foreign_key="product_opportunities.id")
    name: str
    country: str
    contact_name: str | None = Field(default=None)
    contact_email: str | None = Field(default=None)
    moq_units: int | None = Field(default=None)
    sample_cost_zar: float | None = Field(default=None)
    unit_cost_zar: float | None = Field(default=None)
    lead_time_days: int | None = Field(default=None)
    trade_assurance: bool = Field(default=False)
    reliability_score: float = Field(default=0.0)
    shipping_notes: str | None = Field(default=None)
    notes: str | None = Field(default=None)
    status: SupplierStatus = Field(default=SupplierStatus.SOURCED)


class Supplier(SupplierBase, GitHubFileSyncFields, table=True):
    __tablename__ = "suppliers"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="suppliers")


class ExperimentBase(SQLModel):
    product_opportunity_id: int = Field(foreign_key="product_opportunities.id")
    market: Market
    channel: str
    hypothesis: str
    budget_allocated_zar: float = Field(default=0.0)
    spend_to_date_zar: float = Field(default=0.0)
    revenue_to_date_zar: float = Field(default=0.0)
    conversion_rate_pct: float | None = Field(default=None)
    cost_per_acquisition_zar: float | None = Field(default=None)
    learnings: str | None = Field(default=None)
    status: ExperimentStatus = Field(default=ExperimentStatus.PLANNED)
    started_at: datetime | None = Field(default=None)
    ended_at: datetime | None = Field(default=None)


class Experiment(ExperimentBase, GitHubIssueSyncFields, table=True):
    __tablename__ = "experiments"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="experiments")
    validation_sprints: list["ValidationSprint"] = Relationship(back_populates="experiment")


class FinanceSnapshotBase(SQLModel):
    recorded_on: date = Field(default_factory=date.today)
    cash_on_hand_zar: float = Field(default=0.0)
    monthly_budget_cap_zar: float = Field(default=0.0)
    ad_spend_zar: float = Field(default=0.0)
    software_spend_zar: float = Field(default=0.0)
    sample_spend_zar: float = Field(default=0.0)
    revenue_zar: float = Field(default=0.0)
    cogs_zar: float = Field(default=0.0)
    gross_profit_zar: float = Field(default=0.0)
    net_profit_zar: float = Field(default=0.0)
    notes: str | None = Field(default=None)


class FinanceSnapshot(FinanceSnapshotBase, table=True):
    __tablename__ = "finance_snapshots"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)


class DecisionBase(SQLModel):
    title: str
    decision_type: str
    rationale: str
    impact_level: str
    owner_role: str
    status: DecisionStatus = Field(default=DecisionStatus.ACTIVE)
    decided_on: date = Field(default_factory=date.today)
    next_review_on: date | None = Field(default=None)
    implementation_notes: str | None = Field(default=None)
    product_opportunity_id: int | None = Field(default=None, foreign_key="product_opportunities.id")


class Decision(DecisionBase, GitHubFileSyncFields, table=True):
    __tablename__ = "decisions"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="decisions")
    approval_gates: list["ApprovalGate"] = Relationship(back_populates="decision")


class ApprovalGateBase(SQLModel):
    product_opportunity_id: int = Field(foreign_key="product_opportunities.id")
    gate_name: str
    owner_role: str
    criteria_summary: str
    gate_status: GateStatus = Field(default=GateStatus.PENDING)
    due_date: date | None = Field(default=None)
    decided_at: datetime | None = Field(default=None)
    notes: str | None = Field(default=None)
    decision_id: int | None = Field(default=None, foreign_key="decisions.id")


class ApprovalGate(ApprovalGateBase, GitHubIssueSyncFields, table=True):
    __tablename__ = "approval_gates"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="approval_gates")
    decision: Decision | None = Relationship(back_populates="approval_gates")


class AgentBase(SQLModel):
    name: str
    role: str
    prompt_path: str
    cadence: str
    output_location: str
    current_focus: str | None = Field(default=None)
    status: AgentStatus = Field(default=AgentStatus.ACTIVE)
    last_run_at: datetime | None = Field(default=None)


class Agent(AgentBase, table=True):
    __tablename__ = "agents"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)

    workflows: list["Workflow"] = Relationship(back_populates="agent")
    work_items: list["WorkItem"] = Relationship(back_populates="agent")
    agent_runs: list["AgentRun"] = Relationship(back_populates="agent")


class WorkflowBase(SQLModel):
    name: str
    purpose: str
    cadence: str
    tool_stack: str
    owner_role: str
    definition_path: str
    automation_hint: str | None = Field(default=None)
    status: WorkflowStatus = Field(default=WorkflowStatus.ACTIVE)
    last_run_at: datetime | None = Field(default=None)
    next_run_at: datetime | None = Field(default=None)
    agent_id: int | None = Field(default=None, foreign_key="agents.id")


class Workflow(WorkflowBase, table=True):
    __tablename__ = "workflows"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)

    agent: Agent | None = Relationship(back_populates="workflows")


class ValidationSprintBase(SQLModel):
    product_opportunity_id: int = Field(foreign_key="product_opportunities.id")
    experiment_id: int | None = Field(default=None, foreign_key="experiments.id")
    sprint_name: str
    primary_market: Market = Field(default=Market.DUAL_TRACK)
    channel: str = Field(default="store_plus_organic")
    objective: str
    hypothesis: str
    budget_cap_zar: float = Field(default=0.0)
    organic_content_count_target: int = Field(default=7)
    micro_paid_test_enabled: bool = Field(default=False)
    store_url: str | None = Field(default=None)
    success_criteria: str | None = Field(default=None)
    review_summary: str | None = Field(default=None)
    status: ValidationSprintStatus = Field(default=ValidationSprintStatus.PLANNED)
    founder_decision: SprintDecision = Field(default=SprintDecision.PENDING)
    sprint_start_on: date | None = Field(default=None)
    sprint_end_on: date | None = Field(default=None)
    launched_at: datetime | None = Field(default=None)
    reviewed_at: datetime | None = Field(default=None)


class ValidationSprint(ValidationSprintBase, GitHubFileSyncFields, table=True):
    __tablename__ = "validation_sprints"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="validation_sprints")
    experiment: Experiment | None = Relationship(back_populates="validation_sprints")
    work_items: list["WorkItem"] = Relationship(back_populates="validation_sprint")
    agent_runs: list["AgentRun"] = Relationship(back_populates="validation_sprint")


class WorkItemBase(SQLModel):
    title: str
    description: str
    product_opportunity_id: int | None = Field(default=None, foreign_key="product_opportunities.id")
    validation_sprint_id: int | None = Field(default=None, foreign_key="validation_sprints.id")
    agent_id: int | None = Field(default=None, foreign_key="agents.id")
    owner_role: str = Field(default="founder")
    artifact_type: ArtifactType | None = Field(default=None)
    priority: WorkItemPriority = Field(default=WorkItemPriority.MEDIUM)
    status: WorkItemStatus = Field(default=WorkItemStatus.TODO)
    requires_founder_approval: bool = Field(default=False)
    due_date: date | None = Field(default=None)
    blocked_reason: str | None = Field(default=None)
    next_step: str | None = Field(default=None)


class WorkItem(WorkItemBase, table=True):
    __tablename__ = "work_items"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="work_items")
    validation_sprint: ValidationSprint | None = Relationship(back_populates="work_items")
    agent: Agent | None = Relationship(back_populates="work_items")
    agent_runs: list["AgentRun"] = Relationship(back_populates="work_item")


class AgentRunBase(SQLModel):
    agent_id: int = Field(foreign_key="agents.id")
    product_opportunity_id: int | None = Field(default=None, foreign_key="product_opportunities.id")
    validation_sprint_id: int | None = Field(default=None, foreign_key="validation_sprints.id")
    work_item_id: int | None = Field(default=None, foreign_key="work_items.id")
    artifact_type: ArtifactType
    run_status: AgentRunStatus = Field(default=AgentRunStatus.READY_FOR_REVIEW)
    summary: str
    recommendation: str | None = Field(default=None)
    output_markdown: str
    source_notes: str | None = Field(default=None)
    reviewed_by: str | None = Field(default=None)
    reviewed_at: datetime | None = Field(default=None)


class AgentRun(AgentRunBase, GitHubFileSyncFields, table=True):
    __tablename__ = "agent_runs"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    agent: Agent | None = Relationship(back_populates="agent_runs")
    product_opportunity: ProductOpportunity | None = Relationship(back_populates="agent_runs")
    validation_sprint: ValidationSprint | None = Relationship(back_populates="agent_runs")
    work_item: WorkItem | None = Relationship(back_populates="agent_runs")
