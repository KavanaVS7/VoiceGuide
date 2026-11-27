# VoiceGuide — Ask. Find. Download.

VoiceGuide is a bilingual (English/Kannada) public-document discovery prototype. Users describe a document in natural language, review search results and source notes, preview supported PDFs, then explicitly confirm before the backend retrieves a file.

## Features

- Text search and browser speech recognition (where supported), with continuous-session transcript collection for multi-word requests.
- English/Kannada interface and speech locale selection.
- Gemini request interpretation and result ranking (optional).
- Tavily live web discovery (optional).
- Clearly labelled demo mode without API keys.
- Confirm-before-download workflow.
- Backend retrieval for PDF, DOCX, TXT, PNG and JPEG.
- URL scheme, DNS/IP, redirect, content-type, file signature and size checks.
- PDF preview, recent download history in browser local storage.
- Flask API and Docker Compose on port **3000**.

## Run locally

Python 3.10+ is recommended.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
python app.py
```

Open http://localhost:3000. On Windows, copy `.env.example` to `.env` manually if `cp` is unavailable. The application starts without keys.

## Configure live search and AI

Edit `.env`:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash
TAVILY_API_KEY=your_tavily_api_key
```

Restart the app after changing environment variables.

- **Tavily API key** enables live web discovery. Without it, VoiceGuide shows clearly labelled local demo listings. Create a key at [Tavily](https://app.tavily.com/), then keep it in this server-side `.env` file.
- **Gemini key** enables AI interpretation and ranking. Without it, deterministic query expansion and a transparent keyword/official-domain heuristic are used.
- Both services are optional and independent.

Never commit `.env`. API credentials must remain on the server.

## Docker Compose

```bash
docker compose up --build
```

Then visit http://localhost:3000. Docker Compose reads `.env` automatically if present. No keys are required for demo mode.

Stop:

```bash
docker compose down
```

## Tests

```bash
pytest -q
```

Tests cover demo search, query validation, deterministic query expansion, recommendation ordering, confirmed demo PDF download, missing result handling, and rejection of private/non-HTTP URLs.

## API overview

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/` | Web application |
| GET | `/health` | Runtime and integration status |
| POST | `/api/search` | Interpret request, search and rank documents |
| GET | `/api/preview/<id>` | Inline PDF preview |
| POST | `/api/download/<id>` | Retrieve a selected document after user confirmation |

Search request:

```json
{"query":"Find the latest Karnataka scholarship application form","language":"en"}
```

The server keeps a short-lived in-memory result cache. Download and preview endpoints accept only result IDs created by a prior search, not arbitrary client-supplied URLs.

## Architecture

1. **Browser UI** collects text or speech and sends a request to Flask.
2. **AI service** asks Gemini for intent and search queries. If unavailable, deterministic query expansion is used.
3. **Search service** calls Tavily Search. If unavailable, it returns labelled demo listings.
4. **Recommendation service** uses Gemini when configured, otherwise ranks by request-term overlap, likely official domain and direct file availability.
5. **Document service** validates public HTTP(S) URLs, follows only a small number of individually revalidated redirects, checks content type/signatures and enforces a byte limit.
6. **Browser confirmation** is required before POSTing to the download endpoint. The backend streams the retrieved bytes as an attachment.

## Trust and safety notes

- “Likely official” is a domain-suffix heuristic, not proof of authenticity. Always inspect the publisher.
- Search results without a direct supported file URL are not downloadable through the backend.
- The MVP does not bypass login pages, CAPTCHA, paywalls or access controls.
- The fetcher rejects non-global IP addresses and rechecks redirect destinations. As with any URL-fetching service, a production deployment should additionally pin DNS resolution to the actual outbound connection and run behind an egress firewall to eliminate DNS-rebinding/time-of-check-to-time-of-use risks.
- The in-memory result cache is intentionally simple for a hackathon prototype; it resets on restart and is not shared across multiple workers.
- Browser speech recognition depends on browser/device support and may use the browser vendor's speech service. Kannada recognition quality varies; continuous listening and transcript accumulation help retain longer utterances but cannot guarantee accurate Kannada transcription. Typed input is always available.
- Live API behaviour depends on provider quotas, credentials and network availability.

## Known limitations

- Search result quality depends on Tavily indexing, its free-tier quota and Gemini output.
- The MVP supports direct file links only; a page containing a download button is not automatically scraped. Tavily returns web pages as well as files, so some results will have a source link but no VoiceGuide download button.
- PDF preview is provided by the browser's built-in PDF viewer.
- No user accounts or server-side download history are stored.
- The prototype does not claim that every result is official or safe merely because it was indexed.

## Hackathon demo walkthrough

1. Start without API keys and show the **DEMO MODE** label.
2. Search “beginner-friendly Python networking notes PDF”.
3. Explain why the sample result is labelled as a demo rather than a live web result.
4. Preview the sample PDF.
5. Click Download and confirm in the browser prompt.
6. Show the file and the local recent-download history.
7. Explain that adding Tavily enables real search and adding Gemini enables AI interpretation/ranking.

## Project structure

```text
VoiceGuide/
├── app.py
├── services/
│   ├── __init__.py
│   ├── ai_service.py
│   ├── search_service.py
│   └── document_service.py
├── templates/
│   └── index.html
├── static/
│   ├── css/style.css
│   └── js/app.js
├── tests/
│   ├── conftest.py
│   ├── test_search.py
│   ├── test_recommendation.py
│   └── test_download.py
├── .env.example
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```
