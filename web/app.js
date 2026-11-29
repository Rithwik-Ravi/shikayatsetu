/* Main front-end controller for ShikayatSetu */

(function () {
  let sessionState = null;
  let sampleItems = [];

  const statusBadge = document.getElementById("status-badge");
  const deleteAllBtn = document.getElementById("delete-all-btn");
  const langSelect = document.getElementById("lang-select");
  const micBtn = document.getElementById("mic-btn");
  const micIcon = document.getElementById("mic-icon");
  const micLabel = document.getElementById("mic-label");
  const ttsEnabled = document.getElementById("tts-enabled");
  const unavailableNotice = document.getElementById("speech-unavailable-notice");
  const transcriptLog = document.getElementById("transcript-log");
  const phasePill = document.getElementById("phase-pill");
  const samplesGrid = document.getElementById("samples-grid");

  const fallbackForm = document.getElementById("fallback-form");
  const fallbackInput = document.getElementById("fallback-input");

  const correctionBanner = document.getElementById("correction-banner");
  const factsList = document.getElementById("facts-list");

  const verdictBadge = document.getElementById("verdict-badge");
  const forumBox = document.getElementById("forum-box");
  const forumName = document.getElementById("forum-name");
  const earliestDateBox = document.getElementById("earliest-date-box");
  const earliestDateVal = document.getElementById("earliest-date-val");
  const rulesList = document.getElementById("rules-list");

  const questionBox = document.getElementById("question-box");
  const nextQuestionText = document.getElementById("next-question-text");
  const quickAnswerRow = document.getElementById("quick-answer-row");
  const quickYesBtn = document.getElementById("quick-yes-btn");
  const quickNoBtn = document.getElementById("quick-no-btn");

  const readbackBox = document.getElementById("readback-box");
  const readbackText = document.getElementById("readback-text");
  const confirmYesBtn = document.getElementById("confirm-yes-btn");

  const nextStepsList = document.getElementById("next-steps-list");
  const docActions = document.getElementById("doc-actions");
  const downloadPdfBtn = document.getElementById("download-pdf-btn");
  const openHtmlBtn = document.getElementById("open-html-btn");

  const VERDICT_META = {
    BLOCKED: { icon: "⛔", label: "BLOCKED — MANDATORY STEP SKIPPED" },
    WRONG_FORUM: { icon: "⚠️", label: "WRONG FORUM — REDIRECTED" },
    TOO_LATE: { icon: "⌛", label: "TOO LATE — LIMITATION EXPIRED" },
    NEED_INFO: { icon: "❓", label: "NEED INFO — ANSWER 1 QUESTION" },
    READY: { icon: "✅", label: "READY TO FILE" },
  };

  const voice = new window.VoiceController({
    onResult: (spokenText) => {
      sendTurn(spokenText);
    },
    onStateChange: (recording) => {
      if (recording) {
        micBtn.classList.add("recording");
        micBtn.setAttribute("aria-pressed", "true");
        micIcon.textContent = "⏹️";
        micLabel.textContent = "Listening... Press to Stop";
      } else {
        micBtn.classList.remove("recording");
        micBtn.setAttribute("aria-pressed", "false");
        micIcon.textContent = "🎙️";
        micLabel.textContent = "Press to Speak";
      }
    },
    onError: (errCode) => {
      if (errCode === "unsupported" || errCode === "not-allowed") {
        unavailableNotice.hidden = false;
      }
    },
  });

  if (!voice.isSupported()) {
    unavailableNotice.hidden = false;
  }

  async function loadStatusAndSamples() {
    try {
      const res = await fetch("/api/status");
      if (res.ok) {
        const data = await res.json();
        if (data.mode === "local") {
          statusBadge.textContent = "🔒 Cloud keys not set: running local mode";
        } else {
          statusBadge.textContent = "☁️ Cloud extractor active + deterministic rules";
        }
      }
    } catch (_) {
      statusBadge.textContent = "🔒 Running local deterministic mode";
    }

    try {
      const sRes = await fetch("/api/samples");
      if (sRes.ok) {
        const sData = await sRes.json();
        if (Array.isArray(sData.samples) && sData.samples.length > 0) {
          sampleItems = sData.samples;
        }
      }
    } catch (_) {
      // Static buttons in index.html remain usable as fallback
    }
  }

  async function sendTurn(transcriptText, resetFirst = false) {
    if (resetFirst) {
      sessionState = null;
      transcriptLog.innerHTML = "";
    }

    const lang = langSelect.value || "hi-IN";
    try {
      const response = await fetch("/api/turn", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          state: sessionState,
          transcript: transcriptText,
          lang: lang,
        }),
      });
      if (!response.ok) {
        throw new Error("Turn request failed");
      }
      const turnData = await response.json();
      sessionState = turnData.state;
      renderTurn(turnData);
    } catch (err) {
      console.error("Failed to process turn:", err);
    }
  }

  function renderTurn(turnData) {
    const { state, facts, verdict, next_question, readback, phase } = turnData;

    // 1. Update Phase and Transcript Log
    phasePill.textContent = "Phase: " + (phase || "intake").toUpperCase();
    if (Array.isArray(state.transcripts) && state.transcripts.length > 0) {
      transcriptLog.innerHTML = "";
      state.transcripts.forEach((ut, idx) => {
        const div = document.createElement("div");
        div.className = "utterance-entry";
        div.textContent = `Turn ${idx + 1}: "${ut}"`;
        transcriptLog.appendChild(div);
      });
    }

    // 2. Render Self-Corrections Banner & Facts Card
    if (Array.isArray(state.corrections) && state.corrections.length > 0) {
      const latest = state.corrections[state.corrections.length - 1];
      correctionBanner.hidden = false;
      correctionBanner.innerHTML =
        `🔄 <strong>Self-Correction Detected (${escapeHtml(latest.slot)}):</strong> ` +
        `<span class="fact-strike">${escapeHtml(String(latest.previous_value))}</span> → ` +
        `<strong>${escapeHtml(String(latest.corrected_value))}</strong> ` +
        `<em>(marker: "${escapeHtml(latest.marker)}")</em>`;
    } else {
      correctionBanner.hidden = true;
      correctionBanner.innerHTML = "";
    }

    if (!Array.isArray(facts) || facts.length === 0) {
      factsList.innerHTML = '<p class="empty-card-msg">No facts extracted yet.</p>';
    } else {
      factsList.innerHTML = "";
      facts.forEach((f) => {
        const row = document.createElement("div");
        row.className = "fact-row";
        const confClass =
          f.confidence === "high"
            ? "conf-high"
            : f.confidence === "medium"
            ? "conf-medium"
            : "conf-low";

        const strikeHtml =
          f.corrected_from !== null && f.corrected_from !== undefined
            ? `<span class="fact-strike">${escapeHtml(String(f.corrected_from))}</span>`
            : "";

        row.innerHTML = `
          <div>
            <span class="fact-label">${escapeHtml(f.label)}</span>
            <span class="fact-value">${strikeHtml}${escapeHtml(f.formatted_value)}</span>
          </div>
          <span class="conf-chip ${confClass}" title="Extraction confidence">${escapeHtml(f.confidence)}</span>
        `;
        factsList.appendChild(row);
      });
    }

    // 3. Render Verdict Card (Colour + Icon + Text + Rules)
    const meta = VERDICT_META[verdict.status] || { icon: "ℹ️", label: verdict.status };
    verdictBadge.className = `verdict-badge status-${verdict.status}`;
    verdictBadge.innerHTML = `
      <span class="verdict-icon" aria-hidden="true">${meta.icon}</span>
      <span class="verdict-text">${escapeHtml(meta.label)}</span>
    `;

    if (verdict.forum) {
      forumBox.hidden = false;
      forumName.textContent = verdict.forum;
    } else {
      forumBox.hidden = true;
    }

    if (verdict.earliest_filing_date) {
      earliestDateBox.hidden = false;
      earliestDateVal.textContent = verdict.earliest_filing_date;
    } else {
      earliestDateBox.hidden = true;
    }

    if (Array.isArray(verdict.reasons) && verdict.reasons.length > 0) {
      rulesList.innerHTML = "";
      verdict.reasons.forEach((r) => {
        const item = document.createElement("div");
        item.className = "rule-item";
        const verifiedTag = r.verified
          ? `<span class="rule-verified">✓ Verified (${escapeHtml(r.verified_on || "")})</span>`
          : "";
        const sourceLink = r.source_url
          ? `<div style="margin-top:4px;"><a href="${escapeHtml(r.source_url)}" target="_blank" rel="noopener noreferrer" style="font-size:12px;color:#1e3a8a;font-weight:700;">Official Source ↗</a></div>`
          : "";
        item.innerHTML = `
          <div class="rule-header">
            <span class="rule-id-badge">${escapeHtml(r.rule_id)}</span>
            ${verifiedTag}
          </div>
          <div>${escapeHtml(r.text)}</div>
          ${sourceLink}
        `;
        rulesList.appendChild(item);
      });
    } else {
      rulesList.innerHTML = '<p class="empty-card-msg">Provide complaint details to evaluate applicable statutory rules.</p>';
    }

    // 4. Render Next Step, Read-back, Follow-up Question, and Document Download
    if (readback && phase === "confirm") {
      readbackBox.hidden = false;
      readbackText.textContent = readback;
    } else {
      readbackBox.hidden = true;
    }

    if (next_question && phase !== "confirm") {
      questionBox.hidden = false;
      nextQuestionText.textContent = next_question;
      const awaitingBoolean = state.awaiting === "prior_complaint" || state.awaiting === "court_case_pending";
      quickAnswerRow.hidden = !awaitingBoolean;
    } else {
      questionBox.hidden = true;
    }

    if (Array.isArray(verdict.next) && verdict.next.length > 0) {
      nextStepsList.innerHTML = "";
      verdict.next.forEach((step) => {
        const li = document.createElement("li");
        li.textContent = step;
        nextStepsList.appendChild(li);
      });
    }

    // Show document generation button whenever domain is known and verdict is actionable
    docActions.hidden = state.domain === "unknown";

    // Speak reply via speechSynthesis if enabled
    const speechText = buildSpokenSummary(verdict, next_question, readback, phase);
    voice.speak(speechText, langSelect.value, ttsEnabled.checked);
  }

  function buildSpokenSummary(verdict, next_question, readback, phase) {
    if (phase === "confirm" && readback) {
      return readback;
    }
    if (verdict.status === "NEED_INFO" && next_question) {
      return next_question;
    }
    const firstStep = Array.isArray(verdict.next) && verdict.next.length > 0 ? verdict.next[0] : "";
    return `Verdict: ${verdict.status}. Forum: ${verdict.forum}. ${firstStep}`;
  }

  async function downloadDocument(format) {
    if (!sessionState) return;
    try {
      const res = await fetch("/api/document", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ state: sessionState, format: format }),
      });
      if (!res.ok) throw new Error("Document generation failed");

      if (format === "html") {
        const htmlText = await res.text();
        const win = window.open("", "_blank");
        if (win) {
          win.document.open();
          win.document.write(htmlText);
          win.document.close();
        }
        return;
      }

      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `shikayatsetu_${sessionState.domain || "complaint"}_preflight.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error("Document error:", err);
    }
  }

  function resetAll() {
    sessionState = null;
    if (window.speechSynthesis) {
      window.speechSynthesis.cancel();
    }
    phasePill.textContent = "Phase: INTAKE";
    transcriptLog.innerHTML =
      '<p class="transcript-placeholder">Press the microphone button and speak your complaint in Hindi, English, or Hinglish — or click one of the sample buttons below.</p>';
    correctionBanner.hidden = true;
    factsList.innerHTML = '<p class="empty-card-msg">No facts extracted yet. Speak or pick a sample scenario above.</p>';
    verdictBadge.className = "verdict-badge status-neutral";
    verdictBadge.innerHTML = '<span class="verdict-icon" aria-hidden="true">⏳</span><span class="verdict-text">AWAITING INPUT</span>';
    forumBox.hidden = true;
    earliestDateBox.hidden = true;
    rulesList.innerHTML = '<p class="empty-card-msg">Statutory rules from <code>rules/rules.yaml</code> will be cited here with verified source links.</p>';
    questionBox.hidden = true;
    readbackBox.hidden = true;
    nextStepsList.innerHTML = '<li class="empty-card-msg">Speak your complaint to see your next mandatory legal step and generate your document.</li>';
    docActions.hidden = true;
  }

  function escapeHtml(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  // Event Listeners
  micBtn.addEventListener("click", () => {
    voice.toggle(langSelect.value);
  });

  deleteAllBtn.addEventListener("click", () => {
    resetAll();
  });

  samplesGrid.addEventListener("click", (e) => {
    const btn = e.target.closest(".sample-btn");
    if (!btn) return;
    const idx = parseInt(btn.getAttribute("data-sample-index"), 10);
    if (sampleItems[idx]) {
      langSelect.value = sampleItems[idx].lang || "hi-IN";
      sendTurn(sampleItems[idx].transcript, true);
    } else {
      const quoteEl = btn.querySelector(".sample-quote");
      const raw = quoteEl ? quoteEl.textContent.replace(/^"|"$/g, "") : "";
      if (raw) sendTurn(raw, true);
    }
  });

  fallbackForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = fallbackInput.value.trim();
    if (!text) return;
    fallbackInput.value = "";
    sendTurn(text, false);
  });

  quickYesBtn.addEventListener("click", () => sendTurn("Haan", false));
  quickNoBtn.addEventListener("click", () => sendTurn("Nahi", false));
  confirmYesBtn.addEventListener("click", () => sendTurn("Haan, sahi hai", false));

  downloadPdfBtn.addEventListener("click", () => downloadDocument("pdf"));
  openHtmlBtn.addEventListener("click", () => downloadDocument("html"));

  loadStatusAndSamples();
})();
