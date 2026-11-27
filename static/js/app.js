const $ = (selector) => document.querySelector(selector);
const languageSelect = $("#language");
let currentDocuments = [];
let recognition = null;
let toastTimer = null;

const translations = {
  en: {
    how:"How it works", history:"Recent downloads", eyebrow:"PUBLIC DOCUMENT DISCOVERY",
    headline:'The document you need,<br><em>without the searching.</em>',
    subhead:"Tell us what you're looking for. VoiceGuide finds public documents and helps you download the right one.",
    inputLabel:"Describe the document you need", voiceHint:"Speak or type your request",
    search:"Find documents", try:"TRY", privacy:"Only public documents. No passwords or personal account access.",
    resultsEyebrow:"YOUR SEARCH", howTitle:"From a question to a document.",
    step1:"Ask naturally",step1d:"Type or speak in English or Kannada. No exact file name needed.",
    step2:"Review the match",step2d:"See the source, format, trust notes and why it matches.",
    step3:"Choose to download",step3d:"Preview supported PDFs and confirm before any file is retrieved.",
    historyKicker:"ON THIS DEVICE",clear:"Clear history",noHistory:"Your confirmed downloads will appear here."
  },
  kn: {
    how:"ಇದು ಹೇಗೆ ಕೆಲಸ ಮಾಡುತ್ತದೆ", history:"ಇತ್ತೀಚಿನ ಡೌನ್‌ಲೋಡ್‌ಗಳು", eyebrow:"ಸಾರ್ವಜನಿಕ ದಾಖಲೆ ಹುಡುಕಾಟ",
    headline:'ನಿಮಗೆ ಬೇಕಾದ ದಾಖಲೆ,<br><em>ಸುಲಭವಾಗಿ ಹುಡುಕಿ.</em>',
    subhead:"ನಿಮಗೆ ಬೇಕಾದುದನ್ನು ಹೇಳಿ. VoiceGuide ಸಾರ್ವಜನಿಕ ದಾಖಲೆಗಳನ್ನು ಹುಡುಕಿ ಡೌನ್‌ಲೋಡ್ ಮಾಡಲು ಸಹಾಯ ಮಾಡುತ್ತದೆ.",
    inputLabel:"ನಿಮಗೆ ಬೇಕಾದ ದಾಖಲೆಯನ್ನು ವಿವರಿಸಿ", voiceHint:"ಮಾತನಾಡಿ ಅಥವಾ ಟೈಪ್ ಮಾಡಿ",
    search:"ದಾಖಲೆಗಳನ್ನು ಹುಡುಕಿ", try:"ಪ್ರಯತ್ನಿಸಿ", privacy:"ಸಾರ್ವಜನಿಕ ದಾಖಲೆಗಳು ಮಾತ್ರ. ಪಾಸ್‌ವರ್ಡ್ ಅಥವಾ ಖಾಸಗಿ ಖಾತೆ ಪ್ರವೇಶವಿಲ್ಲ.",
    resultsEyebrow:"ನಿಮ್ಮ ಹುಡುಕಾಟ", howTitle:"ಪ್ರಶ್ನೆಯಿಂದ ದಾಖಲೆಯವರೆಗೆ.",
    step1:"ಸಹಜವಾಗಿ ಕೇಳಿ",step1d:"ಕನ್ನಡ ಅಥವಾ ಇಂಗ್ಲಿಷ್‌ನಲ್ಲಿ ಟೈಪ್ ಮಾಡಿ ಅಥವಾ ಮಾತನಾಡಿ.",
    step2:"ಫಲಿತಾಂಶ ಪರಿಶೀಲಿಸಿ",step2d:"ಮೂಲ, ಸ್ವರೂಪ ಮತ್ತು ಹೊಂದಾಣಿಕೆಯ ಕಾರಣವನ್ನು ನೋಡಿ.",
    step3:"ಡೌನ್‌ಲೋಡ್ ಆಯ್ಕೆಮಾಡಿ",step3d:"PDF ಪೂರ್ವವೀಕ್ಷಣೆ ಮಾಡಿ, ನಂತರ ದೃಢೀಕರಿಸಿ.",
    historyKicker:"ಈ ಸಾಧನದಲ್ಲಿ",clear:"ಇತಿಹಾಸ ಅಳಿಸಿ",noHistory:"ನಿಮ್ಮ ದೃಢೀಕರಿಸಿದ ಡೌನ್‌ಲೋಡ್‌ಗಳು ಇಲ್ಲಿ ಕಾಣಿಸುತ್ತವೆ."
  }
};

function applyLanguage() {
  const lang = languageSelect.value;
  document.documentElement.lang = lang === "kn" ? "kn" : "en";
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const value = translations[lang][el.dataset.i18n];
    if (value) el.innerHTML = value;
  });
  $("#query").placeholder = lang === "kn"
    ? "ಉದಾ. ಕರ್ನಾಟಕ ವಿದ್ಯಾರ್ಥಿವೇತನ ಅರ್ಜಿ ನಮೂನೆ ಹುಡುಕಿ..."
    : "e.g. Find the latest Karnataka scholarship application form...";
  $("#voice-status").textContent = translations[lang].voiceHint;
}

