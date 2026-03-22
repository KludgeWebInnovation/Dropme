def test_dashboard_renders(client):
    response = client.get("/dashboard")

    assert response.status_code == 200
    assert "Executive Cockpit" in response.text
    assert "Reusable Pet Hair Remover Roller" in response.text
    assert "Market Decision" in response.text
    assert "Latest Evidence-Backed Recommendation" in response.text
    assert "Evidence Inbox" in response.text
