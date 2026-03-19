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
