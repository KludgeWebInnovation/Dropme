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
    MARKET_DECISION_PACK = "market_decision_pack"
    LAUNCH_READINESS_CHECKLIST = "launch_readiness_checklist"
    STOREFRONT_BRIEF = "storefront_brief"
    SITE_BUILD_SPEC = "site_build_spec"
    VALIDATION_SPRINT_PLAN = "validation_sprint_plan"
    WEEKLY_REVIEW = "weekly_review"
    DECISION_LOG = "decision_log"


class AgentRunStatus(str, Enum):
    DRAFT = "draft"
    READY_FOR_REVIEW = "ready_for_review"
    ACCEPTED = "accepted"
    SUPERSEDED = "superseded"


class MarketDecisionStatus(str, Enum):
    DRAFT = "draft"
    RECOMMENDED = "recommended"
    FOUNDER_APPROVED = "founder_approved"
    SUPERSEDED = "superseded"


class LaunchReadinessStatus(str, Enum):
    BLOCKED = "blocked"
    IN_PROGRESS = "in_progress"
    READY_FOR_SITE_BUILD = "ready_for_site_build"
    READY_FOR_LAUNCH = "ready_for_launch"
    LIVE = "live"


class StorefrontBriefStatus(str, Enum):
    DRAFT = "draft"
    READY_FOR_BUILD = "ready_for_build"
    HANDED_OFF = "handed_off"
    LIVE = "live"


class SiteBuildSpecStatus(str, Enum):
    DRAFT = "draft"
    READY_FOR_BUILD = "ready_for_build"
    IN_BUILD = "in_build"
    PUBLISHED = "published"


class EvidenceKind(str, Enum):
    MARKET_PAGE = "market_page"
    MARKETPLACE_LISTING = "marketplace_listing"
    COMPETITOR_PAGE = "competitor_page"
    SUPPLIER_PAGE = "supplier_page"
    SUPPLIER_QUOTE = "supplier_quote"
    MANUAL_NOTE = "manual_note"


class EvidenceCaptureStatus(str, Enum):
    PENDING = "pending"
    FETCHED = "fetched"
    NEEDS_REVIEW = "needs_review"
    FAILED = "failed"
    ARCHIVED = "archived"


class FounderVerdict(str, Enum):
    USEFUL = "useful"
    WEAK = "weak"
    REJECT = "reject"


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
    market_decision_packs: list["MarketDecisionPack"] = Relationship(back_populates="product_opportunity")
    launch_readiness_checklists: list["LaunchReadinessChecklist"] = Relationship(back_populates="product_opportunity")
    storefront_briefs: list["StorefrontBrief"] = Relationship(back_populates="product_opportunity")
    site_build_specs: list["SiteBuildSpec"] = Relationship(back_populates="product_opportunity")
    evidence_items: list["EvidenceItem"] = Relationship(back_populates="product_opportunity")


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
    market_decision_packs: list["MarketDecisionPack"] = Relationship(back_populates="validation_sprint")
    launch_readiness_checklists: list["LaunchReadinessChecklist"] = Relationship(back_populates="validation_sprint")
    storefront_briefs: list["StorefrontBrief"] = Relationship(back_populates="validation_sprint")
    site_build_specs: list["SiteBuildSpec"] = Relationship(back_populates="validation_sprint")
    evidence_items: list["EvidenceItem"] = Relationship(back_populates="validation_sprint")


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
    conclusion: str | None = Field(default=None)
    key_evidence_bullets: str | None = Field(default=None)
    tradeoffs: str | None = Field(default=None)
    confidence_score: float | None = Field(default=None)
    freshness_warning: str | None = Field(default=None)
    recommended_next_action: str | None = Field(default=None)
    recommendation: str | None = Field(default=None)
    output_markdown: str
    source_notes: str | None = Field(default=None)
    reviewed_by: str | None = Field(default=None)
    reviewed_at: datetime | None = Field(default=None)


