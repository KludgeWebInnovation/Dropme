from datetime import date, timedelta

from sqlmodel import Session, select

from app.models import (
    Agent,
    AgentRun,
    AgentRunStatus,
    AgentStatus,
    ApprovalGate,
    ArtifactType,
    Decision,
    Experiment,
    ExperimentStatus,
    FinanceSnapshot,
    GateStatus,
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
    WorkItemStatus,
    Workflow,
    WorkflowStatus,
)
from app.services import ensure_default_work_items


def get_or_create(session: Session, model, defaults: dict | None = None, **filters):
    instance = session.exec(select(model).filter_by(**filters)).first()
    if instance:
        return instance, False
    payload = {**filters, **(defaults or {})}
    instance = model(**payload)
    session.add(instance)
    session.commit()
    session.refresh(instance)
    return instance, True


def seed_reference_data(session: Session) -> None:
    primary_opportunity, _ = get_or_create(
        session,
        ProductOpportunity,
        name="Reusable Pet Hair Remover Roller",
        defaults={
            "category": "home_and_pet",
            "brand_angle": "faceless utility brand for tidy pet homes",
            "target_market": Market.DUAL_TRACK,
            "product_type": "physical",
            "problem_statement": "Pet owners need a low-mess way to remove hair from sofas, bedding, and car seats.",
            "selling_price_target_zar": 349.0,
            "landed_cost_estimate_zar": 108.0,
            "gross_margin_estimate_pct": 69.1,
            "score": 84.0,
            "status": OpportunityStatus.GATE_REVIEW,
            "risk_level": RiskLevel.LOW,
            "notes": "Fits the low-risk physical-product filter and supports before/after content without founder-led video.",
        },
    )
    get_or_create(
        session,
        ProductOpportunity,
        name="Magnetic Cable Holder Clips",
        defaults={
            "category": "desk_utility",
            "brand_angle": "quiet desk-reset utility brand",
            "target_market": Market.DUAL_TRACK,
            "product_type": "physical",
            "problem_statement": "Desk workers want cables to stay anchored without a messy setup.",
            "selling_price_target_zar": 199.0,
            "landed_cost_estimate_zar": 52.0,
            "gross_margin_estimate_pct": 73.8,
            "score": 78.0,
            "status": OpportunityStatus.RESEARCHING,
            "risk_level": RiskLevel.LOW,
            "notes": "Strong faceless demonstration potential and simple packaging profile.",
        },
    )
    get_or_create(
        session,
        ProductOpportunity,
        name="Silicone Sink Splash Guard",
        defaults={
            "category": "home_utility",
            "brand_angle": "small-home utility brand for clean counters",
            "target_market": Market.DUAL_TRACK,
            "product_type": "physical",
            "problem_statement": "Homeowners want a simple fix for water pooling behind the kitchen sink.",
            "selling_price_target_zar": 239.0,
            "landed_cost_estimate_zar": 66.0,
            "gross_margin_estimate_pct": 72.4,
            "score": 74.0,
            "status": OpportunityStatus.BACKLOG,
            "risk_level": RiskLevel.LOW,
            "notes": "Low breakage risk, but needs stronger proof that the offer is differentiated enough.",
        },
    )

    get_or_create(
        session,
        MarketStudy,
        product_opportunity_id=primary_opportunity.id,
        market=Market.SOUTH_AFRICA,
        defaults={
            "demand_signal_summary": "Solid local pet-owner demand and room for a cleaner utility-first offer than generic listings.",
            "competition_summary": "Marketplace competition is present but weak on differentiated branding and bundled positioning.",
            "logistics_summary": "Low breakage risk, small parcel profile, and straightforward local fulfillment fit.",
            "regulatory_summary": "No obvious regulatory red flags for a standard cleaning accessory.",
            "recommendation": "Keep South Africa in the final comparison set and test pricing tolerance with organic content first.",
            "confidence_score": 0.72,
            "status": MarketStudyStatus.COMPLETED,
        },
    )
    get_or_create(
        session,
        MarketStudy,
        product_opportunity_id=primary_opportunity.id,
        market=Market.UNITED_STATES,
        defaults={
            "demand_signal_summary": "Large addressable market with proven creative patterns, but heavier competition pressure.",
            "competition_summary": "Stronger competition than South Africa, which raises the creative and offer-quality bar.",
            "logistics_summary": "Broader supplier and fulfillment choices, but more complexity if handling returns and service.",
            "regulatory_summary": "Low regulatory friction for the category.",
            "recommendation": "Keep the US as a benchmark market and use it to calibrate pricing, hooks, and quality expectations.",
            "confidence_score": 0.78,
            "status": MarketStudyStatus.COMPLETED,
        },
    )

    get_or_create(
        session,
        Supplier,
        product_opportunity_id=primary_opportunity.id,
        name="Yiwu CleanHome Tools Co.",
        defaults={
            "country": "China",
            "contact_name": "Lin Zhao",
            "contact_email": "lin.zhao@example.com",
            "moq_units": 20,
            "sample_cost_zar": 130.0,
            "unit_cost_zar": 58.0,
            "lead_time_days": 12,
            "trade_assurance": True,
            "reliability_score": 0.74,
            "shipping_notes": "Lightweight item suitable for low-cost packet shipping and local handoff.",
            "notes": "Acceptable economics for sample stage. Need sample QA before approval.",
            "status": SupplierStatus.SAMPLED,
        },
    )

    experiment, _ = get_or_create(
        session,
        Experiment,
        product_opportunity_id=primary_opportunity.id,
        channel="store_plus_organic",
        defaults={
            "market": Market.SOUTH_AFRICA,
            "hypothesis": "Before-and-after faceless clips plus problem-solution copy can validate click and add-to-cart intent inside a capped budget.",
            "budget_allocated_zar": 450.0,
            "spend_to_date_zar": 0.0,
            "revenue_to_date_zar": 0.0,
            "learnings": "Pending launch after supplier sample review.",
            "status": ExperimentStatus.PLANNED,
        },
    )

    if not session.exec(select(FinanceSnapshot)).first():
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
        session.commit()

    decision, _ = get_or_create(
        session,
        Decision,
        title="Stay dual-track on South Africa and the United States until first paid validation",
        defaults={
            "decision_type": "market_selection",
            "rationale": "The phase-one goal is to prove one profitable product system, and dual-track research reduces premature market lock-in.",
            "impact_level": "high",
            "owner_role": "founder",
            "implementation_notes": "Revisit after the first paid test reaches enough signal on CPA, add-to-cart rate, and support load.",
            "product_opportunity_id": primary_opportunity.id,
        },
    )

    get_or_create(
        session,
        ApprovalGate,
        product_opportunity_id=primary_opportunity.id,
        gate_name="Sample quality approval",
        defaults={
            "owner_role": "founder",
            "criteria_summary": "Approve only if the sample works cleanly on upholstery, looks giftable enough for a niche brand, and supports 65 percent plus gross margin.",
            "gate_status": GateStatus.PENDING,
            "due_date": date.today() + timedelta(days=7),
            "notes": "No experiment spend until the sample clears quality review.",
            "decision_id": decision.id,
        },
    )
    get_or_create(
        session,
        ApprovalGate,
        product_opportunity_id=primary_opportunity.id,
        gate_name="Paid test release",
        defaults={
            "owner_role": "founder",
            "criteria_summary": "Release only after a passing sample review, an offer angle, and three faceless creatives are ready.",
            "gate_status": GateStatus.BLOCKED,
            "due_date": date.today() + timedelta(days=10),
            "notes": "Keep the first budget tightly capped.",
            "decision_id": decision.id,
        },
    )

    agent_specs = (
        {
            "name": "Market Research Agent",
            "role": "compare South Africa and US demand, competition, logistics, and risk",
            "prompt_path": "ops/agent-prompts/market-research-agent.md",
            "cadence": "on_new_opportunity",
            "output_location": "ops/market-studies/",
            "current_focus": "Maintain a tight shortlist of low-risk products with clear utility and organic content potential.",
        },
        {
            "name": "Product Triage Agent",
            "role": "score raw opportunities, reject weak candidates, and recommend one primary product with one backup",
            "prompt_path": "ops/agent-prompts/product-triage-agent.md",
            "cadence": "after_research_sweep",
            "output_location": "ops/scorecards/",
            "current_focus": "Use the opportunity scorecard to reduce the queue to products that deserve founder attention.",
        },
        {
            "name": "Supplier & Unit Economics Agent",
            "role": "validate suppliers, landed cost, delivery promise, and contribution economics",
            "prompt_path": "ops/agent-prompts/supplier-unit-economics-agent.md",
            "cadence": "before_any_budget_release",
            "output_location": "ops/supplier-reviews/",
            "current_focus": "Kill weak products early when economics or supplier reliability are not good enough.",
        },
        {
            "name": "Offer & Positioning Agent",
            "role": "define the offer angle, pricing, bundle logic, objections, and landing-page direction",
            "prompt_path": "ops/agent-prompts/offer-positioning-agent.md",
            "cadence": "after_supplier_green_light",
            "output_location": "ops/templates/",
            "current_focus": "Push every product toward one clear pain point and one obvious proof mechanism.",
        },
        {
            "name": "Creative Brief Agent",
            "role": "produce faceless content hooks, scripts, and creative variants for the sprint",
            "prompt_path": "ops/agent-prompts/creative-brief-agent.md",
            "cadence": "before_launch_prep",
            "output_location": "ops/templates/",
            "current_focus": "Generate content the founder can publish quickly without on-camera dependence.",
        },
        {
            "name": "Weekly Control Tower Agent",
            "role": "prepare the founder operating review and surface blockers",
            "prompt_path": "ops/agent-prompts/weekly-control-tower-agent.md",
            "cadence": "weekly",
            "output_location": "ops/reporting/",
            "current_focus": "Summarise budget burn, open gates, sprints, work items, and next founder decisions.",
        },
    )
    agents: dict[str, Agent] = {}
    for spec in agent_specs:
        agent, _ = get_or_create(
            session,
            Agent,
            name=spec["name"],
            defaults={
                "role": spec["role"],
                "prompt_path": spec["prompt_path"],
                "cadence": spec["cadence"],
                "output_location": spec["output_location"],
                "current_focus": spec["current_focus"],
                "status": AgentStatus.ACTIVE,
            },
        )
        agents[agent.name] = agent

    workflow_specs = (
        (
            "Opportunity Intake",
            "Move raw ideas into structured product opportunities with a scorecard and a research brief.",
            "when_new_product_idea_appears",
            "GitHub issues, ChatGPT Plus, Codex, FastAPI dashboard",
            "founder",
            "ops/workflows/opportunity-intake.md",
            "Use the market research agent when an idea meets the low-risk physical-product filter.",
            "Market Research Agent",
        ),
        (
            "Product Triage",
            "Reduce the research queue to one primary product and one backup before spend is released.",
            "after_research_sweep",
            "GitHub issues, scorecards, FastAPI dashboard",
            "founder",
            "ops/workflows/product-triage.md",
            "Require explicit reject reasons for products that do not make the shortlist.",
            "Product Triage Agent",
        ),
        (
            "Supplier & Unit Economics Review",
            "Validate supplier quality, landed cost, and contribution margin before launch prep starts.",
            "before_any_budget_release",
            "Supplier reviews, SQL dashboard, GitHub markdown artifacts",
            "founder",
            "ops/workflows/supplier-unit-economics.md",
            "Treat this as the main kill-point for weak products.",
            "Supplier & Unit Economics Agent",
        ),
        (
            "Offer & Creative Development",
            "Turn a validated product into an offer brief, a creative brief, and a clear launch angle.",
            "after_supplier_green_light",
            "GitHub markdown briefs, FastAPI dashboard, ChatGPT Plus, Codex",
            "founder",
            "ops/workflows/offer-and-creative.md",
            "Keep the offer and creative work inside a single 14-day validation sprint.",
            "Offer & Positioning Agent",
        ),
        (
            "Weekly Control Tower Review",
            "Keep the founder focused on the smallest number of high-leverage decisions each week.",
            "weekly",
            "GitHub, FastAPI dashboard, ChatGPT Plus, Codex",
            "founder",
            "ops/workflows/weekly-control-tower.md",
            "Generate a review draft before the founder's weekly session.",
            "Weekly Control Tower Agent",
        ),
        (
            "Approval Gate Review",
            "Prevent scaling before economics and operational quality are healthy.",
            "before_any_budget_release",
            "GitHub issue templates, decision logs, SQL dashboard",
            "founder",
            "ops/workflows/approval-gates.md",
            "Treat every gate as a stop-go decision with written evidence.",
            "Weekly Control Tower Agent",
        ),
        (
            "Validation Sprint Loop",
            "Run one product through a 14-day store plus organic sprint and close the week with a kill, iterate, or continue decision.",
            "weekly",
            "FastAPI dashboard, GitHub markdown artifacts, ChatGPT Plus, Codex",
            "founder",
            "ops/workflows/validation-sprint-loop.md",
            "One active sprint at a time until the system proves repeatable economics.",
            "Weekly Control Tower Agent",
        ),
        (
            "Market Decision Review",
            "Force the agent evidence into one launch-market recommendation before storefront work starts.",
            "after_offer_and_supplier_review",
            "FastAPI cockpit, GitHub markdown artifacts, ChatGPT Plus, Codex",
            "founder",
            "ops/workflows/market-decision-review.md",
            "No public site work starts until the founder approves one market.",
            "Weekly Control Tower Agent",
        ),
        (
            "Storefront Handoff",
            "Convert the approved product and market into a separate storefront brief and build specification.",
            "after_market_approval",
            "FastAPI cockpit, GitHub markdown artifacts, separate storefront repo",
            "founder",
            "ops/workflows/storefront-handoff.md",
            "Treat the storefront as a separate build fed by the internal operating system.",
            "Offer & Positioning Agent",
        ),
    )
    for name, purpose, cadence, tool_stack, owner_role, definition_path, automation_hint, agent_name in workflow_specs:
        get_or_create(
            session,
            Workflow,
            name=name,
            defaults={
                "purpose": purpose,
                "cadence": cadence,
                "tool_stack": tool_stack,
                "owner_role": owner_role,
                "definition_path": definition_path,
                "automation_hint": automation_hint,
                "status": WorkflowStatus.ACTIVE,
                "agent_id": agents[agent_name].id,
            },
        )

    sprint, created_sprint = get_or_create(
        session,
        ValidationSprint,
        sprint_name="Pet Hair Roller Validation Sprint 01",
        defaults={
            "product_opportunity_id": primary_opportunity.id,
            "experiment_id": experiment.id,
            "primary_market": Market.SOUTH_AFRICA,
            "channel": "store_plus_organic",
            "objective": "Validate whether the pet hair remover can generate convincing organic engagement and early store intent inside a tightly capped South Africa test.",
            "hypothesis": "Faceless before-and-after content plus a clear utility offer can generate low-risk signal before meaningful paid spend is introduced.",
            "budget_cap_zar": 750.0,
            "organic_content_count_target": 8,
            "micro_paid_test_enabled": False,
            "store_url": "https://example.com/products/pet-hair-remover-roller",
            "success_criteria": "Continue only if the product shows strong organic response, acceptable add-to-cart signal, and no major quality or shipping blocker.",
            "review_summary": "Initial sprint is still assembling supplier proof, offer angle, and creative assets before paid release.",
            "status": ValidationSprintStatus.READY_FOR_APPROVAL,
            "founder_decision": SprintDecision.PENDING,
            "sprint_start_on": date.today(),
            "sprint_end_on": date.today() + timedelta(days=14),
        },
    )
    ensure_default_work_items(session, sprint)

    sprint_work_items = session.exec(select(WorkItem).where(WorkItem.validation_sprint_id == sprint.id)).all()
    work_items_by_title = {item.title: item for item in sprint_work_items}

    if created_sprint:
        for title in (
            "Run dual-market research sweep",
            "Score and shortlist the validation candidate",
            "Founder shortlist approval",
            "Validate supplier and unit economics",
            "Founder go or no-go on sourcing and launch prep",
            "Draft offer and positioning brief",
            "Draft faceless creative brief",
            "Produce the market decision pack",
        ):
            item = work_items_by_title.get(title)
            if item and item.status != WorkItemStatus.DONE:
                item.status = WorkItemStatus.DONE
                item.blocked_reason = None
                session.add(item)

        in_progress_item = work_items_by_title.get("Update launch readiness checklist")
        if in_progress_item and in_progress_item.status != WorkItemStatus.IN_PROGRESS:
            in_progress_item.status = WorkItemStatus.IN_PROGRESS
            in_progress_item.next_step = "Confirm the remaining site, analytics, payment, and support blockers before build handoff."
            session.add(in_progress_item)

        in_progress_item = work_items_by_title.get("Prepare the storefront brief")
        if in_progress_item and in_progress_item.status != WorkItemStatus.IN_PROGRESS:
            in_progress_item.status = WorkItemStatus.IN_PROGRESS
            in_progress_item.next_step = "Keep the brief in draft until the founder approves one launch market."
            session.add(in_progress_item)

        blocked_item = work_items_by_title.get("Publish the site build spec")
        if blocked_item and blocked_item.status != WorkItemStatus.BLOCKED:
            blocked_item.status = WorkItemStatus.BLOCKED
            blocked_item.blocked_reason = "Waiting for founder market approval plus payment and analytics setup before the separate storefront build is locked."
            session.add(blocked_item)

        active_item = work_items_by_title.get("Publish the validation sprint plan")
        if active_item and active_item.status != WorkItemStatus.DONE:
            active_item.status = WorkItemStatus.DONE
            active_item.next_step = "Launch sequence is defined; wait for market approval and storefront prep."
            session.add(active_item)
        session.commit()

    market_pack, _ = get_or_create(
        session,
        MarketDecisionPack,
        product_opportunity_id=primary_opportunity.id,
        validation_sprint_id=sprint.id,
        defaults={
            "recommended_market": Market.SOUTH_AFRICA,
            "status": MarketDecisionStatus.RECOMMENDED,
            "confidence_score": 0.78,
            "south_africa_weighted_score": 8.4,
            "united_states_weighted_score": 7.1,
            "demand_quality_notes": "South Africa shows enough focused demand to validate quickly without the same competition density as the US.",
            "competition_intensity_notes": "US competition sets a higher creative and service bar; South Africa leaves more room for a utility-first niche angle.",
            "delivery_complexity_notes": "Local South Africa fulfilment is easier to reason about for the first product system than broader US delivery and returns handling.",
            "payment_provider_notes": "South Africa introduces simpler payment and compliance choices for a first launch, while the US stack is broader but operationally heavier.",
            "support_burden_notes": "South Africa should create a narrower support surface while the founder is still solo.",
            "margin_resilience_notes": "The product can hold margin in both markets, but South Africa gives more room for organic-first testing before paid pressure rises.",
            "recommendation_summary": "Launch the first real site in South Africa, keep the US as a benchmark market, and revisit after the first 14-day live sprint.",
            "founder_notes": "Pending founder approval after final review of payment setup and local delivery promise.",
        },
    )

    readiness, _ = get_or_create(
        session,
        LaunchReadinessChecklist,
        product_opportunity_id=primary_opportunity.id,
        validation_sprint_id=sprint.id,
        defaults={
            "market_decision_pack_id": market_pack.id,
            "supplier_ready": True,
            "offer_ready": True,
            "creative_ready": True,
            "site_ready": False,
            "analytics_ready": False,
            "legal_ready": False,
            "payment_ready": False,
            "fulfillment_ready": True,
            "support_ready": False,
            "status": LaunchReadinessStatus.IN_PROGRESS,
            "blocking_summary": "The operating system is ready for a single-market decision, but the first storefront still needs payment, analytics, policy, and support setup.",
            "next_step": "Approve the launch market and finish the storefront readiness blockers before calling the business launch-ready.",
            "notes": "Treat the internal cockpit as ready; the separate storefront is still a handoff target.",
        },
    )

    storefront_brief, _ = get_or_create(
        session,
        StorefrontBrief,
        product_opportunity_id=primary_opportunity.id,
        validation_sprint_id=sprint.id,
        market_decision_pack_id=market_pack.id,
        defaults={
            "chosen_market": Market.SOUTH_AFRICA,
            "storefront_name": "FurReset",
            "domain_plan": "Use a simple .co.za domain once founder approval is given.",
            "target_customer": "Pet owners in South Africa who need a fast, low-mess way to reset couches, bedding, and car seats.",
            "primary_problem": "Pet hair builds up quickly on fabric surfaces and most fixes feel messy or disposable.",
            "primary_offer": "A reusable pet-hair remover positioned as the quickest clean-home reset for households with pets.",
            "pricing_summary": "Anchor on one hero product, one bundle option, and a clear value story versus disposable rollers.",
            "headline_direction": "Show a visible before-and-after result in seconds with a quiet utility-first tone.",
            "page_strategy": "One hero landing page, strong product detail, policy pages, and one clean checkout path.",
            "content_funnel": "Faceless problem-solution clips feed the landing page; retarget later only if organic signal justifies it.",
            "support_contact": "support@furreset.example",
            "status": StorefrontBriefStatus.DRAFT,
            "handoff_notes": "Keep this as the single handoff source for the separate storefront repo once the market is approved.",
        },
    )

    get_or_create(
        session,
        SiteBuildSpec,
        product_opportunity_id=primary_opportunity.id,
        validation_sprint_id=sprint.id,
        storefront_brief_id=storefront_brief.id,
        defaults={
            "launch_readiness_checklist_id": readiness.id,
            "build_name": "FurReset South Africa MVP",
            "theme_direction": "Utility-first, warm neutrals, strong before-and-after proof, and simple conversion flow.",
            "page_inventory": "- Landing page\n- Product detail page\n- FAQ\n- Shipping and returns\n- Contact/support\n- Policy pages\n- Order confirmation",
            "copy_inputs": "- One pain point\n- One proof mechanism\n- Clear bundle pricing\n- South Africa shipping promise\n- Objection handling for pet hair and reusability",
            "media_inputs": "- Before/after clips\n- Close-up product demo\n- Lifestyle stills on couch and bedding\n- 2-3 faceless creative variants",
            "analytics_requirements": "- Page view\n- View content\n- Add to cart\n- Begin checkout\n- Purchase\n- Source tagging for organic vs micro paid tests",
            "policy_requirements": "- Shipping policy\n- Returns policy\n- Privacy policy\n- Terms and conditions\n- Contact/support expectations",
            "checkout_requirements": "- Single product checkout path\n- Market-specific payment provider\n- Mobile-first friction review\n- Abandoned checkout signal capture",
            "fulfillment_requirements": "- Delivery promise for South Africa\n- Supplier handoff steps\n- Tracking communication\n- Refund and damaged-order escalation rules",
            "status": SiteBuildSpecStatus.DRAFT,
            "build_notes": "Draft spec only. Do not move to build until the founder approves South Africa as the launch market.",
        },
    )

    agent_run_specs = (
        (
            "Market Research Agent",
            ArtifactType.OPPORTUNITY_BRIEF,
            "South Africa shows the cleaner low-friction test environment, while the US remains the benchmark market.",
            "Hold both SA and US in view, but launch the first live sprint in South Africa to reduce complexity.",
            "## Market Comparison\n\n- South Africa: lower competition pressure, simpler local fulfillment, and clearer room for a differentiated utility angle.\n- United States: larger demand but heavier competition and operational complexity.\n",
            "Used the dual-track market study plus the opportunity scorecard as the evidence base.",
            AgentRunStatus.ACCEPTED,
            "Run dual-market research sweep",
        ),
        (
            "Product Triage Agent",
            ArtifactType.OPPORTUNITY_SCORECARD,
            "The pet hair remover remains the primary candidate, with cable holders as the backup if supplier proof weakens.",
            "Approve the pet hair remover as the primary sprint product and keep cable holders in reserve.",
            "## Scorecard Summary\n\n- Reusable Pet Hair Remover Roller: strongest utility demo and lowest perceived risk.\n- Magnetic Cable Holder Clips: strong backup with clean economics.\n- Silicone Sink Splash Guard: keep in backlog until the offer is clearer.\n",
            "Applied the low-risk filter and the existing product-opportunity scorecard.",
            AgentRunStatus.ACCEPTED,
            "Score and shortlist the validation candidate",
        ),
        (
            "Supplier & Unit Economics Agent",
            ArtifactType.SUPPLIER_ECONOMICS_SHEET,
            "Supplier sampling and landed-cost review support a controlled South Africa launch path first.",
            "Keep the supplier path, maintain the margin floor, and avoid broader market complexity until the first live sprint proves out.",
            "## Economics Sheet\n\n- Unit cost remains viable for the target price.\n- Lightweight product keeps fulfilment practical.\n- South Africa launch lowers support and return complexity for the first live system.\n",
            "Used supplier review notes, local fulfilment assumptions, and margin checks before paid media.",
            AgentRunStatus.ACCEPTED,
            "Validate supplier and unit economics",
        ),
        (
            "Offer & Positioning Agent",
            ArtifactType.OFFER_BRIEF,
            "The offer should focus on a clean-home reset angle with visible proof in the first seconds of the page and content.",
            "Use one hero offer, one bundle, and demonstration-led copy before adding complexity.",
            "## Offer Brief\n\n- Primary angle: quick fabric reset for pet homes.\n- Value frame: reusable, low-mess alternative to disposable rollers.\n- Page direction: proof first, then objections, then checkout.\n",
            "Built from the product problem statement plus the supplier and market evidence.",
            AgentRunStatus.ACCEPTED,
            "Draft offer and positioning brief",
        ),
        (
            "Weekly Control Tower Agent",
            ArtifactType.MARKET_DECISION_PACK,
            "South Africa is the recommended first market because it lowers complexity while preserving enough demand to validate the product system.",
            "Approve South Africa for the first storefront and keep the United States as the benchmark market for future comparison.",
            "## Market Decision Pack\n\n- South Africa wins on lower competition pressure and easier first-operator logistics.\n- United States remains the benchmark, but not the first launch market.\n- Confidence is good enough for founder review, not blind auto-approval.\n",
            "Combined market studies, supplier economics, and founder time constraints.",
            AgentRunStatus.READY_FOR_REVIEW,
            "Produce the market decision pack",
        ),
        (
            "Weekly Control Tower Agent",
            ArtifactType.LAUNCH_READINESS_CHECKLIST,
            "The internal system is ready for a market approval decision, but the public launch stack is still missing payment, analytics, policy, and support setup.",
            "Do not call the business launch-ready until the separate storefront handoff is complete and the remaining readiness blockers are cleared.",
            "## Launch Readiness\n\n- Supplier, offer, and creative are ready.\n- Site, analytics, legal, payment, and support are not done yet.\n- The next step is founder market approval and storefront handoff.\n",
            "Rolled up from work items, gates, and the active validation sprint.",
            AgentRunStatus.READY_FOR_REVIEW,
            "Update launch readiness checklist",
        ),
        (
            "Offer & Positioning Agent",
            ArtifactType.STOREFRONT_BRIEF,
            "The separate storefront should launch as a single-product South Africa site with one utility-first offer angle.",
            "Use the storefront brief as the only handoff source for the public-site build.",
            "## Storefront Brief\n\n- Market: South Africa\n- Product: reusable pet hair remover roller\n- Structure: one hero landing page plus policy and support pages\n- Funnel: organic-first faceless content into one checkout path\n",
            "Derived from the offer brief, market recommendation, and launch-readiness blockers.",
            AgentRunStatus.DRAFT,
            "Prepare the storefront brief",
        ),
        (
            "Weekly Control Tower Agent",
            ArtifactType.WEEKLY_REVIEW,
            "The sprint should stay in ready-for-approval mode until the founder approves one launch market and the storefront blockers are cleared.",
            "Approve one market next, then clear the storefront blockers before calling the business ready for launch.",
            "## Weekly Route\n\n- Budget remains inside the cap.\n- The market decision pack recommends South Africa.\n- The biggest blockers now are founder market approval plus payment, analytics, legal, and support setup for the separate storefront.\n",
            "Pulled from the cockpit views, approval gates, and the launch readiness checklist.",
            AgentRunStatus.READY_FOR_REVIEW,
            "Route the weekly review decision",
        ),
    )
    for agent_name, artifact_type, summary, recommendation, output_markdown, source_notes, run_status, work_item_title in agent_run_specs:
        work_item = work_items_by_title.get(work_item_title)
        get_or_create(
            session,
            AgentRun,
            agent_id=agents[agent_name].id,
            artifact_type=artifact_type,
            summary=summary,
            defaults={
                "product_opportunity_id": primary_opportunity.id,
                "validation_sprint_id": sprint.id,
                "work_item_id": work_item.id if work_item else None,
                "recommendation": recommendation,
                "output_markdown": output_markdown,
                "source_notes": source_notes,
                "run_status": run_status,
                "reviewed_by": "founder" if run_status == AgentRunStatus.ACCEPTED else None,
            },
        )

    if created_sprint:
        primary_opportunity.status = OpportunityStatus.APPROVED_FOR_TEST
        session.add(primary_opportunity)
        session.commit()
