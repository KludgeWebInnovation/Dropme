def test_dashboard_renders(client):
    response = client.get("/dashboard")

    assert response.status_code == 200
    assert "Phase-One Control Tower" in response.text
    assert "Reusable Pet Hair Remover Roller" in response.text

