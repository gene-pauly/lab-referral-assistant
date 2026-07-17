/*
 * Embedded lab-referral assistant widget (vanilla JS, no build step).
 * Renders inline into #lab-referral-assistant, uploads an image, and consumes
 * the NDJSON live-status stream from POST /api/analyze.
 */
(function () {
  "use strict";

  const STEP_ORDER = ["uploading", "reading", "finding", "pricing", "preparing"];
  const STEP_LABELS = {
    uploading: "Dokumentum feltöltése · Uploading",
    reading: "A beutaló olvasása · Reading referral",
    finding: "Vizsgálatok keresése · Finding tests",
    pricing: "Árak ellenőrzése · Checking prices",
    preparing: "Eredmény összeállítása · Preparing result",
  };

  const root = document.getElementById("lab-referral-assistant");
  if (!root) return;

  let selectedFile = null;

  root.innerHTML = `
    <div class="lra-card">
      <div class="lra-head">
        <span style="font-size:22px">🧪</span>
        <div>
          <div class="lra-title">Labor beutaló asszisztens</div>
          <div class="lra-sub">Töltse fel a beutalót — kép (PNG/JPG) vagy PDF</div>
        </div>
      </div>
      <div class="lra-body">
        <div class="lra-drop" id="lra-drop" tabindex="0" role="button" aria-label="Fájl feltöltése">
          <div class="lra-emoji">📄⬆️</div>
          <p><strong>Húzza ide</strong> a beutalót, vagy kattintson a tallózáshoz</p>
          <small>Támogatott: PNG, JPG, WEBP, PDF · max 15 MB</small>
          <input type="file" id="lra-file" accept="image/png,image/jpeg,image/webp,application/pdf" class="lra-hidden" />
        </div>

        <div id="lra-preview" class="lra-preview lra-hidden">
          <img id="lra-thumb" alt="előnézet" />
          <div>
            <div id="lra-filename" style="font-weight:600"></div>
            <div style="margin-top:10px; display:flex; gap:10px; flex-wrap:wrap">
              <button class="lra-btn" id="lra-analyze">Elemzés · Analyze</button>
              <button class="lra-btn secondary" id="lra-reset">Másik fájl</button>
            </div>
          </div>
        </div>

        <ul class="lra-steps lra-hidden" id="lra-steps"></ul>

        <div id="lra-result" class="lra-hidden"></div>
      </div>
    </div>
  `;

  const $ = (id) => root.querySelector(id);
  const drop = $("#lra-drop");
  const fileInput = $("#lra-file");
  const preview = $("#lra-preview");
  const thumb = $("#lra-thumb");
  const filenameEl = $("#lra-filename");
  const stepsEl = $("#lra-steps");
  const resultEl = $("#lra-result");

  // --- file selection ---
  drop.addEventListener("click", () => fileInput.click());
  drop.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") fileInput.click(); });
  drop.addEventListener("dragover", (e) => { e.preventDefault(); drop.classList.add("drag"); });
  drop.addEventListener("dragleave", () => drop.classList.remove("drag"));
  drop.addEventListener("drop", (e) => {
    e.preventDefault(); drop.classList.remove("drag");
    if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
  });
  fileInput.addEventListener("change", () => { if (fileInput.files.length) handleFile(fileInput.files[0]); });

  function handleFile(f) {
    selectedFile = f;
    filenameEl.textContent = f.name;
    if (f.type.startsWith("image/")) {
      thumb.src = URL.createObjectURL(f);
      thumb.classList.remove("lra-hidden");
    } else {
      thumb.classList.add("lra-hidden");
    }
    drop.classList.add("lra-hidden");
    preview.classList.remove("lra-hidden");
    stepsEl.classList.add("lra-hidden");
    resultEl.classList.add("lra-hidden");
    resultEl.innerHTML = "";
  }

  $("#lra-reset").addEventListener("click", resetAll);
  function resetAll() {
    selectedFile = null;
    fileInput.value = "";
    preview.classList.add("lra-hidden");
    drop.classList.remove("lra-hidden");
    stepsEl.classList.add("lra-hidden");
    resultEl.classList.add("lra-hidden");
    resultEl.innerHTML = "";
  }

  $("#lra-analyze").addEventListener("click", analyze);

  function renderSteps(activeKey, doneKeys) {
    stepsEl.classList.remove("lra-hidden");
    stepsEl.innerHTML = STEP_ORDER.map((k) => {
      const cls = doneKeys.has(k) ? "done" : (k === activeKey ? "active" : "");
      const mark = doneKeys.has(k) ? "✓" : "";
      return `<li class="${cls}"><span class="dot">${mark}</span><span>${STEP_LABELS[k]}</span></li>`;
    }).join("");
  }

  async function analyze() {
    if (!selectedFile) return;
    resultEl.classList.add("lra-hidden");
    resultEl.innerHTML = "";
    const done = new Set();
    renderSteps("uploading", done);

    const form = new FormData();
    form.append("file", selectedFile);

    let resp;
    try {
      resp = await fetch("/api/analyze", { method: "POST", body: form });
    } catch (err) {
      return showError("Hálózati hiba · Network error.");
    }
    if (!resp.ok || !resp.body) return showError("Szerverhiba · Server error.");

    const reader = resp.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done: rdone } = await reader.read();
      if (rdone) break;
      buffer += decoder.decode(value, { stream: true });
      let nl;
      while ((nl = buffer.indexOf("\n")) >= 0) {
        const line = buffer.slice(0, nl).trim();
        buffer = buffer.slice(nl + 1);
        if (!line) continue;
        let msg;
        try { msg = JSON.parse(line); } catch { continue; }
        handleMessage(msg, done);
      }
    }
  }

  function handleMessage(msg, done) {
    if (msg.type === "stage") {
      // mark previous steps done, this one active
      const idx = STEP_ORDER.indexOf(msg.key);
      for (let i = 0; i < idx; i++) done.add(STEP_ORDER[i]);
      renderSteps(msg.key, done);
    } else if (msg.type === "result") {
      STEP_ORDER.forEach((k) => done.add(k));
      renderSteps(null, done);
      renderResult(msg.result);
    } else if (msg.type === "error") {
      showError(msg.message);
    }
  }

  function showError(text) {
    resultEl.classList.remove("lra-hidden");
    resultEl.innerHTML = `<p class="lra-error">⚠️ ${escapeHtml(text)}</p>
      <button class="lra-btn secondary" onclick="location.reload()">Újra</button>`;
  }

  function huf(n) {
    if (n == null) return "—";
    return n.toLocaleString("hu-HU") + " Ft";
  }
  function pct(x) { return Math.round((x || 0) * 100) + "%"; }
  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  function testRow(t) {
    const rule = t.source_rule ? `<span class="badge rule">${escapeHtml(t.source_rule)}</span>` : "";
    return `<tr>
      <td>${escapeHtml(t.official_name)} ${rule}</td>
      <td>${escapeHtml(t.tube || "—")}</td>
      <td>${escapeHtml(t.code || "—")}</td>
      <td class="conf">${pct(t.confidence)}</td>
      <td>${huf(t.price_huf)}</td>
    </tr>`;
  }

  function renderResult(r) {
    resultEl.classList.remove("lra-hidden");
    const chips = [];
    chips.push(`<span class="lra-chip">Típus: ${escapeHtml(r.doc_type)}</span>`);
    chips.push(`<span class="lra-chip">Motor: ${escapeHtml(r.provider)}</span>`);
    chips.push(`<span class="lra-chip ${r.overall_image_quality < 0.6 ? "warn" : "ok"}">Képminőség: ${pct(r.overall_image_quality)}</span>`);
    chips.push(`<span class="lra-chip ok">${r.matched.length} elfogadva</span>`);
    if (r.needs_confirmation.length) chips.push(`<span class="lra-chip warn">${r.needs_confirmation.length} megerősítendő</span>`);
    if (r.requires_human_review) chips.push(`<span class="lra-chip bad">emberi ellenőrzés</span>`);

    let html = `<div class="lra-summary">${chips.join("")}</div>`;
    html += `<div class="lra-note">${escapeHtml(r.message)}</div>`;

    if (r.matched.length) {
      html += `<div class="lra-section-title">Azonosított vizsgálatok · Identified tests</div>`;
      html += tableFor(r.matched);
      html += `<div class="lra-total">Részösszeg · Subtotal: ${huf(r.total_huf)}</div>`;
    }

    if (r.needs_confirmation.length) {
      html += `<div class="lra-section-title">Megerősítésre vár · Please confirm</div>`;
      html += `<div class="lra-note">Ezeket a rendszer nem találja biztosnak. Erősítse meg, vagy töltsön fel élesebb képet.</div>`;
      html += tableFor(r.needs_confirmation);
    }

    if (r.unmatched.length) {
      html += `<div class="lra-section-title">Nem azonosított · Unmatched</div>`;
      html += `<ul>${r.unmatched.map((u) => `<li>${escapeHtml(u)}</li>`).join("")}</ul>`;
    }

    if (r.flags.length) {
      html += `<div class="lra-section-title">Megjegyzések · Notes</div>`;
      html += `<ul>${r.flags.map((f) => `<li>${escapeHtml(f.message)}${f.raw_text ? " — <em>" + escapeHtml(f.raw_text) + "</em>" : ""}</li>`).join("")}</ul>`;
    }

    html += `<div style="margin-top:16px"><button class="lra-btn secondary" id="lra-again">Új beutaló</button></div>`;
    resultEl.innerHTML = html;
    const again = resultEl.querySelector("#lra-again");
    if (again) again.addEventListener("click", resetAll);
  }

  function tableFor(items) {
    return `<div class="lra-tablewrap"><table class="lra-table">
      <thead><tr><th>Vizsgálat</th><th>Cső</th><th>Kód</th><th>Megbízh.</th><th>Ár</th></tr></thead>
      <tbody>${items.map(testRow).join("")}</tbody>
    </table></div>`;
  }

  // provider badge in the demo footer
  fetch("/api/health").then((r) => r.json()).then((h) => {
    const b = document.getElementById("provider-badge");
    if (b) b.textContent = "provider: " + h.provider;
  }).catch(() => {});
})();
