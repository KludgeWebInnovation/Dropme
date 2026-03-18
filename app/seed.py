from datetime import date, timedelta

from sqlmodel import Session, select

from app.models import (
    Agent,
    AgentStatus,
    ApprovalGate,
    Decision,
    Experiment,
    ExperimentStatus,
    FinanceSnapshot,
    GateStatus,
    Market,
    MarketStudy,
    MarketStudyStatus,
    OpportunityStatus,
    ProductOpportunity,
    RiskLevel,
    Supplier,
    SupplierStatus,
    Workflow,
    WorkflowStatus,
)


def seed_reference_data(session: Session) -> None:
    existing = session.exec(select(ProductOpportunity)).first()
    if existing:
        return

    opportunity = ProductOpportunity(
        name="Reusable Pet Hair Remover Roller",
        category="home_and_pet",
        brand_angle="faceless utility brand for tidy pet homes",
        target_market=Market.DUAL_TRACK,
        problem_statement="Pet owners need a low-mess way to remove hair from sofas, bedding, and car seats.",
        selling_price_target_zar=349.0,
        landed_cost_estimate_zar=108.0,
        gross_margin_estimate_pct=69.1,
        score=84.0,
        status=OpportunityStatus.GATE_REVIEW,
        risk_level=RiskLevel.LOW,
        notes="Fits the low-risk physical-product filter and supports before/after content without founder-led video.",
    )
    session.add(opportunity)
    session.commit()
    session.refresh(opportunity)

    session.add(
        MarketStudy(
            product_opportunity_id=opportunity.id,
            market=Market.SOUTH_AFRICA,
            demand_signal_summary="Solid local pet-owner demand and room for a cleaner utility-first offer than generic listings.",
            competition_summary="Marketplace competition is present but weak on differentiated branding and bundled positioning.",
            logistics_summary="Low breakage risk, small parcel profile, and straightforward local fulfillment fit.",
            regulatory_summary="No obvious regulatory red flags for a standard cleaning accessory.",
            recommendation="Keep South Africa in the final comparison set and test pricing tolerance with organic content first.",
            confidence_score=0.72,
            status=MarketStudyStatus.COMPLETED,
        )
    )
    session.add(
        MarketStudy(
            product_opportunity_id=opportunity.id,
            market=Market.UNITED_STATES,
            demand_signal_summary="Large addressable market with proven creative patterns, but heavier competition pressure.",
            competition_summary="Stronger competition than South Africa, which raises the creative and offer-quality bar.",
            logistics_summary="Broader supplier and fulfillment choices, but more complexity if handling returns and service.",
            regulatory_summary="Low regulatory friction for the category.",
            recommendation="Keep the US as a benchmark market and use it to calibrate pricing, hooks, and quality expectations.",
            confidence_score=0.78,
            status=MarketStudyStatus.COMPLETED,
        )
    )

    session.add(
        Supplier(
            product_opportunity_id=opportunity.id,
            name="Yiwu CleanHome Tools Co.",
            country="China",
            contact_name="Lin Zhao",
            contact_email="lin.zhao@example.com",
            moq_units=20,
            sample_cost_zar=130.0,
            unit_cost_zar=58.0,
            lead_time_days=12,
            trade_assurance=True,
            reliability_score=0.74,
            shipping_notes="Lightweight item suitable for low-cost packet shipping and local handoff.",
            notes="Acceptable economics for sample stage. Need sample QA before approval.",
            status=SupplierStatus.SAMPLED,
        )
    )

    session.add(
        Experiment(
            product_opportunity_id=opportunity.id,
            market=Market.SOUTH_AFRICA,
            channel="organic_short_form_plus_micro_paid_test",
            hypothesis="Before-and-after faceless clips plus problem-solution copy can validate click and add-to-cart intent inside a capped budget.",
            budget_allocated_zar=450.0,
            spend_to_date_zar=0.0,
            revenue_to_date_zar=0.0,
            learnings="Pending launch after supplier sample review.",
            status=ExperimentStatus.PLANNED,
        )
    )

    session.add(
        FinanceSnapshot(
            recorded_on=date.today(),
            cash_on_hand_zar=12000.0,
            monthly_budget_cap_zar=4000.0,
            ad_spend_zar=650.0,
            software_spend_zar=150.0,
            sample_spend_zar=480.0,
            revenue_zar=0.0,
            cogs_zar=0.0,
            gross_profit_zar=0.0,
            net_profit_zar=-1280.0,
            notes="Spend remains within founder constraints while the first product system is under validation.",
        )
    )

    decision = Decision(
        title="Stay dual-track on South Africa and the United States until first paid validation",
        decision_type="market_selection",
        rationale="The phase-one goal is to prove one profitable product system, and dual-track research reduces premature market lock-in.",
        impact_level="high",
        owner_role="founder",
        implementation_notes="Revisit after the first paid test reaches enough signal on CPA, add-to-cart rate, and support load.",
        product_opportunity_id=opportunity.id,
    )
    session.add(decision)
    session.commit()
    session.refresh(decision)

    session.add(
        ApprovalGate(
            product_opportunity_id=opportunity.id,
            gate_name="Sample quality approval",
            owner_role="founder",
            criteria_summary="Approve only if the sample works cleanly on upholstery, looks giftable enough for a niche brand, and supports 65 percent plus gross margin.",
            gate_status=GateStatus.PENDING,
            due_date=date.today() + timedelta(days=7),
            notes="No experiment spend until the sample clears quality review.",
            decision_id=decision.id,
        )
    )
    session.add(
        ApprovalGate(
            product_opportunity_id=opportunity.id,
            gate_name="Paid test release",
            owner_role="founder",
            criteria_summary="Release only after a passing sample review, an offer angle, and three faceless creatives are ready.",
            gate_status=GateStatus.BLOCKED,
            due_date=date.today() + timedelta(days=10),
            notes="Keep the first budget tightly capped.",
            decision_id=decision.id,
        )
    )

    research_agent = Agent(
        name="Market Research Agent",
        role="compare South Africa and US demand, competition, logistics, and risk",
        prompt_path="ops/agent-prompts/market-research-agent.md",
        cadence="on_new_opportunity",
        output_location="ops/market-studies/",
        current_focus="Maintain a tight shortlist of low-risk products with clear utility and organic content potential.",
        status=AgentStatus.ACTIVE,
    )
    operator_agent = Agent(
        name="Weekly Control Tower Agent",
        role="prepare the founder operating review and surface blockers",
        prompt_path="ops/agent-prompts/weekly-control-tower-agent.md",
        cadence="weekly",
        output_location="ops/reporting/",
        current_focus="Summarise budget burn, open gates, experiments, and next founder decisions.",
        status=AgentStatus.ACTIVE,
    )
    session.add(research_agent)
    session.add(operator_agent)
    session.commit()
    session.refresh(research_agent)
    session.refresh(operator_agent)

    session.add(
        Workflow(
            name="Opportunity Intake",
            purpose="Move raw ideas into structured product opportunities with a scorecard and a research brief.",
            cadence="when_new_product_idea_appears",
            tool_stack="GitHub issues, ChatGPT Plus, Codex, FastAPI dashboard",
            owner_role="founder",
            definition_path="ops/workflows/opportunity-intake.md",
            automation_hint="Use the market research agent when an idea meets the low-risk physical-product filter.",
            status=WorkflowStatus.ACTIVE,
            agent_id=research_agent.id,
        )
    )
    session.add(
        Workflow(
            name="Weekly Control Tower Review",
            purpose="Keep the founder focused on the smallest number of high-leverage decisions each week.",
            cadence="weekly",
            tool_stack="GitHub, FastAPI dashboard, ChatGPT Plus, Codex",
            owner_role="founder",
            definition_path="ops/workflows/weekly-control-tower.md",
            automation_hint="Generate a review draft before the founder's weekly session.",
            status=WorkflowStatus.ACTIVE,
            agent_id=operator_agent.id,
        )
    )
    session.add(
        Workflow(
            name="Approval Gate Review",
            purpose="Prevent scaling before economics and operational quality are healthy.",
            cadence="before_any_budget_release",
            tool_stack="GitHub issue templates, decision logs, SQL dashboard",
            owner_role="founder",
            definition_path="ops/workflows/approval-gates.md",
            automation_hint="Treat every gate as a stop/go decision with written evidence.",
            status=WorkflowStatus.ACTIVE,
            agent_id=operator_agent.id,
        )
    )

    session.commit()