function showToast(message) {
  const toast = $("#toast");
  toast.textContent = message;
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 3200);
}

function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, c => ({
    "&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"
  }[c]));
}

function setLoading(loading) {
  $("#search-button").disabled = loading;
  $("#search-button").querySelector("span").textContent = loading ? "Searching…" : translations[languageSelect.value].search;
}

async function search(query) {
  if (!query.trim()) return;
  $("#results-section").classList.remove("hidden");
  $("#results-list").innerHTML = '<div class="status-message">Searching for public documents…</div>';
  $("#recommendation").classList.add("hidden");
  $("#status-message").classList.add("hidden");
  $("#results-section").scrollIntoView({behavior:"smooth", block:"start"});
  setLoading(true);
  try {
    const response = await fetch("/api/search", {
      method:"POST", headers:{"Content-Type":"application/json"},
      body:JSON.stringify({query, language:languageSelect.value})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || "Search failed.");
    currentDocuments = data.documents || [];
    $("#results-title").textContent = `Results for “${query}”`;
    $("#mode-pill").textContent = data.mode === "live" ? "LIVE WEB SEARCH" : "DEMO MODE";
    $("#mode-pill").classList.toggle("live", data.mode === "live");
    if (data.message) {
      $("#status-message").textContent = data.message;
      $("#status-message").classList.remove("hidden");
    }
    renderResults(data.documents, data.recommendation);
  } catch (error) {
    $("#results-list").innerHTML = "";
    $("#status-message").textContent = error.message;
    $("#status-message").classList.remove("hidden");
  } finally {
    setLoading(false);
  }
}

function renderResults(documents, recommendationId) {
  const list = $("#results-list");
  list.innerHTML = "";
  if (!documents.length) {
    list.innerHTML = '<div class="status-message">No documents found. Try different words or a broader request.</div>';
    return;
  }
  const recommended = documents.find(d => d.id === recommendationId);
  if (recommended) {
    $("#recommendation").innerHTML = `
      <div class="rec-label">✦ VOICEGUIDE RECOMMENDS</div>
      <h3>${escapeHTML(recommended.title)}</h3>
      <p>${escapeHTML(recommended.reason || "This result best matches your request.")}</p>`;
    $("#recommendation").classList.remove("hidden");
  }
  documents.forEach(doc => {
    const card = document.createElement("article");
    card.className = "doc-card";
    const format = escapeHTML(doc.format || "FILE");
    const trust = escapeHTML(doc.trust_label || "Not verified");
    card.innerHTML = `
      <div class="file-icon">${format.slice(0,5)}</div>
      <div class="doc-main">
        <h3>${escapeHTML(doc.title)}</h3>
        <p>${escapeHTML(doc.description)}</p>
        <div class="meta">
          <span>↗ ${escapeHTML(doc.domain || "Unknown source")}</span>
          <span>${format}</span>
          ${doc.size ? `<span>${escapeHTML(doc.size)}</span>` : ""}
          ${doc.date ? `<span>${escapeHTML(doc.date)}</span>` : ""}
        </div>
        <div class="trust"><strong>${trust}</strong> · ${escapeHTML(doc.trust_note || "Publisher not independently verified.")}</div>
      </div>
      <div class="doc-actions">
        <button class="small-button preview" ${doc.format !== "PDF" ? "disabled" : ""}>Preview</button>
        <button class="small-button download" ${(!doc.demo && !doc.download_url) ? "disabled title=\"No direct downloadable file was found\"" : ""}>Download</button>
        <a class="small-button" href="${escapeHTML(doc.url)}" target="_blank" rel="noopener noreferrer">Source ↗</a>
      </div>`;
    card.querySelector(".preview").addEventListener("click", () => preview(doc));
    card.querySelector(".download").addEventListener("click", () => confirmDownload(doc));
    list.appendChild(card);
  });
}

async function preview(doc) {
  if (doc.format !== "PDF") return;
  const win = window.open("about:blank", "_blank");
  if (!win) { showToast("Allow pop-ups to preview this PDF."); return; }
  win.document.write("<p style='font:14px sans-serif;padding:24px'>Loading preview…</p>");
  try {
    const response = await fetch(`/api/preview/${encodeURIComponent(doc.id)}`);
    if (!response.ok) {
      const data = await response.json();
      throw new Error(data.error || "Preview unavailable.");
    }
    const blob = await response.blob();
    const objectUrl = URL.createObjectURL(blob);
    win.location.href = objectUrl;
  } catch (error) {
    win.close();
    showToast(error.message);
  }
}

async function confirmDownload(doc) {
  const accepted = window.confirm(`Download “${doc.title}” to your device?\n\nSource: ${doc.domain}\n\nVoiceGuide will retrieve this file only after your confirmation.`);
  if (!accepted) return;
  try {
    const response = await fetch(`/api/download/${encodeURIComponent(doc.id)}`, {method:"POST"});
    if (!response.ok) {
      const data = await response.json();
      throw new Error(data.error || "Download failed.");
    }
    const blob = await response.blob();
    const disposition = response.headers.get("Content-Disposition") || "";
    const match = disposition.match(/filename="?([^";]+)"?/i);
    const filename = match ? match[1] : "voiceguide-document";
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url; anchor.download = filename;
    document.body.appendChild(anchor); anchor.click(); anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
    addHistory(doc.title, doc.domain);
    showToast("Your document download has started.");
  } catch (error) {
    showToast(error.message);
  }
}