class AgentRunEvidenceLink(SQLModel, table=True):
    __tablename__ = "agent_run_evidence_links"

    agent_run_id: int | None = Field(default=None, foreign_key="agent_runs.id", primary_key=True)
    evidence_item_id: int | None = Field(default=None, foreign_key="evidence_items.id", primary_key=True)


class AgentRun(AgentRunBase, GitHubFileSyncFields, table=True):
    __tablename__ = "agent_runs"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    agent: Agent | None = Relationship(back_populates="agent_runs")
    product_opportunity: ProductOpportunity | None = Relationship(back_populates="agent_runs")
    validation_sprint: ValidationSprint | None = Relationship(back_populates="agent_runs")
    work_item: WorkItem | None = Relationship(back_populates="agent_runs")
    evidence_items: list["EvidenceItem"] = Relationship(back_populates="agent_runs", link_model=AgentRunEvidenceLink)

    @property
    def evidence_item_ids(self) -> list[int]:
        return [item.id for item in self.evidence_items if item.id is not None]


class EvidenceItemBase(SQLModel):
    product_opportunity_id: int = Field(foreign_key="product_opportunities.id")
    validation_sprint_id: int | None = Field(default=None, foreign_key="validation_sprints.id")
    evidence_kind: EvidenceKind
    target_market: Market | None = Field(default=None)
    source_url: str | None = Field(default=None)
    canonical_url: str | None = Field(default=None)
    source_title: str | None = Field(default=None)
    source_domain: str | None = Field(default=None)
    capture_status: EvidenceCaptureStatus = Field(default=EvidenceCaptureStatus.PENDING)
    captured_at: datetime | None = Field(default=None)
    last_fetched_at: datetime | None = Field(default=None)
    freshness_date: date | None = Field(default=None)
    meta_description: str | None = Field(default=None)
    structured_notes: str | None = Field(default=None)
    extracted_summary: str | None = Field(default=None)
    price_signal_zar: float | None = Field(default=None)
    shipping_signal: str | None = Field(default=None)
    moq_units: int | None = Field(default=None)
    supplier_lead_time_days: int | None = Field(default=None)
    founder_verdict: FounderVerdict | None = Field(default=None)


class EvidenceItem(EvidenceItemBase, GitHubFileSyncFields, table=True):
    __tablename__ = "evidence_items"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="evidence_items")
    validation_sprint: ValidationSprint | None = Relationship(back_populates="evidence_items")
    agent_runs: list[AgentRun] = Relationship(back_populates="evidence_items", link_model=AgentRunEvidenceLink)


class MarketDecisionPackBase(SQLModel):
    product_opportunity_id: int = Field(foreign_key="product_opportunities.id")
    validation_sprint_id: int | None = Field(default=None, foreign_key="validation_sprints.id")
    recommended_market: Market
    approved_market: Market | None = Field(default=None)
    status: MarketDecisionStatus = Field(default=MarketDecisionStatus.DRAFT)
    confidence_score: float = Field(default=0.0)
    south_africa_weighted_score: float = Field(default=0.0)
    united_states_weighted_score: float = Field(default=0.0)
    demand_quality_notes: str
    competition_intensity_notes: str
    delivery_complexity_notes: str
    payment_provider_notes: str
    support_burden_notes: str
    margin_resilience_notes: str
    recommendation_summary: str
    founder_notes: str | None = Field(default=None)
    approved_at: datetime | None = Field(default=None)


class MarketDecisionPack(MarketDecisionPackBase, GitHubFileSyncFields, table=True):
    __tablename__ = "market_decision_packs"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="market_decision_packs")
    validation_sprint: ValidationSprint | None = Relationship(back_populates="market_decision_packs")
    launch_readiness_checklists: list["LaunchReadinessChecklist"] = Relationship(back_populates="market_decision_pack")
    storefront_briefs: list["StorefrontBrief"] = Relationship(back_populates="market_decision_pack")


