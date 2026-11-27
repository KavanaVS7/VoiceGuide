import os
import requests
from services.document_service import probe_document
from urllib.parse import urlparse

DEMO_DOCUMENTS = [
    {
        "title": "VoiceGuide Demo Document",
        "description": "A small sample PDF to demonstrate preview and confirmed downloading. This is not an official publication.",
        "url": "demo://voiceguide/sample", "download_url": None,
        "format": "PDF", "size": "Sample", "date": None,
        "domain": "VoiceGuide demo", "official": False,
        "trust_label": "Demo sample",
        "trust_note": "Generated locally for testing; not an external or official document.",
        "demo": True,
    },
    {
        "title": "Python Networking Notes — Demo Listing",
        "description": "Example listing showing how VoiceGuide presents a learning resource. The downloadable file is the VoiceGuide sample PDF.",
        "url": "demo://voiceguide/networking-notes", "download_url": None,
        "format": "PDF", "size": "Sample", "date": None,
        "domain": "VoiceGuide demo", "official": False,
        "trust_label": "Demo sample",
        "trust_note": "Illustrative result only; not retrieved from the internet.",
        "demo": True,
    },
]

OFFICIAL_SUFFIXES = (
    ".gov", ".gov.in", ".nic.in", ".edu", ".edu.in", ".ac.in",
    ".ac.uk", ".gov.uk"
)


def is_likely_official(domain):
    domain = (domain or "").lower().split(":")[0]
    return domain.endswith(OFFICIAL_SUFFIXES) or domain.endswith(".gov.in")


def _tavily_search(query, count=8):
    """Fetch web results from Tavily. The API key stays on the server."""
    key = os.getenv("TAVILY_API_KEY")
    if not key:
        return None
    response = requests.post(
        "https://api.tavily.com/search",
        json={
            "api_key": key,
            "query": query,
            "search_depth": "basic",
            "max_results": count,
            "include_answer": False,
            "include_raw_content": False,
        },
        headers={"Accept": "application/json", "Content-Type": "application/json"},
        timeout=15,
    )
    response.raise_for_status()
    return response.json()


def _extract_file_url(result):
    url = result.get("url", "")
    path = urlparse(url).path.lower()
    if path.endswith((".pdf", ".docx", ".txt", ".png", ".jpg", ".jpeg")):
        return url
    return None


def search_documents(query, search_queries, language="en"):
    if not os.getenv("TAVILY_API_KEY"):
        return {
            "mode": "demo",
            "documents": [dict(d) for d in DEMO_DOCUMENTS],
            "message": "Demo mode: add a Tavily Search API key to discover live web documents.",
        }

    collected, seen, errors = [], set(), []
    for search_query in search_queries[:3]:
        try:
            data = _tavily_search(search_query, count=8) or {}
            for result in data.get("results", []):
                url = result.get("url", "")
                if not url.startswith(("https://", "http://")) or url in seen:
                    continue
                seen.add(url)
                domain = urlparse(url).netloc
                file_url = _extract_file_url(result)
                file_available = False
                availability_note = "No direct supported file URL was found."
                if file_url:
                    file_available, probe_note = probe_document(file_url)
                    availability_note = (
                        "Direct file link checked and supported." if file_available
                        else (probe_note or "File availability could not be verified.")
                    )
                official = is_likely_official(domain)
                collected.append({
                    "title": result.get("title") or "Untitled result",
                    "description": result.get("content") or result.get("snippet") or "No description supplied by the search provider.",
                    "url": url,
                    "download_url": file_url if file_available else None,
                    "availability_note": availability_note,
                    "format": (file_url.rsplit(".", 1)[-1].split("?", 1)[0].upper() if file_url else "Web page"),
                    "size": None, "date": None, "domain": domain,
                    "official": official,
                    "trust_label": "Likely official domain" if official else "Publisher not verified",
                    "trust_note": "Domain suffix heuristic only; VoiceGuide has not independently authenticated the publisher.",
                    "demo": False,
                })
                if len(collected) >= 12:
                    break
        except Exception as exc:
            errors.append(str(exc)[:160])
        if len(collected) >= 12:
            break

    if not collected and errors:
        return {"mode": "live", "documents": [],
                "message": "Live search could not be completed. Check the Tavily API key, quota and network connection."}
    return {"mode": "live", "documents": collected,
            "message": None if collected else "No matching results were returned. Try a broader description."}
