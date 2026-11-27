import json
import os
import re

def _fallback_queries(query, language):
    """Deterministic query expansion used when Gemini is not configured."""
    cleaned = re.sub(r"\s+", " ", query).strip()
    lower = cleaned.lower()
    additions = ["filetype:pdf", "document PDF"]
    if any(word in lower for word in ("form", "application", "ಅರ್ಜಿ", "ಫಾರ್ಮ್")):
        additions += ["official application form", "site:gov.in OR site:karnataka.gov.in"]
    elif any(word in lower for word in ("timetable", "time table", "exam", "ಪರೀಕ್ಷೆ")):
        additions += ["official university PDF timetable"]
    elif any(word in lower for word in ("manual", "ಮ್ಯಾನುಯಲ್")):
        additions += ["user manual PDF"]
    elif any(word in lower for word in ("research", "paper", "intrusion", "ಸಂಶೋಧನೆ")):
        additions += ["research paper PDF"]
    else:
        additions += ["public downloadable guide"]
    return [cleaned + " " + item for item in additions[:3]]


def _gemini_client():
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        return None
    try:
        from google import genai
        return genai.Client(api_key=key)
    except Exception:
        return None


def interpret_request(query, language="en"):
    client = _gemini_client()
    if client:
        prompt = f"""
You are VoiceGuide, a public document discovery assistant.
Understand the user's request and return ONLY valid JSON:
{{"intent":"short description","search_queries":["query 1","query 2","query 3"]}}
Use search queries likely to find public documents. Include PDF terms where suitable.
Do not claim a document exists. Preserve the user's language where useful.
Language: {"Kannada" if language == "kn" else "English"}
User request: {query}
"""
        try:
            response = client.models.generate_content(
                model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
                contents=prompt,
            )
            raw = response.text.strip()
            raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.MULTILINE).strip()
            parsed = json.loads(raw)
            queries = [str(q)[:240] for q in parsed.get("search_queries", [])[:4] if q]
            if queries:
                return {
                    "intent": str(parsed.get("intent", query))[:300],
                    "search_queries": queries,
                    "ai_enabled": True,
                }
        except Exception:
            pass

    return {
        "intent": query,
        "search_queries": _fallback_queries(query, language),
        "ai_enabled": False,
    }


def rank_documents(query, documents, language="en"):
    """Use Gemini for grounded ranking; otherwise use transparent heuristics."""
    if not documents:
        return []
    client = _gemini_client()
    if client and not all(doc.get("demo") for doc in documents):
        compact = [{
            "title": d.get("title", ""),
            "description": d.get("description", ""),
            "url": d.get("url", ""),
            "format": d.get("format", "Unknown"),
            "official": d.get("official", False),
        } for d in documents[:10]]
        prompt = f"""
Rank these public document search results for this request: {query}
Return ONLY JSON array with objects: {{"index":0,"reason":"one concise grounded reason"}}
Do not invent facts. Mention uncertainty if official status or date is unknown.
Results: {json.dumps(compact, ensure_ascii=False)}
"""
        try:
            response = client.models.generate_content(
                model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
                contents=prompt,
            )
            raw = re.sub(r"^```(?:json)?|```$", "", response.text.strip(),
                         flags=re.MULTILINE).strip()
            ranking = json.loads(raw)
            ordered, seen = [], set()
            for item in ranking:
                idx = int(item.get("index", -1))
                if 0 <= idx < len(documents) and idx not in seen:
                    doc = dict(documents[idx])
                    doc["reason"] = str(item.get("reason", "Relevant to your request."))[:350]
                    ordered.append(doc)
                    seen.add(idx)
            for idx, doc in enumerate(documents):
                if idx not in seen:
                    copy = dict(doc)
                    copy["reason"] = "Additional result matching your search."
                    ordered.append(copy)
            return ordered
        except Exception:
            pass

    def score(doc):
        text = (doc.get("title", "") + " " + doc.get("description", "")).lower()
        terms = [t for t in re.findall(r"[a-zA-Z0-9]{3,}", query.lower())]
        relevance = sum(1 for term in terms if term in text)
        return relevance + (2 if doc.get("official") else 0) + (1 if doc.get("download_url") else 0)

    ordered = sorted(documents, key=score, reverse=True)
    for doc in ordered:
        if doc.get("demo"):
            doc["reason"] = "A sample document is provided so you can test the download workflow. It is not a live web result."
        elif doc.get("official"):
            doc["reason"] = "The result appears on an official or institutional domain and matches your search terms."
        else:
            doc["reason"] = "The title or description matches your request. Check the publisher before relying on it."
    return ordered
