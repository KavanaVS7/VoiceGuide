def test_health_without_keys(monkeypatch, client):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json["mode"] == "demo"

def test_search_requires_query(client):
    response = client.post("/api/search", json={"query": "  "})
    assert response.status_code == 400

def test_demo_search_returns_labelled_results(monkeypatch, client):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    response = client.post("/api/search", json={"query": "Python networking notes", "language": "en"})
    assert response.status_code == 200
    body = response.json
    assert body["mode"] == "demo"
    assert body["documents"]
    assert all(doc["demo"] for doc in body["documents"])
    assert "demo" in body["documents"][0]["trust_label"].lower()
    assert body["recommendation"] is not None

def test_search_rejects_oversized_query(client):
    response = client.post("/api/search", json={"query": "x" * 501})
    assert response.status_code == 400


def test_tavily_live_search_results(monkeypatch):
    from services import search_service
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    monkeypatch.setattr(search_service, "_tavily_search", lambda query, count=8: {
        "results": [{
            "title": "Official Scholarship Form",
            "url": "https://example.gov.in/forms/scholarship.pdf",
            "content": "Scholarship application form"
        }]
    })
    monkeypatch.setattr(search_service, "probe_document", lambda url: (False, "Test probe"))
    result = search_service.search_documents("scholarship form", ["scholarship form PDF"])
    assert result["mode"] == "live"
    assert result["documents"][0]["title"] == "Official Scholarship Form"
    assert result["documents"][0]["official"] is True
    assert result["documents"][0]["download_url"] is None
