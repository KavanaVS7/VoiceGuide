from services.document_service import validate_public_url, make_demo_pdf
from app import RESULT_CACHE

def test_demo_download_requires_post_confirmation(client, monkeypatch):
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    search = client.post("/api/search", json={"query":"sample PDF"})
    doc_id = search.json["documents"][0]["id"]
    response = client.post(f"/api/download/{doc_id}")
    assert response.status_code == 200
    assert response.mimetype == "application/pdf"
    assert response.data.startswith(b"%PDF")

def test_missing_result_is_rejected(client):
    response = client.post("/api/download/not-a-real-id")
    assert response.status_code == 404

def test_private_and_non_http_urls_rejected():
    for url in ["http://127.0.0.1/admin", "http://localhost/file.pdf", "file:///etc/passwd"]:
        try:
            validate_public_url(url)
            assert False, f"URL should have been rejected: {url}"
        except ValueError:
            pass

def test_demo_pdf_is_created():
    path = make_demo_pdf()
    with open(path, "rb") as file:
        assert file.read(4) == b"%PDF"
