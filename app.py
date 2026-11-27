import os
import uuid
import logging
from dotenv import load_dotenv
load_dotenv()
from flask import Flask, render_template, request, jsonify, send_file, abort
from werkzeug.exceptions import HTTPException
from services.ai_service import interpret_request, rank_documents
from services.search_service import search_documents
from services.document_service import fetch_document, make_demo_pdf, validate_public_url

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
app.config["JSON_SORT_KEYS"] = False

# Search results are short-lived server-side records. This avoids trusting
# arbitrary URLs sent back by the browser when a user clicks Download.
RESULT_CACHE = {}
MAX_CACHE_ITEMS = 100


def remember_results(items):
    if len(RESULT_CACHE) > MAX_CACHE_ITEMS:
        RESULT_CACHE.clear()
    for item in items:
        RESULT_CACHE[item["id"]] = item


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify({
        "status": "ok",
        "mode": "live" if os.getenv("TAVILY_API_KEY") else "demo",
        "ai_enabled": bool(os.getenv("GEMINI_API_KEY")),
    })


@app.post("/api/search")
def api_search():
    payload = request.get_json(silent=True) or {}
    query = (payload.get("query") or "").strip()
    language = payload.get("language", "en")
    if not query:
        return jsonify({"error": "Please describe the document you need."}), 400
    if len(query) > 500:
        return jsonify({"error": "Please keep your request under 500 characters."}), 400
    if language not in ("en", "kn"):
        language = "en"

    interpretation = interpret_request(query, language)
    search_result = search_documents(
        query=query,
        search_queries=interpretation["search_queries"],
        language=language,
    )
    documents = search_result["documents"]
    ranked = rank_documents(query, documents, language)
    for doc in ranked:
        doc["id"] = uuid.uuid4().hex
    remember_results(ranked)

    return jsonify({
        "query": query,
        "intent": interpretation.get("intent", query),
        "mode": search_result["mode"],
        "ai_enabled": interpretation.get("ai_enabled", False),
        "recommendation": ranked[0]["id"] if ranked else None,
        "documents": ranked,
        "message": search_result.get("message"),
    })


@app.get("/api/preview/<document_id>")
def preview_document(document_id):
    doc = RESULT_CACHE.get(document_id)
    if not doc:
        abort(404, description="This result has expired. Search again.")
    if doc.get("demo"):
        return send_file(make_demo_pdf(), mimetype="application/pdf")
    if not doc.get("download_url"):
        abort(400, description="A preview is not available for this result.")
    try:
        data, content_type, filename = fetch_document(
            doc["download_url"], preview=True
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 422
    if content_type != "application/pdf":
        return jsonify({"error": "Preview is currently available for PDF files only."}), 415
    from flask import Response
    return Response(data, mimetype="application/pdf",
                    headers={"Content-Disposition": "inline; filename*=UTF-8''preview.pdf",
                             "X-Content-Type-Options": "nosniff"})


@app.post("/api/download/<document_id>")
def download_document(document_id):
    # The POST endpoint is only called after the user confirms in the UI.
    doc = RESULT_CACHE.get(document_id)
    if not doc:
        return jsonify({"error": "This result has expired. Please search again."}), 404
    try:
        if doc.get("demo"):
            path = make_demo_pdf()
            return send_file(path, as_attachment=True, download_name="voiceguide-demo-document.pdf",
                             mimetype="application/pdf")
        if not doc.get("download_url"):
            return jsonify({"error": "This result does not have a direct downloadable file."}), 400
        data, content_type, filename = fetch_document(doc["download_url"])
        from io import BytesIO
        return send_file(BytesIO(data), as_attachment=True,
                         download_name=filename, mimetype=content_type,
                         max_age=0)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 422


@app.errorhandler(HTTPException)
def handle_http_error(error):
    return jsonify({"error": error.description}), error.code


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    app.logger.exception("Unhandled application error: %s", error)
    return jsonify({"error": "Something went wrong. Please try again."}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "3000")), debug=False)
