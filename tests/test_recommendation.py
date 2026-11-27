from services.ai_service import rank_documents, interpret_request

def test_fallback_query_expansion():
    result = interpret_request("latest scholarship application form", "en")
    assert result["ai_enabled"] is False
    assert result["search_queries"]
    assert any("filetype:pdf" in query for query in result["search_queries"])

def test_recommendation_prioritises_official_and_relevant():
    docs = [
        {"title":"General notes", "description":"misc", "official":False, "download_url":None},
        {"title":"Karnataka scholarship application form PDF", "description":"official form", "official":True, "download_url":"https://example.gov.in/form.pdf"},
    ]
    ranked = rank_documents("Karnataka scholarship application form", docs)
    assert "scholarship" in ranked[0]["title"].lower()
    assert ranked[0]["reason"]
