def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_control_tower_snapshot(client):
    response = client.get("/api/v1/control-tower")

    assert response.status_code == 200
    payload = response.json()
    assert payload["monthly_budget_cap_zar"] == 4000.0
    assert payload["monthly_spend_used_zar"] == 1280.0
    assert payload["monthly_budget_remaining_zar"] == 2720.0
    assert payload["open_gate_count"] == 2
    assert payload["active_experiment_count"] == 1
    assert payload["active_validation_sprint_count"] == 1
    assert payload["top_opportunities"][0]["name"] == "Reusable Pet Hair Remover Roller"
    assert payload["blocked_work_items"]
    assert payload["recent_agent_runs"]
    assert payload["market_decision_status"] == "recommended"
    assert payload["launch_readiness_checklist"] is not None
    assert payload["storefront_brief"] is not None
    assert payload["site_build_spec"] is not None


def test_founder_cockpit_snapshot_exposes_evidence_rollups(client):
    response = client.get("/api/v1/founder-cockpit")

    assert response.status_code == 200
    payload = response.json()
    assert payload["evidence_item_count"] >= 1
    assert payload["stale_evidence_count"] >= 1
    assert payload["evidence_needs_review_count"] >= 1
    assert payload["latest_evidence_backed_agent_run"] is not None


def test_pipeline_market_decision_and_launch_readiness_snapshots(client):
    pipeline_response = client.get("/api/v1/pipeline")
    assert pipeline_response.status_code == 200
    pipeline_payload = pipeline_response.json()
    assert pipeline_payload["stages"]
    assert any(item["name"] == "Reusable Pet Hair Remover Roller" for stage in pipeline_payload["stages"] for item in stage["items"])

    market_response = client.get("/api/v1/market-decision")
    assert market_response.status_code == 200
    market_payload = market_response.json()
    assert market_payload["current_pack"]["recommended_market"] == "south_africa"
    assert market_payload["south_africa_study"] is not None
    assert market_payload["united_states_study"] is not None

    readiness_response = client.get("/api/v1/launch-readiness")
    assert readiness_response.status_code == 200
    readiness_payload = readiness_response.json()
    assert readiness_payload["checklist"] is not None
    assert readiness_payload["ready_for_site_build"] is False
    assert "founder market approval" in readiness_payload["missing_items"]


def test_create_product_opportunity(client):
    payload = {
        "name": "Window Groove Cleaning Brush",
        "category": "home_cleaning",
        "brand_angle": "faceless utility brand for quick cleaning wins",
        "target_market": "dual_track",
        "product_type": "physical",
        "problem_statement": "People need a simple way to clean hard-to-reach window and door grooves.",
        "selling_price_target_zar": 229.0,
        "landed_cost_estimate_zar": 72.0,
        "gross_margin_estimate_pct": 68.5,
        "score": 78.0,
        "status": "researching",
        "risk_level": "low",
        "notes": "Potential for strong demonstration creative.",
    }

    create_response = client.post("/api/v1/product-opportunities", json=payload)
    assert create_response.status_code == 201
    created = create_response.json()
    assert created["name"] == payload["name"]
    assert created["status"] == "researching"

    list_response = client.get("/api/v1/product-opportunities")
    assert list_response.status_code == 200
    names = [item["name"] for item in list_response.json()]
    assert payload["name"] in names
