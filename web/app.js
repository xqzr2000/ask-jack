const messagesEl = document.getElementById("messages");
const projectListEl = document.getElementById("project-list");
const formEl = document.getElementById("chat-form");
const inputEl = document.getElementById("prompt-input");
const sendBtn = document.getElementById("send-btn");
const resetBtn = document.getElementById("reset-btn");
const charCountEl = document.getElementById("char-count");
const errorEl = document.getElementById("error-banner");
const providerPill = document.getElementById("provider-pill");
const turnsPill = document.getElementById("turns-pill");
const prefillBanner = document.getElementById("prefill-banner");

let sessionId = null;
let maxChars = 800;
let maxTurns = 12;

function updateCharCount() {
  charCountEl.textContent = `${inputEl.value.length} / ${maxChars}`;
}

function appendMessage(role, text, { assets = [], meta = "" } = {}) {
  const wrap = document.createElement("div");
  wrap.className = `msg msg-${role}`;
  wrap.textContent = text;

  if (assets.length > 0) {
    const grid = document.createElement("div");
    grid.className = "asset-grid";
    for (const asset of assets) {
      const fig = document.createElement("figure");
      fig.className = "asset-card";

      const link = document.createElement("a");
      link.href = asset.url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";

      const img = document.createElement("img");
      img.src = asset.url;
      img.alt = asset.caption || asset.file;
      img.loading = "lazy";
      link.appendChild(img);

      const cap = document.createElement("figcaption");
      cap.textContent = asset.caption || asset.file;

      fig.appendChild(link);
      fig.appendChild(cap);
      grid.appendChild(fig);
    }
    wrap.appendChild(grid);
  }

  if (meta) {
    const metaEl = document.createElement("div");
    metaEl.className = "msg-meta";
    metaEl.textContent = meta;
    wrap.appendChild(metaEl);
  }

  messagesEl.appendChild(wrap);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function renderProjects(projects) {
  projectListEl.innerHTML = "";
  for (const proj of projects) {
    const card = document.createElement("div");
    card.className = "project-card";

    const title = document.createElement("h3");
    title.textContent = proj.title;

    const desc = document.createElement("p");
    desc.textContent = proj.one_liner;

    const links = document.createElement("div");
    links.className = "project-links";
    const a = document.createElement("a");
    a.href = proj.repo_url;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    a.textContent = "View GitHub repo";
    links.appendChild(a);

    const starters = document.createElement("div");
    starters.className = "starter-list";
    for (const q of proj.starter_questions || []) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "starter-btn";
      btn.textContent = q;
      btn.addEventListener("click", () => {
        inputEl.value = q.slice(0, maxChars);
        updateCharCount();
        prefillBanner.classList.add("hidden");
        inputEl.focus();
      });
      starters.appendChild(btn);
    }

    card.appendChild(title);
    card.appendChild(desc);
    card.appendChild(links);
    card.appendChild(starters);
    projectListEl.appendChild(card);
  }
}

function resetChat() {
  sessionId = null;
  messagesEl.innerHTML = "";
  errorEl.textContent = "";
  turnsPill.textContent = `0 / ${maxTurns} turns`;
  appendMessage(
    "assistant",
    "Woof, Jack here: Russell's AI portfolio assistant! Pick a starter question on the left or ask me anything about the showcased projects."
  );
}

async function init() {
  try {
    const res = await fetch("/api/projects");
    const data = await res.json();
    maxChars = data.max_input_chars || 800;
    maxTurns = data.max_turns_per_session || 12;
    inputEl.maxLength = maxChars;
    providerPill.textContent = `${data.provider} · ${data.model}`;
    renderProjects(data.projects || []);
  } catch (err) {
    providerPill.textContent = "offline";
    errorEl.textContent = `Could not load project list: ${err.message}`;
  }

  resetChat();

  // Support ?q=... from GitHub README links by prefilling ONLY (never auto-sending on load)
  const params = new URLSearchParams(window.location.search);
  const prefill = (params.get("q") || "").trim();
  if (prefill) {
    inputEl.value = prefill.slice(0, maxChars);
    prefillBanner.classList.remove("hidden");
    inputEl.focus();
  }
  updateCharCount();
}

formEl.addEventListener("submit", async (e) => {
  e.preventDefault();
  const message = inputEl.value.trim();
  if (!message) return;

  errorEl.textContent = "";
  prefillBanner.classList.add("hidden");
  appendMessage("user", message);
  inputEl.value = "";
  updateCharCount();
  sendBtn.disabled = true;

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, session_id: sessionId }),
    });
    const payload = await res.json();
    if (!res.ok) {
      errorEl.textContent = payload.detail || `Request failed (${res.status})`;
      return;
    }
    sessionId = payload.session_id;
    turnsPill.textContent = `${payload.turns_used} / ${payload.max_turns} turns`;
    const toolNote = payload.tools_used.length
      ? `Tools: ${payload.tools_used.join(", ")}`
      : payload.stop_reason;
    appendMessage("assistant", payload.reply, {
      assets: payload.assets || [],
      meta: `${payload.provider} (${payload.model}) · ${toolNote}`,
    });
  } catch (err) {
    errorEl.textContent = `Network error: ${err.message}`;
  } finally {
    sendBtn.disabled = false;
    inputEl.focus();
  }
});

inputEl.addEventListener("input", updateCharCount);
resetBtn.addEventListener("click", resetChat);

init();
