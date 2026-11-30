/* ==========================================================================
   ShikayatSetu ES-Module Application Controller (web/app.js)
   Zero build step, zero runtime CDN, outlined inline SVG icons only.
   ========================================================================== */

let sessionState = null;
let sampleItems = [];
let rulesDirectory = [];

const statusBadge = document.getElementById("status-badge");
const statusBadgeText = document.getElementById("status-badge-text");
const deleteAllBtn = document.getElementById("delete-all-btn");
const editByVoiceBtn = document.getElementById("edit-by-voice-btn");
const langSelect = document.getElementById("lang-select");
const micBtn = document.getElementById("mic-btn");
const micLabel = document.getElementById("mic-label");
const micWaveform = document.getElementById("mic-waveform");
const ttsEnabled = document.getElementById("tts-enabled");
const unavailableNotice = document.getElementById("speech-unavailable-notice");
const transcriptLog = document.getElementById("transcript-log");
const phasePill = document.getElementById("phase-pill");
const samplesGrid = document.getElementById("samples-grid");

const fallbackForm = document.getElementById("fallback-form");
const fallbackInput = document.getElementById("fallback-input");

const correctionBanner = document.getElementById("correction-banner");
const factsList = document.getElementById("facts-list");

const verdictEmptyState = document.getElementById("verdict-empty-state");
const verdictActiveState = document.getElementById("verdict-active-state");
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
const docReadyChip = document.getElementById("doc-ready-chip");
const docPreviewSummary = document.getElementById("doc-preview-summary");
const downloadPdfBtn = document.getElementById("download-pdf-btn");
const openHtmlBtn = document.getElementById("open-html-btn");

const stepTimeline = document.getElementById("step-timeline");
const timelineStepCaption = document.getElementById("timeline-step-caption");
const fullRulesDirectory = document.getElementById("full-rules-directory");

/* Outlined SVG Icons (Consistent 1.8px stroke, zero emojis) */
const SVG_ICONS = {
  BLOCKED: `<svg class="icon-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><line x1="4.93" y1="4.93" x2="19.07" y2="19.07"></line></svg>`,
  WRONG_FORUM: `<svg class="icon-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"></path><line x1="12" y1="9" x2="12" y2="13"></line><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>`,
  TOO_LATE: `<svg class="icon-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><polyline points="12 6 12 12 16 14"></polyline></svg>`,
  NEED_INFO: `<svg class="icon-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"></circle><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"></path><line x1="12" y1="17" x2="12.01" y2="17"></line></svg>`,
  READY: `<svg class="icon-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg>`,
  EXT_LINK: `<svg class="icon-svg" style="width:14px;height:14px;" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"></path><polyline points="15 3 21 3 21 9"></polyline><line x1="10" y1="14" x2="21" y2="3"></line></svg>`,
};

const VERDICT_META = {
  BLOCKED: { svg: SVG_ICONS.BLOCKED, label: "BLOCKED · MANDATORY STEP SKIPPED" },
  WRONG_FORUM: { svg: SVG_ICONS.WRONG_FORUM, label: "WRONG FORUM · REDIRECTED" },
  TOO_LATE: { svg: SVG_ICONS.TOO_LATE, label: "TOO LATE · LIMITATION EXPIRED" },
  NEED_INFO: { svg: SVG_ICONS.NEED_INFO, label: "NEED INFO · ONE QUESTION NEEDED" },
  READY: { svg: SVG_ICONS.READY, label: "READY TO FILE" },
};