function addHistory(title, source) {
  const history = JSON.parse(localStorage.getItem("voiceguide-history") || "[]");
  history.unshift({title, source, at:new Date().toLocaleString()});
  localStorage.setItem("voiceguide-history", JSON.stringify(history.slice(0,10)));
  renderHistory();
}
function renderHistory() {
  const items = JSON.parse(localStorage.getItem("voiceguide-history") || "[]");
  const container = $("#history-list");
  if (!items.length) {
    container.innerHTML = `<p class="muted">${translations[languageSelect.value].noHistory}</p>`;
    return;
  }
  container.innerHTML = items.map(item => `
    <div class="history-item"><span>${escapeHTML(item.title)} <span class="muted">· ${escapeHTML(item.source)}</span></span><span class="muted">${escapeHTML(item.at)}</span></div>
  `).join("");
}

$("#search-form").addEventListener("submit", event => {
  event.preventDefault();
  search($("#query").value);
});
document.querySelectorAll(".prompt-chip").forEach(button => {
  button.addEventListener("click", () => {
    $("#query").value = button.textContent.trim();
    search($("#query").value);
  });
});
languageSelect.addEventListener("change", () => { applyLanguage(); renderHistory(); });

$("#mic").addEventListener("click", () => {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    showToast("Voice input is not supported in this browser. Please type your request.");
    return;
  }
  if (recognition) {
    recognition.stop();
    return;
  }

  const activeRecognition = new SpeechRecognition();
  recognition = activeRecognition;
  activeRecognition.lang = languageSelect.value === "kn" ? "kn-IN" : "en-IN";
  activeRecognition.interimResults = true;
  // Keep the session open so a multi-word request can be spoken naturally.
  // The user can press the microphone button again to finish.
  activeRecognition.continuous = true;
  const previousText = $("#query").value.trim();
  $("#mic").classList.add("listening");
  $("#voice-status").textContent = languageSelect.value === "kn"
    ? "ಕೇಳುತ್ತಿದೆ… ಮುಗಿದ ನಂತರ ಮೈಕ್ ಒತ್ತಿ"
    : "Listening… press the mic again when finished";

  activeRecognition.onresult = event => {
    // The browser exposes the current session's accumulated results here.
    // Rebuild the transcript on each event to avoid losing earlier words
    // or duplicating interim text as it becomes final.
    let sessionTranscript = "";
    for (let i = 0; i < event.results.length; i++) {
      const result = event.results[i];
      if (result && result[0] && result[0].transcript) {
        sessionTranscript += (sessionTranscript ? " " : "") + result[0].transcript.trim();
      }
    }
    const combined = [previousText, sessionTranscript.trim()].filter(Boolean).join(" ");
    $("#query").value = combined;
  };

  activeRecognition.onerror = event => {
    const messages = {
      "not-allowed": "Microphone permission is blocked. Allow microphone access in Chrome site settings.",
      "no-speech": "No speech was detected. Try speaking a little closer to the microphone.",
      "audio-capture": "No microphone was found. Check your Windows input device.",
      "network": "Speech recognition needs a working network connection. Please try again.",
      "language-not-supported": "This browser speech service does not support this language well. Try English or type your Kannada request."
    };
    showToast(messages[event.error] || "Voice recognition could not complete. Your typed input is still available.");
  };

  activeRecognition.onend = () => {
    // Ignore an old session's end event if a newer one has already started.
    if (recognition !== activeRecognition) return;
    recognition = null;
    $("#mic").classList.remove("listening");
    $("#voice-status").textContent = translations[languageSelect.value].voiceHint;
  };

  try {
    activeRecognition.start();
  } catch (error) {
    recognition = null;
    $("#mic").classList.remove("listening");
    $("#voice-status").textContent = translations[languageSelect.value].voiceHint;
    showToast("Could not start voice recognition. Please try again or type your request.");
  }
});
$("#clear-history").addEventListener("click", () => {
  localStorage.removeItem("voiceguide-history"); renderHistory();
});
applyLanguage();
renderHistory();
