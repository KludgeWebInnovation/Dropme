from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlmodel import Session, select

from app.config import Settings
from app.control_tower import (
    build_control_tower_snapshot,
    build_launch_readiness_summary,
    build_market_decision_summary,
    build_sprint_command_snapshot,
    build_validation_pipeline_snapshot,
)
from app.database import get_session
from app.github_sync import GitHubSyncService
from app.models import (
    Agent,
    AgentRun,
    AgentRunStatus,
    ApprovalGate,
    ArtifactType,
    Decision,
    DecisionStatus,
    Experiment,
    FinanceSnapshot,
    LaunchReadinessChecklist,
    LaunchReadinessStatus,
    Market,
    MarketDecisionPack,
    MarketDecisionStatus,
    MarketStudy,
    MarketStudyStatus,
    OpportunityStatus,
    ProductOpportunity,
    RiskLevel,
    SiteBuildSpec,
    SiteBuildSpecStatus,
    SprintDecision,
    StorefrontBrief,
    StorefrontBriefStatus,
    Supplier,
    SupplierStatus,
    ValidationSprint,
    ValidationSprintStatus,
    WorkItem,
    WorkItemPriority,
    WorkItemStatus,
)
from app.schemas import (
    AgentRunCreate,
    AgentRunUpdate,
    ApprovalGateCreate,
    ApprovalGateTransition,
    ApprovalGateUpdate,
    DecisionCreate,
    DecisionUpdate,
    ExperimentCreate,
    ExperimentTransition,
    ExperimentUpdate,
    FinanceSnapshotCreate,
    FinanceSnapshotUpdate,
    LaunchReadinessChecklistCreate,
    LaunchReadinessChecklistUpdate,
    MarketDecisionPackCreate,
    MarketDecisionPackUpdate,
    MarketStudyCreate,
    MarketStudyUpdate,
    OpportunityTransition,
    ProductOpportunityCreate,
    ProductOpportunityUpdate,
    SiteBuildSpecCreate,
    SiteBuildSpecUpdate,
    StorefrontBriefCreate,
    StorefrontBriefUpdate,
    SupplierCreate,
    SupplierUpdate,
    ValidationSprintCreate,
    ValidationSprintTransition,
    ValidationSprintUpdate,
    WorkItemCreate,
    WorkItemTransition,
    WorkItemUpdate,
)
from app.services import (
    APPROVAL_GATE_TRANSITIONS,
    EXPERIMENT_TRANSITIONS,
    OPPORTUNITY_TRANSITIONS,
    VALIDATION_SPRINT_TRANSITIONS,
    WORK_ITEM_TRANSITIONS,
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


@dataclass(frozen=True)
class FieldSpec:
    name: str
    label: str
    kind: str = "text"
    required: bool = False
    rows: int = 4
    step: str | None = None
    options: tuple[tuple[str, str], ...] | None = None
    source: str | None = None


@dataclass(frozen=True)
class ResourceConfig:
    key: str
    title: str
    model: Any
    create_schema: Any
    update_schema: Any
    fields: tuple[FieldSpec, ...]
    list_columns: tuple[tuple[str, str], ...]
    allow_sync: bool = True
    transition_kind: str | None = None


def enum_options(enum_cls) -> tuple[tuple[str, str], ...]:
    return tuple((item.value, item.value.replace("_", " ").title()) for item in enum_cls)


RESOURCE_CONFIGS: dict[str, ResourceConfig] = {
    "product-opportunities": ResourceConfig(
        key="product-opportunities",
        title="Product Opportunities",
        model=ProductOpportunity,
        create_schema=ProductOpportunityCreate,
        update_schema=ProductOpportunityUpdate,
        fields=(
            FieldSpec("name", "Name", required=True),
            FieldSpec("category", "Category", required=True),
            FieldSpec("brand_angle", "Brand Angle", required=True),
            FieldSpec("target_market", "Target Market", kind="select", required=True, options=enum_options(Market)),
            FieldSpec("product_type", "Product Type", required=True),
            FieldSpec("problem_statement", "Problem Statement", kind="textarea", required=True, rows=5),
            FieldSpec("selling_price_target_zar", "Selling Price Target (ZAR)", kind="number", step="0.01"),
            FieldSpec("landed_cost_estimate_zar", "Landed Cost Estimate (ZAR)", kind="number", step="0.01"),
            FieldSpec("gross_margin_estimate_pct", "Gross Margin Estimate (%)", kind="number", step="0.1"),
            FieldSpec("score", "Score", kind="number", step="1"),
            FieldSpec("risk_level", "Risk Level", kind="select", required=True, options=enum_options(RiskLevel)),
            FieldSpec("notes", "Notes", kind="textarea", rows=5),
        ),
        list_columns=(("name", "Name"), ("status", "Status"), ("score", "Score"), ("sync_status", "Sync")),
        transition_kind="opportunity",
    ),
    "market-studies": ResourceConfig(
        key="market-studies",
        title="Market Studies",
        model=MarketStudy,
        create_schema=MarketStudyCreate,
        update_schema=MarketStudyUpdate,
        fields=(
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", required=True, source="product-opportunities"),
            FieldSpec("market", "Market", kind="select", required=True, options=enum_options(Market)),
            FieldSpec("demand_signal_summary", "Demand Signal Summary", kind="textarea", required=True, rows=4),
            FieldSpec("competition_summary", "Competition Summary", kind="textarea", required=True, rows=4),
            FieldSpec("logistics_summary", "Logistics Summary", kind="textarea", required=True, rows=4),
            FieldSpec("regulatory_summary", "Regulatory Summary", kind="textarea", required=True, rows=4),
            FieldSpec("recommendation", "Recommendation", kind="textarea", required=True, rows=4),
            FieldSpec("confidence_score", "Confidence Score", kind="number", step="0.01"),
            FieldSpec("status", "Status", kind="select", required=True, options=enum_options(MarketStudyStatus)),
            FieldSpec("completed_at", "Completed At", kind="datetime-local"),
        ),
        list_columns=(("product_opportunity_id", "Opportunity"), ("market", "Market"), ("status", "Status"), ("sync_status", "Sync")),
    ),
    "suppliers": ResourceConfig(
        key="suppliers",
        title="Suppliers",
        model=Supplier,
        create_schema=SupplierCreate,
        update_schema=SupplierUpdate,
        fields=(
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", required=True, source="product-opportunities"),
            FieldSpec("name", "Supplier Name", required=True),
            FieldSpec("country", "Country", required=True),
            FieldSpec("contact_name", "Contact Name"),
            FieldSpec("contact_email", "Contact Email"),
            FieldSpec("moq_units", "MOQ Units", kind="number", step="1"),
            FieldSpec("sample_cost_zar", "Sample Cost (ZAR)", kind="number", step="0.01"),
            FieldSpec("unit_cost_zar", "Unit Cost (ZAR)", kind="number", step="0.01"),
            FieldSpec("lead_time_days", "Lead Time (days)", kind="number", step="1"),
            FieldSpec("trade_assurance", "Trade Assurance", kind="checkbox"),
            FieldSpec("reliability_score", "Reliability Score", kind="number", step="0.01"),
            FieldSpec("shipping_notes", "Shipping Notes", kind="textarea", rows=4),
            FieldSpec("notes", "Notes", kind="textarea", rows=4),
            FieldSpec("status", "Status", kind="select", required=True, options=enum_options(SupplierStatus)),
        ),
        list_columns=(("name", "Supplier"), ("country", "Country"), ("status", "Status"), ("sync_status", "Sync")),
    ),
    "experiments": ResourceConfig(
        key="experiments",
        title="Experiments",
        model=Experiment,
        create_schema=ExperimentCreate,
        update_schema=ExperimentUpdate,
        fields=(
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", required=True, source="product-opportunities"),
            FieldSpec("market", "Market", kind="select", required=True, options=enum_options(Market)),
            FieldSpec("channel", "Channel", required=True),
            FieldSpec("hypothesis", "Hypothesis", kind="textarea", required=True, rows=4),
            FieldSpec("budget_allocated_zar", "Budget Allocated (ZAR)", kind="number", step="0.01"),
            FieldSpec("spend_to_date_zar", "Spend To Date (ZAR)", kind="number", step="0.01"),
            FieldSpec("revenue_to_date_zar", "Revenue To Date (ZAR)", kind="number", step="0.01"),
            FieldSpec("conversion_rate_pct", "Conversion Rate (%)", kind="number", step="0.01"),
            FieldSpec("cost_per_acquisition_zar", "CPA (ZAR)", kind="number", step="0.01"),
            FieldSpec("learnings", "Learnings", kind="textarea", rows=4),
            FieldSpec("started_at", "Started At", kind="datetime-local"),
            FieldSpec("ended_at", "Ended At", kind="datetime-local"),
        ),
        list_columns=(("channel", "Channel"), ("status", "Status"), ("budget_allocated_zar", "Budget"), ("sync_status", "Sync")),
        transition_kind="experiment",
    ),
    "finance-snapshots": ResourceConfig(
        key="finance-snapshots",
        title="Finance Snapshots",
        model=FinanceSnapshot,
        create_schema=FinanceSnapshotCreate,
        update_schema=FinanceSnapshotUpdate,
        fields=(
            FieldSpec("recorded_on", "Recorded On", kind="date", required=True),
            FieldSpec("cash_on_hand_zar", "Cash On Hand (ZAR)", kind="number", step="0.01"),
            FieldSpec("monthly_budget_cap_zar", "Monthly Budget Cap (ZAR)", kind="number", step="0.01"),
            FieldSpec("ad_spend_zar", "Ad Spend (ZAR)", kind="number", step="0.01"),
            FieldSpec("software_spend_zar", "Software Spend (ZAR)", kind="number", step="0.01"),
            FieldSpec("sample_spend_zar", "Sample Spend (ZAR)", kind="number", step="0.01"),
            FieldSpec("revenue_zar", "Revenue (ZAR)", kind="number", step="0.01"),
            FieldSpec("cogs_zar", "COGS (ZAR)", kind="number", step="0.01"),
            FieldSpec("gross_profit_zar", "Gross Profit (ZAR)", kind="number", step="0.01"),
            FieldSpec("net_profit_zar", "Net Profit (ZAR)", kind="number", step="0.01"),
            FieldSpec("notes", "Notes", kind="textarea", rows=4),
        ),
        list_columns=(("recorded_on", "Recorded"), ("monthly_budget_cap_zar", "Budget Cap"), ("net_profit_zar", "Net Profit")),
        allow_sync=False,
    ),
    "approval-gates": ResourceConfig(
        key="approval-gates",
        title="Approval Gates",
        model=ApprovalGate,
        create_schema=ApprovalGateCreate,
        update_schema=ApprovalGateUpdate,
        fields=(
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", required=True, source="product-opportunities"),
            FieldSpec("gate_name", "Gate Name", required=True),
            FieldSpec("owner_role", "Owner Role", required=True),
            FieldSpec("criteria_summary", "Criteria Summary", kind="textarea", required=True, rows=4),
            FieldSpec("due_date", "Due Date", kind="date"),
            FieldSpec("notes", "Notes", kind="textarea", rows=4),
            FieldSpec("decision_id", "Decision", kind="select", source="decisions"),
        ),
        list_columns=(("gate_name", "Gate"), ("gate_status", "Status"), ("due_date", "Due"), ("sync_status", "Sync")),
        transition_kind="approval-gate",
    ),
    "decisions": ResourceConfig(
        key="decisions",
        title="Decisions",
        model=Decision,
        create_schema=DecisionCreate,
        update_schema=DecisionUpdate,
        fields=(
            FieldSpec("title", "Title", required=True),
            FieldSpec("decision_type", "Decision Type", required=True),
            FieldSpec("rationale", "Rationale", kind="textarea", required=True, rows=5),
            FieldSpec("impact_level", "Impact Level", required=True),
            FieldSpec("owner_role", "Owner Role", required=True),
            FieldSpec("status", "Status", kind="select", required=True, options=enum_options(DecisionStatus)),
            FieldSpec("decided_on", "Decided On", kind="date", required=True),
            FieldSpec("next_review_on", "Next Review On", kind="date"),
            FieldSpec("implementation_notes", "Implementation Notes", kind="textarea", rows=4),
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", source="product-opportunities"),
        ),
        list_columns=(("title", "Title"), ("decision_type", "Type"), ("status", "Status"), ("sync_status", "Sync")),
    ),
    "validation-sprints": ResourceConfig(
        key="validation-sprints",
        title="Validation Sprints",
        model=ValidationSprint,
        create_schema=ValidationSprintCreate,
        update_schema=ValidationSprintUpdate,
        fields=(
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", required=True, source="product-opportunities"),
            FieldSpec("experiment_id", "Experiment", kind="select", source="experiments"),
            FieldSpec("sprint_name", "Sprint Name", required=True),
            FieldSpec("primary_market", "Primary Market", kind="select", required=True, options=enum_options(Market)),
            FieldSpec("channel", "Channel", required=True),
            FieldSpec("objective", "Objective", kind="textarea", required=True, rows=4),
            FieldSpec("hypothesis", "Hypothesis", kind="textarea", required=True, rows=4),
            FieldSpec("budget_cap_zar", "Budget Cap (ZAR)", kind="number", step="0.01"),
            FieldSpec("organic_content_count_target", "Organic Content Target", kind="number", step="1"),
            FieldSpec("micro_paid_test_enabled", "Micro Paid Test Enabled", kind="checkbox"),
            FieldSpec("store_url", "Store URL"),
            FieldSpec("success_criteria", "Success Criteria", kind="textarea", rows=4),
            FieldSpec("review_summary", "Review Summary", kind="textarea", rows=4),
            FieldSpec("founder_decision", "Founder Decision", kind="select", required=True, options=enum_options(SprintDecision)),
            FieldSpec("sprint_start_on", "Sprint Start", kind="date"),
            FieldSpec("sprint_end_on", "Sprint End", kind="date"),
            FieldSpec("launched_at", "Launched At", kind="datetime-local"),
            FieldSpec("reviewed_at", "Reviewed At", kind="datetime-local"),
        ),
        list_columns=(("sprint_name", "Sprint"), ("status", "Status"), ("founder_decision", "Decision"), ("sync_status", "Sync")),
        transition_kind="validation-sprint",
    ),
    "work-items": ResourceConfig(
        key="work-items",
        title="Work Items",
        model=WorkItem,
        create_schema=WorkItemCreate,
        update_schema=WorkItemUpdate,
        fields=(
            FieldSpec("title", "Title", required=True),
            FieldSpec("description", "Description", kind="textarea", required=True, rows=4),
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", source="product-opportunities"),
            FieldSpec("validation_sprint_id", "Validation Sprint", kind="select", source="validation-sprints"),
            FieldSpec("agent_id", "Agent", kind="select", source="agents"),
            FieldSpec("owner_role", "Owner Role", required=True),
            FieldSpec("artifact_type", "Artifact Type", kind="select", options=enum_options(ArtifactType)),
            FieldSpec("priority", "Priority", kind="select", required=True, options=enum_options(WorkItemPriority)),
            FieldSpec("requires_founder_approval", "Requires Founder Approval", kind="checkbox"),
            FieldSpec("due_date", "Due Date", kind="date"),
            FieldSpec("blocked_reason", "Blocked Reason", kind="textarea", rows=3),
            FieldSpec("next_step", "Next Step", kind="textarea", rows=3),
        ),
        list_columns=(("title", "Title"), ("status", "Status"), ("priority", "Priority"), ("due_date", "Due")),
        allow_sync=False,
        transition_kind="work-item",
    ),
    "agent-runs": ResourceConfig(
        key="agent-runs",
        title="Agent Runs",
        model=AgentRun,
        create_schema=AgentRunCreate,
        update_schema=AgentRunUpdate,
        fields=(
            FieldSpec("agent_id", "Agent", kind="select", required=True, source="agents"),
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", source="product-opportunities"),
            FieldSpec("validation_sprint_id", "Validation Sprint", kind="select", source="validation-sprints"),
            FieldSpec("work_item_id", "Work Item", kind="select", source="work-items"),
            FieldSpec("artifact_type", "Artifact Type", kind="select", required=True, options=enum_options(ArtifactType)),
            FieldSpec("run_status", "Run Status", kind="select", required=True, options=enum_options(AgentRunStatus)),
            FieldSpec("summary", "Summary", kind="textarea", required=True, rows=3),
            FieldSpec("recommendation", "Recommendation", kind="textarea", rows=3),
            FieldSpec("output_markdown", "Output Markdown", kind="textarea", required=True, rows=12),
            FieldSpec("source_notes", "Source Notes", kind="textarea", rows=5),
            FieldSpec("reviewed_by", "Reviewed By"),
            FieldSpec("reviewed_at", "Reviewed At", kind="datetime-local"),
        ),
        list_columns=(("artifact_type", "Artifact"), ("run_status", "Status"), ("created_at", "Created"), ("sync_status", "Sync")),
    ),
    "market-decision-packs": ResourceConfig(
        key="market-decision-packs",
        title="Market Decision Packs",
        model=MarketDecisionPack,
        create_schema=MarketDecisionPackCreate,
        update_schema=MarketDecisionPackUpdate,
        fields=(
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", required=True, source="product-opportunities"),
            FieldSpec("validation_sprint_id", "Validation Sprint", kind="select", source="validation-sprints"),
            FieldSpec("recommended_market", "Recommended Market", kind="select", required=True, options=enum_options(Market)),
            FieldSpec("approved_market", "Approved Market", kind="select", options=enum_options(Market)),
            FieldSpec("status", "Status", kind="select", required=True, options=enum_options(MarketDecisionStatus)),
            FieldSpec("confidence_score", "Confidence Score", kind="number", step="0.01"),
            FieldSpec("south_africa_weighted_score", "South Africa Weighted Score", kind="number", step="0.01"),
            FieldSpec("united_states_weighted_score", "United States Weighted Score", kind="number", step="0.01"),
            FieldSpec("demand_quality_notes", "Demand Quality Notes", kind="textarea", required=True, rows=4),
            FieldSpec("competition_intensity_notes", "Competition Intensity Notes", kind="textarea", required=True, rows=4),
            FieldSpec("delivery_complexity_notes", "Delivery Complexity Notes", kind="textarea", required=True, rows=4),
            FieldSpec("payment_provider_notes", "Payment Provider Notes", kind="textarea", required=True, rows=4),
            FieldSpec("support_burden_notes", "Support Burden Notes", kind="textarea", required=True, rows=4),
            FieldSpec("margin_resilience_notes", "Margin Resilience Notes", kind="textarea", required=True, rows=4),
            FieldSpec("recommendation_summary", "Recommendation Summary", kind="textarea", required=True, rows=5),
            FieldSpec("founder_notes", "Founder Notes", kind="textarea", rows=4),
            FieldSpec("approved_at", "Approved At", kind="datetime-local"),
        ),
        list_columns=(("recommended_market", "Recommended"), ("status", "Status"), ("confidence_score", "Confidence"), ("sync_status", "Sync")),
    ),
    "launch-readiness-checklists": ResourceConfig(
        key="launch-readiness-checklists",
        title="Launch Readiness Checklists",
        model=LaunchReadinessChecklist,
        create_schema=LaunchReadinessChecklistCreate,
        update_schema=LaunchReadinessChecklistUpdate,
        fields=(
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", required=True, source="product-opportunities"),
            FieldSpec("validation_sprint_id", "Validation Sprint", kind="select", source="validation-sprints"),
            FieldSpec("market_decision_pack_id", "Market Decision Pack", kind="select", source="market-decision-packs"),
            FieldSpec("supplier_ready", "Supplier Ready", kind="checkbox"),
            FieldSpec("offer_ready", "Offer Ready", kind="checkbox"),
            FieldSpec("creative_ready", "Creative Ready", kind="checkbox"),
            FieldSpec("site_ready", "Site Ready", kind="checkbox"),
            FieldSpec("analytics_ready", "Analytics Ready", kind="checkbox"),
            FieldSpec("legal_ready", "Legal Ready", kind="checkbox"),
            FieldSpec("payment_ready", "Payment Ready", kind="checkbox"),
            FieldSpec("fulfillment_ready", "Fulfilment Ready", kind="checkbox"),
            FieldSpec("support_ready", "Support Ready", kind="checkbox"),
            FieldSpec("status", "Status", kind="select", required=True, options=enum_options(LaunchReadinessStatus)),
            FieldSpec("blocking_summary", "Blocking Summary", kind="textarea", rows=4),
            FieldSpec("next_step", "Next Step", kind="textarea", rows=4),
            FieldSpec("notes", "Notes", kind="textarea", rows=4),
        ),
        list_columns=(("status", "Status"), ("readiness_score_pct", "Readiness"), ("sync_status", "Sync"), ("updated_at", "Updated")),
    ),
    "storefront-briefs": ResourceConfig(
        key="storefront-briefs",
        title="Storefront Briefs",
        model=StorefrontBrief,
        create_schema=StorefrontBriefCreate,
        update_schema=StorefrontBriefUpdate,
        fields=(
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", required=True, source="product-opportunities"),
            FieldSpec("validation_sprint_id", "Validation Sprint", kind="select", source="validation-sprints"),
            FieldSpec("market_decision_pack_id", "Market Decision Pack", kind="select", required=True, source="market-decision-packs"),
            FieldSpec("chosen_market", "Chosen Market", kind="select", required=True, options=enum_options(Market)),
            FieldSpec("storefront_name", "Storefront Name", required=True),
            FieldSpec("domain_plan", "Domain Plan"),
            FieldSpec("target_customer", "Target Customer", kind="textarea", required=True, rows=3),
            FieldSpec("primary_problem", "Primary Problem", kind="textarea", required=True, rows=3),
            FieldSpec("primary_offer", "Primary Offer", kind="textarea", required=True, rows=3),
            FieldSpec("pricing_summary", "Pricing Summary", kind="textarea", required=True, rows=3),
            FieldSpec("headline_direction", "Headline Direction", kind="textarea", required=True, rows=3),
            FieldSpec("page_strategy", "Page Strategy", kind="textarea", required=True, rows=4),
            FieldSpec("content_funnel", "Content Funnel", kind="textarea", required=True, rows=4),
            FieldSpec("support_contact", "Support Contact"),
            FieldSpec("status", "Status", kind="select", required=True, options=enum_options(StorefrontBriefStatus)),
            FieldSpec("handoff_notes", "Handoff Notes", kind="textarea", rows=4),
            FieldSpec("ready_for_build_at", "Ready For Build At", kind="datetime-local"),
        ),
        list_columns=(("storefront_name", "Storefront"), ("chosen_market", "Market"), ("status", "Status"), ("sync_status", "Sync")),
    ),
    "site-build-specs": ResourceConfig(
        key="site-build-specs",
        title="Site Build Specs",
        model=SiteBuildSpec,
        create_schema=SiteBuildSpecCreate,
        update_schema=SiteBuildSpecUpdate,
        fields=(
            FieldSpec("product_opportunity_id", "Product Opportunity", kind="select", required=True, source="product-opportunities"),
            FieldSpec("validation_sprint_id", "Validation Sprint", kind="select", source="validation-sprints"),
            FieldSpec("storefront_brief_id", "Storefront Brief", kind="select", required=True, source="storefront-briefs"),
            FieldSpec("launch_readiness_checklist_id", "Launch Readiness Checklist", kind="select", source="launch-readiness-checklists"),
            FieldSpec("build_name", "Build Name", required=True),
            FieldSpec("theme_direction", "Theme Direction", kind="textarea", required=True, rows=3),
            FieldSpec("page_inventory", "Page Inventory", kind="textarea", required=True, rows=5),
            FieldSpec("copy_inputs", "Copy Inputs", kind="textarea", required=True, rows=5),
            FieldSpec("media_inputs", "Media Inputs", kind="textarea", required=True, rows=5),
            FieldSpec("analytics_requirements", "Analytics Requirements", kind="textarea", required=True, rows=5),
            FieldSpec("policy_requirements", "Policy Requirements", kind="textarea", required=True, rows=4),
            FieldSpec("checkout_requirements", "Checkout Requirements", kind="textarea", required=True, rows=4),
            FieldSpec("fulfillment_requirements", "Fulfilment Requirements", kind="textarea", required=True, rows=4),
            FieldSpec("status", "Status", kind="select", required=True, options=enum_options(SiteBuildSpecStatus)),
            FieldSpec("build_notes", "Build Notes", kind="textarea", rows=4),
        ),
        list_columns=(("build_name", "Build"), ("status", "Status"), ("sync_status", "Sync"), ("updated_at", "Updated")),
    ),
}


def build_web_router(templates: Jinja2Templates, settings: Settings) -> APIRouter:
    router = APIRouter()
    templates.env.filters["display_value"] = display_value
    templates.env.globals["display_value"] = display_value
    templates.env.globals["field_value"] = field_value
    templates.env.globals["transition_actions"] = transition_actions

    def get_options(session: Session, source: str) -> list[tuple[str, str]]:
        if source == "product-opportunities":
            return [(str(item.id), item.name) for item in session.exec(select(ProductOpportunity).order_by(ProductOpportunity.name)).all()]
        if source == "decisions":
            return [(str(item.id), item.title) for item in session.exec(select(Decision).order_by(Decision.title)).all()]
        if source == "experiments":
            return [(str(item.id), item.channel) for item in session.exec(select(Experiment).order_by(Experiment.created_at.desc())).all()]
        if source == "agents":
            return [(str(item.id), item.name) for item in session.exec(select(Agent).order_by(Agent.name)).all()]
        if source == "validation-sprints":
            return [(str(item.id), item.sprint_name) for item in session.exec(select(ValidationSprint).order_by(ValidationSprint.created_at.desc())).all()]
        if source == "work-items":
            return [(str(item.id), item.title) for item in session.exec(select(WorkItem).order_by(WorkItem.created_at.desc())).all()]
        if source == "market-decision-packs":
            records = session.exec(select(MarketDecisionPack).order_by(MarketDecisionPack.created_at.desc())).all()
            return [(str(item.id), f"Pack #{item.id} - {item.recommended_market.value.replace('_', ' ')}") for item in records]
        if source == "launch-readiness-checklists":
            records = session.exec(select(LaunchReadinessChecklist).order_by(LaunchReadinessChecklist.created_at.desc())).all()
            return [(str(item.id), f"Checklist #{item.id} - {item.status.value.replace('_', ' ')}") for item in records]
        if source == "storefront-briefs":
            records = session.exec(select(StorefrontBrief).order_by(StorefrontBrief.created_at.desc())).all()
            return [(str(item.id), item.storefront_name) for item in records]
        if source == "site-build-specs":
            records = session.exec(select(SiteBuildSpec).order_by(SiteBuildSpec.created_at.desc())).all()
            return [(str(item.id), item.build_name) for item in records]
        return []

    def get_resource(resource_key: str) -> ResourceConfig:
        resource = RESOURCE_CONFIGS.get(resource_key)
        if not resource:
            raise HTTPException(status_code=404, detail="Unknown resource.")
        return resource

    def get_items(session: Session, resource: ResourceConfig):
        model = resource.model
        if model is ProductOpportunity:
            return session.exec(select(model).order_by(model.score.desc(), model.created_at.desc())).all()
        if model is FinanceSnapshot:
            return session.exec(select(model).order_by(model.recorded_on.desc())).all()
        if model is WorkItem:
            items = session.exec(select(model).order_by(model.created_at.desc())).all()
            priority_rank = {WorkItemPriority.HIGH: 0, WorkItemPriority.MEDIUM: 1, WorkItemPriority.LOW: 2}
            items.sort(key=lambda item: (priority_rank[item.priority], item.due_date or date.max, item.created_at))
            return items
        if hasattr(model, "created_at"):
            return session.exec(select(model).order_by(model.created_at.desc())).all()
        return session.exec(select(model)).all()

    def options_map(session: Session, resource: ResourceConfig) -> dict[str, list[tuple[str, str]]]:
        data: dict[str, list[tuple[str, str]]] = {}
        for field in resource.fields:
            if field.source:
                data[field.name] = get_options(session, field.source)
        return data

    async def parse_payload(request: Request, resource: ResourceConfig, schema_cls, *, clear_blank: bool) -> Any:
        form = await request.form()
        payload: dict[str, Any] = {}
        for field in resource.fields:
            if field.kind == "checkbox":
                payload[field.name] = field.name in form
                continue
            value = form.get(field.name)
            if value in ("", None):
                if clear_blank:
                    payload[field.name] = None
                continue
            payload[field.name] = value
        return schema_cls.model_validate(payload)

    def render_resource_page(
        request: Request,
        session: Session,
        resource: ResourceConfig,
        *,
        record=None,
        error: str | None = None,
    ):
        template_name = "resource_detail.html" if record else "resource_list.html"
        return templates.TemplateResponse(
            request,
            template_name,
            {
                "request": request,
                "settings": settings,
                "resource": resource,
                "items": get_items(session, resource),
                "record": record,
                "error": error,
                "options_map": options_map(session, resource),
            },
        )

    @router.get("/dashboard", response_class=HTMLResponse)
    def dashboard(request: Request, session: Session = Depends(get_session)):
        summary = build_control_tower_snapshot(session)
        return templates.TemplateResponse(
            request,
            "dashboard.html",
            {
                "request": request,
                "summary": summary,
                "settings": settings,
            },
        )

    @router.get("/pipeline", response_class=HTMLResponse)
    def validation_pipeline(request: Request, session: Session = Depends(get_session)):
        pipeline = build_validation_pipeline_snapshot(session)
        return templates.TemplateResponse(
            request,
            "pipeline.html",
            {
                "request": request,
                "pipeline": pipeline,
                "settings": settings,
            },
        )

    @router.get("/market-decision", response_class=HTMLResponse)
    def market_decision(request: Request, session: Session = Depends(get_session)):
        summary = build_market_decision_summary(session)
        return templates.TemplateResponse(
            request,
            "market_decision.html",
            {
                "request": request,
                "market_summary": summary,
                "settings": settings,
            },
        )

    @router.get("/sprint-command", response_class=HTMLResponse)
    def sprint_command(request: Request, session: Session = Depends(get_session)):
        snapshot = build_sprint_command_snapshot(session)
        return templates.TemplateResponse(
            request,
            "sprint_command.html",
            {
                "request": request,
                "snapshot": snapshot,
                "settings": settings,
            },
        )

    @router.get("/launch-readiness", response_class=HTMLResponse)
    def launch_readiness(request: Request, session: Session = Depends(get_session)):
        summary = build_launch_readiness_summary(session)
        return templates.TemplateResponse(
            request,
            "launch_readiness.html",
            {
                "request": request,
                "launch_summary": summary,
                "settings": settings,
            },
        )

    @router.get("/weekly-review", response_class=HTMLResponse)
    def weekly_review(request: Request, session: Session = Depends(get_session)):
        summary = build_control_tower_snapshot(session)
        return templates.TemplateResponse(
            request,
            "weekly_review.html",
            {
                "request": request,
                "summary": summary,
                "settings": settings,
                "message": request.query_params.get("message"),
            },
        )

    @router.post("/weekly-review/sync")
    def sync_weekly_review(
        session: Session = Depends(get_session),
        sync_service: GitHubSyncService = Depends(get_sync_service),
    ):
        try:
            outcome = sync_service.sync_weekly_review(session)
            message = outcome.message
        except Exception as exc:
            message = str(exc)
        return RedirectResponse(url=f"/weekly-review?message={quote(message)}", status_code=status.HTTP_303_SEE_OTHER)

    @router.get("/records/{resource_key}", response_class=HTMLResponse)
    def list_resource(resource_key: str, request: Request, session: Session = Depends(get_session)):
        resource = get_resource(resource_key)
        return render_resource_page(request, session, resource)

    @router.post("/records/{resource_key}")
    async def create_resource(
        resource_key: str,
        request: Request,
        session: Session = Depends(get_session),
        sync_service: GitHubSyncService = Depends(get_sync_service),
    ):
        resource = get_resource(resource_key)
        try:
            payload = await parse_payload(request, resource, resource.create_schema, clear_blank=False)
            record = resource.model.model_validate(payload)
            if resource.model is ValidationSprint:
                record, _ = persist_validation_sprint(session, record, sync_service)
            elif resource.allow_sync:
                record, _ = persist_and_maybe_sync(session, record, sync_service)
            else:
                record = persist_record(session, record)
            return RedirectResponse(url=f"/records/{resource.key}/{record.id}", status_code=status.HTTP_303_SEE_OTHER)
        except ValidationError as exc:
            return render_resource_page(request, session, resource, error=str(exc))

    @router.get("/records/{resource_key}/{record_id}", response_class=HTMLResponse)
    def view_resource(resource_key: str, record_id: int, request: Request, session: Session = Depends(get_session)):
        resource = get_resource(resource_key)
        record = get_record_or_404(session, resource.model, record_id)
        return render_resource_page(request, session, resource, record=record, error=request.query_params.get("message"))

    @router.post("/records/{resource_key}/{record_id}")
    async def update_resource(
        resource_key: str,
        record_id: int,
        request: Request,
        session: Session = Depends(get_session),
        sync_service: GitHubSyncService = Depends(get_sync_service),
    ):
        resource = get_resource(resource_key)
        record = get_record_or_404(session, resource.model, record_id)
        try:
            payload = await parse_payload(request, resource, resource.update_schema, clear_blank=True)
            apply_partial_update(record, payload)
            if resource.allow_sync:
                persist_and_maybe_sync(session, record, sync_service)
            else:
                persist_record(session, record)
            return RedirectResponse(url=f"/records/{resource.key}/{record.id}", status_code=status.HTTP_303_SEE_OTHER)
        except ValidationError as exc:
            return render_resource_page(request, session, resource, record=record, error=str(exc))

    @router.post("/records/{resource_key}/{record_id}/sync")
    def resync_resource(
        resource_key: str,
        record_id: int,
        session: Session = Depends(get_session),
        sync_service: GitHubSyncService = Depends(get_sync_service),
    ):
        resource = get_resource(resource_key)
        record = get_record_or_404(session, resource.model, record_id)
        try:
            outcome = manual_sync(session, record, sync_service)
            message = outcome.message
        except Exception as exc:
            message = str(exc)
        return RedirectResponse(
            url=f"/records/{resource.key}/{record.id}?message={quote(message)}",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    @router.post("/records/{resource_key}/{record_id}/transition")
    async def transition_resource(
        resource_key: str,
        record_id: int,
        request: Request,
        session: Session = Depends(get_session),
        sync_service: GitHubSyncService = Depends(get_sync_service),
    ):
        resource = get_resource(resource_key)
        record = get_record_or_404(session, resource.model, record_id)
        form = await request.form()
        target = form.get("target")
        notes = form.get("notes")
        if not resource.transition_kind or not target:
            return RedirectResponse(
                url=f"/records/{resource.key}/{record.id}?message={quote('No transition available.')}",
                status_code=status.HTTP_303_SEE_OTHER,
            )
        try:
            if resource.transition_kind == "opportunity":
                transition_product_opportunity(record, OpportunityTransition(status=target).status)
                persist_and_maybe_sync(session, record, sync_service)
            elif resource.transition_kind == "experiment":
                transition_experiment(record, ExperimentTransition(status=target).status)
                persist_and_maybe_sync(session, record, sync_service)
            elif resource.transition_kind == "approval-gate":
                payload = ApprovalGateTransition(gate_status=target, notes=notes)
                transition_approval_gate(record, payload.gate_status, payload.notes)
                persist_and_maybe_sync(session, record, sync_service)
            elif resource.transition_kind == "validation-sprint":
                transition_validation_sprint(session, record, ValidationSprintTransition(status=target).status)
                persist_and_maybe_sync(session, record, sync_service)
            elif resource.transition_kind == "work-item":
                payload = WorkItemTransition(status=target, blocked_reason=notes)
                transition_work_item(record, payload.status, payload.blocked_reason)
                persist_record(session, record)
        except Exception as exc:
            return RedirectResponse(
                url=f"/records/{resource.key}/{record.id}?message={quote(str(exc))}",
                status_code=status.HTTP_303_SEE_OTHER,
            )
        return RedirectResponse(url=f"/records/{resource.key}/{record.id}", status_code=status.HTTP_303_SEE_OTHER)

    return router


def transition_actions(resource: ResourceConfig, record) -> list[dict[str, str]]:
    if not resource.transition_kind or not record:
        return []
    if resource.transition_kind == "opportunity":
        options = OPPORTUNITY_TRANSITIONS.get(record.status, set())
    elif resource.transition_kind == "experiment":
        options = EXPERIMENT_TRANSITIONS.get(record.status, set())
    elif resource.transition_kind == "approval-gate":
        options = APPROVAL_GATE_TRANSITIONS.get(record.gate_status, set())
    elif resource.transition_kind == "validation-sprint":
        options = VALIDATION_SPRINT_TRANSITIONS.get(record.status, set())
    else:
        options = WORK_ITEM_TRANSITIONS.get(record.status, set())
    return [{"value": option.value, "label": option.value.replace("_", " ").title()} for option in options]


def field_value(record, field: FieldSpec):
    if record is None:
        return False if field.kind == "checkbox" else ""
    value = getattr(record, field.name, None)
    if value is None:
        return False if field.kind == "checkbox" else ""
    if field.kind == "checkbox":
        return bool(value)
    if hasattr(value, "value"):
        return value.value
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%dT%H:%M")
    if isinstance(value, date):
        return value.isoformat()
    return value


def display_value(value):
    if value is None or value == "":
        return "-"
    if hasattr(value, "value"):
        return value.value.replace("_", " ")
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return f"{value:.1f}" if value % 1 else f"{value:.0f}"
    return value