/* View Switching (Workspace, Rules & Sources, Why We Built This) */
function switchView(targetView, highlightRuleId = null) {
  const views = ["workspace", "rules", "why"];
  views.forEach((v) => {
    const el = document.getElementById(`view-${v}`);
    const navBtn = document.getElementById(`nav-btn-${v}`);
    if (el) el.hidden = v !== targetView;
    if (navBtn) navBtn.classList.toggle("active", v === targetView);
  });

  if (targetView === "rules" && highlightRuleId) {
    document.querySelectorAll(".rule-directory-item").forEach((card) => {
      const match = card.getAttribute("data-rule-id") === highlightRuleId;
      card.classList.toggle("highlighted", match);
      if (match) {
        card.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    });
  } else {
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
}

document.querySelectorAll("[data-nav-target]").forEach((el) => {
  el.addEventListener("click", (e) => {
    e.preventDefault();
    const target = el.getAttribute("data-nav-target");
    if (target) switchView(target);
  });
});

/* Voice Controller Setup */
const voice = new window.VoiceController({
  onResult: (spokenText) => {
    sendTurn(spokenText);
  },
  onStateChange: (recording) => {
    if (recording) {
      micBtn.classList.add("recording");
      micBtn.setAttribute("aria-pressed", "true");
      micLabel.textContent = "Listening — press to stop";
      micWaveform.hidden = false;
      phasePill.textContent = "Listening";
    } else {
      micBtn.classList.remove("recording");
      micBtn.setAttribute("aria-pressed", "false");
      micLabel.textContent = "Start speaking";
      micWaveform.hidden = true;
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

/* Initial Data Load (/api/status, /api/samples, /api/rules) */
async function loadInitialData() {
  try {
    const res = await fetch("/api/status");
    if (res.ok) {
      const data = await res.json();
      if (data.mode === "local") {
        statusBadgeText.textContent = "Local mode";
        statusBadge.title = "Cloud keys not set: running local mode";
      } else {
        statusBadgeText.textContent = "Cloud voice on";
        statusBadge.title = "Cloud extractor active + deterministic rules";
      }
    }
  } catch (_) {
    statusBadgeText.textContent = "Local mode";
  }

  try {
    const sRes = await fetch("/api/samples");
    if (sRes.ok) {
      const sData = await sRes.json();
      if (Array.isArray(sData.samples) && sData.samples.length > 0) {
        sampleItems = sData.samples;
      }
    }
  } catch (_) {}

  try {
    const rRes = await fetch("/api/rules");
    if (rRes.ok) {
      const rData = await rRes.json();
      if (Array.isArray(rData.rules)) {
        rulesDirectory = rData.rules;
        renderRulesDirectory(rulesDirectory);
      }
    }
  } catch (_) {}
}

function renderRulesDirectory(rules) {
  if (!fullRulesDirectory) return;
  fullRulesDirectory.innerHTML = "";
  rules.forEach((rule) => {
    const card = document.createElement("article");
    card.className = "rule-directory-item";
    card.setAttribute("data-rule-id", rule.id);

    const verifiedHtml = rule.verified
      ? `<span class="verified-chip">Verified on ${escapeHtml(rule.verified_on || "2026-11-30")}</span>`
      : `<span class="small-status-chip">Not yet verified</span>`;

    const sourceHtml = rule.source_url
      ? `<a href="${escapeHtml(rule.source_url)}" target="_blank" rel="noopener noreferrer" class="source-ext-link">
           <span>Official primary source</span>
           ${SVG_ICONS.EXT_LINK}
         </a>`
      : "";

    card.innerHTML = `
      <div class="rule-dir-header">
        <div class="rule-dir-left">
          <span class="rule-id-chip">${escapeHtml(rule.id)}</span>
          <span class="domain-pill">${escapeHtml(rule.domain || "")}</span>
        </div>
        ${verifiedHtml}
      </div>
      <p class="rule-dir-text">${escapeHtml(rule.text || "")}</p>
      <div>${sourceHtml}</div>
    `;
    fullRulesDirectory.appendChild(card);
  });
}

/* Turn Pipeline */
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

function updateTimelineState(phase, verdictStatus, hasDomain) {
  if (!stepTimeline) return;
  const items = stepTimeline.querySelectorAll(".timeline-item");
  let activeIndex = 0;

  if (!hasDomain) {
    activeIndex = 0;
    timelineStepCaption.textContent = "Step 1 of 4";
  } else if (verdictStatus === "NEED_INFO") {
    activeIndex = 1;
    timelineStepCaption.textContent = "Step 2 of 4";
  } else if (phase === "confirm") {
    activeIndex = 2;
    timelineStepCaption.textContent = "Step 3 of 4";
  } else {
    activeIndex = 3;
    timelineStepCaption.textContent = "Step 4 of 4";
  }

  items.forEach((li, idx) => {
    li.classList.toggle("done", idx < activeIndex);
    li.classList.toggle("current", idx === activeIndex);
  });
}

function renderTurn(turnData) {
  const { state, facts, verdict, next_question, readback, phase } = turnData;

  // 1. Update Phase Pill & Transcript Log
  const phaseLabels = {
    intake: "Intake",
    follow_up: "Follow-up question",
    confirm: "Confirm details",
    complete: "Verdict ready",
  };
  phasePill.textContent = phaseLabels[phase] || "Active";

  if (Array.isArray(state.transcripts) && state.transcripts.length > 0) {
    transcriptLog.innerHTML = "";
    state.transcripts.forEach((ut) => {
      const div = document.createElement("div");
      div.className = "utterance-entry";
      div.textContent = `"${ut}"`;
      transcriptLog.appendChild(div);
    });
  }

  // 2. Render Self-Correction Notice & Sidebar Facts Table
  if (Array.isArray(state.corrections) && state.corrections.length > 0) {
    const latest = state.corrections[state.corrections.length - 1];
    correctionBanner.hidden = false;
    correctionBanner.innerHTML =
      `<strong>Corrected by voice (${escapeHtml(latest.slot)}):</strong> ` +
      `<span class="fact-strike tabular-nums">${escapeHtml(String(latest.previous_value))}</span> ` +
      `<strong class="tabular-nums">${escapeHtml(String(latest.corrected_value))}</strong> ` +
      `<span>("${escapeHtml(latest.marker)}")</span>`;
  } else {
    correctionBanner.hidden = true;
    correctionBanner.innerHTML = "";
  }

  if (!Array.isArray(facts) || facts.length === 0) {
    factsList.innerHTML =
      '<p class="sidebar-empty-note">Amounts, dates, opposite party, and prior complaint status will appear here as you speak.</p>';
  } else {
    factsList.innerHTML = "";
    facts.forEach((f) => {
      const row = document.createElement("div");
      row.className = "fact-item-row";
      const confClass =
        f.confidence === "high"
          ? "conf-high"
          : f.confidence === "medium"
          ? "conf-medium"
          : "conf-low";

      const strikeHtml =
        f.corrected_from !== null && f.corrected_from !== undefined
          ? `<span class="fact-strike tabular-nums">${escapeHtml(String(f.corrected_from))}</span>`
          : "";

      row.innerHTML = `
        <div>
          <span class="fact-item-label">${escapeHtml(f.label)}</span>
          <span class="fact-item-value tabular-nums">${strikeHtml}${escapeHtml(f.formatted_value)}</span>
        </div>
        <span class="conf-tag ${confClass}">${escapeHtml(f.confidence)}</span>
      `;
      factsList.appendChild(row);
    });
  }

  // 3. Render Verdict Card (Colour + Outlined SVG Icon + Text + Linked Rule Chips)
  verdictEmptyState.hidden = true;
  verdictActiveState.hidden = false;

  const meta = VERDICT_META[verdict.status] || { svg: SVG_ICONS.NEED_INFO, label: verdict.status };
  verdictBadge.className = `verdict-status-chip status-${verdict.status}`;
  verdictBadge.innerHTML = `
    <span class="verdict-icon" aria-hidden="true">${meta.svg}</span>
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

  // Spoken Follow-Up or Read-Back Confirmation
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
  } else {
    nextStepsList.innerHTML = "";
  }

  if (Array.isArray(verdict.reasons) && verdict.reasons.length > 0) {
    rulesList.innerHTML = "";
    verdict.reasons.forEach((r) => {
      const item = document.createElement("div");
      item.className = "rule-citation-row rule-item";
      const verifiedTag = r.verified
        ? `<span class="verified-chip">Verified ${escapeHtml(r.verified_on || "2026-11-30")}</span>`
        : "";
      item.innerHTML = `
        <div class="rule-citation-top">
          <button type="button" class="rule-id-chip" data-jump-rule="${escapeHtml(r.rule_id)}" title="View source in Rules and sources">
            <span>${escapeHtml(r.rule_id)}</span>
          </button>
          ${verifiedTag}
        </div>
        <div>${escapeHtml(r.text)}</div>
      `;
      rulesList.appendChild(item);
    });

    rulesList.querySelectorAll("[data-jump-rule]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const rId = btn.getAttribute("data-jump-rule");
        switchView("rules", rId);
      });
    });
  } else {
    rulesList.innerHTML = '<p class="sidebar-empty-note">Applicable rules will appear here once domain facts are provided.</p>';
  }

  // 4. Update Vertical Step Timeline & Document Card
  const hasDomain = state.domain && state.domain !== "unknown";
  updateTimelineState(phase, verdict.status, hasDomain);

  if (hasDomain) {
    docActions.hidden = false;
    docReadyChip.textContent = "Ready";
    docReadyChip.className = "small-status-chip ready";
    if (state.domain !== "consumer" && verdict.status === "BLOCKED") {
      docPreviewSummary.textContent =
        "Step-1 Formal Grievance Letter + Date-Stamped 30-Day Escalation Reminder ready to download in English.";
    } else if (state.domain === "consumer" || verdict.forum.includes("Commission")) {
      docPreviewSummary.textContent =
        `Pre-Litigation Legal Notice + ${verdict.forum} Complaint Draft + e-Daakhil Evidence Checklist ready.`;
    } else {
      docPreviewSummary.textContent =
        `${verdict.forum} Complaint Draft + Statutory Non-Pendency Declaration ready in English.`;
    }
  } else {
    docActions.hidden = true;
    docReadyChip.textContent = "Waiting";
    docReadyChip.className = "small-status-chip";
  }

  // 5. Speak reply aloud if TTS enabled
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
  phasePill.textContent = "Ready to listen";
  transcriptLog.innerHTML =
    '<p class="transcript-empty">Your spoken words will appear here. If you misstate an amount or date, correct yourself naturally in the same breath.</p>';
  correctionBanner.hidden = true;
  factsList.innerHTML =
    '<p class="sidebar-empty-note">Amounts, dates, opposite party, and prior complaint status will appear here as you speak.</p>';
  verdictEmptyState.hidden = false;
  verdictActiveState.hidden = true;
  docActions.hidden = true;
  docReadyChip.textContent = "Waiting";
  docReadyChip.className = "small-status-chip";
  docPreviewSummary.textContent =
    "Your tailored English filing packet (Step-1 grievance letter, Ombudsman draft, or Consumer Commission complaint + legal notice) becomes available once domain facts are captured.";
  updateTimelineState("intake", "NEED_INFO", false);
}

function escapeHtml(str) {
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

/* Event Listeners */
micBtn.addEventListener("click", () => {
  voice.toggle(langSelect.value);
});

if (editByVoiceBtn) {
  editByVoiceBtn.addEventListener("click", () => {
    if (voice.isSupported()) {
      voice.toggle(langSelect.value);
    } else {
      const details = document.querySelector(".keyboard-fallback-details");
      if (details) details.open = true;
      if (fallbackInput) fallbackInput.focus();
    }
  });
}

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

/* Expose helper for Playwright visual verification & interim transcript streaming */
window.__showInterimTranscript = function (text) {
  if (transcriptLog) {
    transcriptLog.innerHTML = `<div class="utterance-entry utterance-interim">Listening: "${escapeHtml(text)}..."</div>`;
  }
};
window.__switchView = switchView;

loadInitialData();
