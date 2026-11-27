import ipaddress
import os
import socket
import tempfile
from urllib.parse import urlparse, unquote
from pathlib import Path
import requests
from reportlab.pdfgen import canvas

MAX_FILE_BYTES = int(os.getenv("MAX_DOWNLOAD_BYTES", str(12 * 1024 * 1024)))
ALLOWED_TYPES = {
    "application/pdf": ".pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": ".docx",
    "text/plain": ".txt",
    "image/png": ".png",
    "image/jpeg": ".jpg",
}
REDIRECT_CODES = {301, 302, 303, 307, 308}


def validate_public_url(url):
    """Reject non-HTTP schemes, local names, and any hostname resolving privately."""
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            raise ValueError("Only public HTTP or HTTPS document URLs are supported.")
        if parsed.username or parsed.password:
            raise ValueError("URLs containing credentials are not allowed.")
        host = parsed.hostname.lower().rstrip(".")
        if host in ("localhost", "localhost.localdomain") or host.endswith(".local"):
            raise ValueError("Local network addresses are not allowed.")
        try:
            literal = ipaddress.ip_address(host)
            addresses = [literal]
        except ValueError:
            try:
                records = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80),
                                             type=socket.SOCK_STREAM)
            except socket.gaierror:
                raise ValueError("The document host could not be resolved.")
            addresses = [ipaddress.ip_address(record[4][0]) for record in records]
        if not addresses or any(not addr.is_global for addr in addresses):
            raise ValueError("The document host resolves to a private or reserved network address.")
        return parsed
    except ValueError:
        raise
    except Exception:
        raise ValueError("The document URL is invalid.")


def _safe_filename(url, content_type):
    name = unquote(Path(urlparse(url).path).name)
    name = "".join(ch for ch in name if ch.isalnum() or ch in "._- ")[:100].strip(" .")
    if not name:
        name = "voiceguide-document"
    suffix = ALLOWED_TYPES.get(content_type, "")
    if suffix and not name.lower().endswith(suffix):
        name += suffix
    return name



def probe_document(url):
    """Check a direct file URL before showing a download action; read only a tiny prefix."""
    current = url
    session = requests.Session()
    session.trust_env = False
    try:
        for _ in range(4):
            validate_public_url(current)
            response = session.get(
                current,
                headers={"User-Agent": "VoiceGuide/1.0", "Range": "bytes=0-15"},
                timeout=(5, 10), stream=True, allow_redirects=False,
            )
            if response.status_code in REDIRECT_CODES:
                location = response.headers.get("Location")
                response.close()
                if not location:
                    return False, "The file server returned an invalid redirect."
                from urllib.parse import urljoin
                current = urljoin(current, location)
                continue
            if response.status_code not in (200, 206):
                response.close()
                return False, f"The file server returned HTTP {response.status_code}."
            content_type = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
            if content_type in ("application/octet-stream", "binary/octet-stream") and urlparse(current).path.lower().endswith(".pdf"):
                content_type = "application/pdf"
            if content_type not in ALLOWED_TYPES:
                response.close()
                return False, "The server did not identify a supported document format."
            length = response.headers.get("Content-Length")
            if length and int(length) > MAX_FILE_BYTES:
                response.close()
                return False, "The document exceeds the 12 MB download limit."
            prefix = next(response.iter_content(16), b"")
            response.close()
            if content_type == "application/pdf" and not prefix.startswith(b"%PDF"):
                return False, "The link did not return a valid PDF signature."
            if content_type == "image/png" and not prefix.startswith(b"\x89PNG"):
                return False, "The link did not return a valid PNG signature."
            if content_type == "image/jpeg" and not prefix.startswith(b"\xff\xd8"):
                return False, "The link did not return a valid JPEG signature."
            if content_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document" and not prefix.startswith(b"PK"):
                return False, "The link did not return a valid DOCX container."
            return True, None
        return False, "Too many redirects while checking this document."
    except (ValueError, requests.RequestException) as exc:
        return False, str(exc)[:180]
    finally:
        session.close()


def fetch_document(url, preview=False):
    current = url
    session = requests.Session()
    session.trust_env = False
    headers = {"User-Agent": "VoiceGuide/1.0 (public document fetcher)"}
    try:
        for _ in range(4):
            validate_public_url(current)
            response = session.get(current, headers=headers, timeout=(5, 15),
                                   stream=True, allow_redirects=False)
            if response.status_code in REDIRECT_CODES:
                location = response.headers.get("Location")
                response.close()
                if not location:
                    raise ValueError("The document server returned an invalid redirect.")
                from urllib.parse import urljoin
                current = urljoin(current, location)
                continue
            if response.status_code != 200:
                response.close()
                raise ValueError(f"The document server returned HTTP {response.status_code}.")
            content_type = response.headers.get("Content-Type", "").split(";")[0].strip().lower()
            if content_type in ("application/octet-stream", "binary/octet-stream"):
                path = urlparse(current).path.lower()
                if path.endswith(".pdf"):
                    content_type = "application/pdf"
            if content_type not in ALLOWED_TYPES:
                response.close()
                raise ValueError("This file type is not supported. VoiceGuide blocks executable and unknown files.")
            length = response.headers.get("Content-Length")
            if length and int(length) > MAX_FILE_BYTES:
                response.close()
                raise ValueError("The document exceeds the 12 MB download limit.")
            chunks, total = [], 0
            for chunk in response.iter_content(64 * 1024):
                if not chunk:
                    continue
                total += len(chunk)
                if total > MAX_FILE_BYTES:
                    response.close()
                    raise ValueError("The document exceeds the 12 MB download limit.")
                chunks.append(chunk)
            response.close()
            data = b"".join(chunks)
            if content_type == "application/pdf" and not data.startswith(b"%PDF"):
                raise ValueError("The server response is not a valid PDF file.")
            if content_type == "image/png" and not data.startswith(b"\x89PNG"):
                raise ValueError("The server response is not a valid PNG image.")
            if content_type == "image/jpeg" and not data.startswith(b"\xff\xd8"):
                raise ValueError("The server response is not a valid JPEG image.")
            return data, content_type, _safe_filename(current, content_type)
        raise ValueError("Too many redirects while retrieving this document.")
    except requests.RequestException:
        raise ValueError("The document could not be retrieved. The link may be unavailable.")
    finally:
        session.close()


def make_demo_pdf():
    folder = Path(tempfile.gettempdir()) / "voiceguide"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "voiceguide-demo-document.pdf"
    if not path.exists():
        pdf = canvas.Canvas(str(path))
        pdf.setTitle("VoiceGuide Demo Document")
        pdf.setFont("Helvetica-Bold", 20)
        pdf.drawString(72, 760, "VoiceGuide — Demo Download")
        pdf.setFont("Helvetica", 11)
        lines = [
            "This sample PDF demonstrates the VoiceGuide download workflow.",
            "",
            "This is a locally generated demo file, not an official document",
            "and not a result from a live web search.",
            "",
            "In live mode, VoiceGuide searches public web pages and retrieves",
            "supported files only after the user confirms the download.",
            "",
            "Ask. Find. Download.",
        ]
        y = 720
        for line in lines:
            pdf.drawString(72, y, line)
            y -= 24
        pdf.save()
    return str(path)