class LaunchReadinessChecklistBase(SQLModel):
    product_opportunity_id: int = Field(foreign_key="product_opportunities.id")
    validation_sprint_id: int | None = Field(default=None, foreign_key="validation_sprints.id")
    market_decision_pack_id: int | None = Field(default=None, foreign_key="market_decision_packs.id")
    supplier_ready: bool = Field(default=False)
    offer_ready: bool = Field(default=False)
    creative_ready: bool = Field(default=False)
    site_ready: bool = Field(default=False)
    analytics_ready: bool = Field(default=False)
    legal_ready: bool = Field(default=False)
    payment_ready: bool = Field(default=False)
    fulfillment_ready: bool = Field(default=False)
    support_ready: bool = Field(default=False)
    readiness_score_pct: float = Field(default=0.0)
    status: LaunchReadinessStatus = Field(default=LaunchReadinessStatus.BLOCKED)
    blocking_summary: str | None = Field(default=None)
    next_step: str | None = Field(default=None)
    notes: str | None = Field(default=None)


class LaunchReadinessChecklist(LaunchReadinessChecklistBase, GitHubFileSyncFields, table=True):
    __tablename__ = "launch_readiness_checklists"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="launch_readiness_checklists")
    validation_sprint: ValidationSprint | None = Relationship(back_populates="launch_readiness_checklists")
    market_decision_pack: MarketDecisionPack | None = Relationship(back_populates="launch_readiness_checklists")
    site_build_specs: list["SiteBuildSpec"] = Relationship(back_populates="launch_readiness_checklist")


class StorefrontBriefBase(SQLModel):
    product_opportunity_id: int = Field(foreign_key="product_opportunities.id")
    validation_sprint_id: int | None = Field(default=None, foreign_key="validation_sprints.id")
    market_decision_pack_id: int = Field(foreign_key="market_decision_packs.id")
    chosen_market: Market
    storefront_name: str
    domain_plan: str | None = Field(default=None)
    target_customer: str
    primary_problem: str
    primary_offer: str
    pricing_summary: str
    headline_direction: str
    page_strategy: str
    content_funnel: str
    support_contact: str | None = Field(default=None)
    status: StorefrontBriefStatus = Field(default=StorefrontBriefStatus.DRAFT)
    handoff_notes: str | None = Field(default=None)
    ready_for_build_at: datetime | None = Field(default=None)


class StorefrontBrief(StorefrontBriefBase, GitHubFileSyncFields, table=True):
    __tablename__ = "storefront_briefs"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="storefront_briefs")
    validation_sprint: ValidationSprint | None = Relationship(back_populates="storefront_briefs")
    market_decision_pack: MarketDecisionPack | None = Relationship(back_populates="storefront_briefs")
    site_build_specs: list["SiteBuildSpec"] = Relationship(back_populates="storefront_brief")


class SiteBuildSpecBase(SQLModel):
    product_opportunity_id: int = Field(foreign_key="product_opportunities.id")
    validation_sprint_id: int | None = Field(default=None, foreign_key="validation_sprints.id")
    storefront_brief_id: int = Field(foreign_key="storefront_briefs.id")
    launch_readiness_checklist_id: int | None = Field(default=None, foreign_key="launch_readiness_checklists.id")
    build_name: str
    theme_direction: str
    page_inventory: str
    copy_inputs: str
    media_inputs: str
    analytics_requirements: str
    policy_requirements: str
    checkout_requirements: str
    fulfillment_requirements: str
    status: SiteBuildSpecStatus = Field(default=SiteBuildSpecStatus.DRAFT)
    build_notes: str | None = Field(default=None)


class SiteBuildSpec(SiteBuildSpecBase, GitHubFileSyncFields, table=True):
    __tablename__ = "site_build_specs"

    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)

    product_opportunity: ProductOpportunity | None = Relationship(back_populates="site_build_specs")
    validation_sprint: ValidationSprint | None = Relationship(back_populates="site_build_specs")
    storefront_brief: StorefrontBrief | None = Relationship(back_populates="site_build_specs")
    launch_readiness_checklist: LaunchReadinessChecklist | None = Relationship(back_populates="site_build_specs")
