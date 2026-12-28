import { findCard } from "./match.js";

const brandHomeBtn = document.getElementById("brand-home-btn");
const providerPill = document.getElementById("provider-pill");
const turnsPill = document.getElementById("turns-pill");
const homeView = document.getElementById("home-view");
const floatingCardsEl = document.getElementById("floating-cards");
const projectShelfEl = document.getElementById("project-shelf");
const spotlightView = document.getElementById("spotlight-view");
const spotlightStage = document.getElementById("spotlight-stage");
const backToCardsBtn = document.getElementById("back-to-cards-btn");
const historyControls = document.getElementById("history-controls");
const prevCardBtn = document.getElementById("prev-card-btn");
const nextCardBtn = document.getElementById("next-card-btn");
const historyCounter = document.getElementById("history-counter");
const globalErrorEl = document.getElementById("global-error");

const composerBackdrop = document.getElementById("composer-backdrop");
const jackDock = document.getElementById("jack-dock");
const jackFab = document.getElementById("jack-fab");
const composerSheet = document.getElementById("composer-sheet");
const closeComposerBtn = document.getElementById("close-composer-btn");
const prefillHint = document.getElementById("prefill-hint");
const inputEl = document.getElementById("prompt-input");
const charCountEl = document.getElementById("char-count");
const composerErrorEl = document.getElementById("composer-error");
const sendBtn = document.getElementById("send-btn");

const lightbox = document.getElementById("lightbox");
const lightboxImg = document.getElementById("lightbox-img");
const lightboxCaption = document.getElementById("lightbox-caption");
const lightboxOpenRaw = document.getElementById("lightbox-open-raw");
const lightboxClose = document.getElementById("lightbox-close");

const openBoardBtn = document.getElementById("open-board-btn");
const boardModal = document.getElementById("board-modal");
const boardCloseBtn = document.getElementById("board-close-btn");
const boardForm = document.getElementById("board-form");
const boardNameEl = document.getElementById("board-name");
const boardContactEl = document.getElementById("board-contact");
const boardMessageEl = document.getElementById("board-message");
const boardWebsiteEl = document.getElementById("board-website");
const boardPrivateEl = document.getElementById("board-private");
const boardSubmitBtn = document.getElementById("board-submit-btn");
const boardStatusMsg = document.getElementById("board-status-msg");
const publicNotesCountEl = document.getElementById("public-notes-count");
const publicNotesListEl = document.getElementById("public-notes-list");

const ownerToggleBtn = document.getElementById("owner-toggle-btn");
const ownerPanel = document.getElementById("owner-panel");
const ownerLoginForm = document.getElementById("owner-login-form");
const ownerTokenInput = document.getElementById("owner-token-input");
const ownerLogoutBtn = document.getElementById("owner-logout-btn");
const ownerErrorEl = document.getElementById("owner-error");
const ownerCountsEl = document.getElementById("owner-counts");
const ownerNotesListEl = document.getElementById("owner-notes-list");

const isStaticSite = document.body.dataset.askJackMode === "static";
const jackIconSrc = isStaticSite ? "./jack-icon.png" : "/static/jack-icon.png";

let sessionId = null;
let maxChars = 800;
let maxTurns = 12;
let inFlight = false;
let historyItems = [];
let activeHistoryIdx = -1;
let ownerToken = sessionStorage.getItem("ask_jack_admin_token") || "";
let staticBundle = null;

/* ---------- Safe Inline Markdown Renderer (no raw ** or unsafe HTML) ---------- */

function appendInlineMarkdown(parent, text) {
  const tokenRe = /(\*\*[^*]+\*\*|`[^`]+`|\[([^\]]+)\]\((https?:\/\/[^\s)]+)\))/g;
  let lastIndex = 0;
  let match;
  while ((match = tokenRe.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parent.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
    }
    const token = match[0];
    if (token.startsWith("**") && token.endsWith("**")) {
      const strong = document.createElement("strong");
      strong.textContent = token.slice(2, -2);
      parent.appendChild(strong);
    } else if (token.startsWith("`") && token.endsWith("`")) {
      const code = document.createElement("code");
      code.textContent = token.slice(1, -1);
      parent.appendChild(code);
    } else if (match[2] && match[3]) {
      const a = document.createElement("a");
      a.href = match[3];
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      a.className = "inline-link";
      a.textContent = match[2];
      parent.appendChild(a);
    }
    lastIndex = tokenRe.lastIndex;
  }
  if (lastIndex < text.length) {
    parent.appendChild(document.createTextNode(text.slice(lastIndex)));
  }
}

function renderRichBlocks(container, markdownText) {
  const lines = String(markdownText || "").split(/\r?\n/);
  let currentUl = null;
  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (!line) {
      currentUl = null;
      continue;
    }
    if (line.startsWith("- ") || line.startsWith("* ")) {
      if (!currentUl) {
        currentUl = document.createElement("ul");
        container.appendChild(currentUl);
      }
      const li = document.createElement("li");
      appendInlineMarkdown(li, line.slice(2).trim());
      currentUl.appendChild(li);
    } else {
      currentUl = null;
      const p = document.createElement("p");
      appendInlineMarkdown(p, line);
      container.appendChild(p);
    }
  }
}

/* ---------- Morphing Floating Jack Composer ---------- */

function updateCharCount() {
  charCountEl.textContent = `${inputEl.value.length} / ${maxChars}`;
}

function openComposer({ prefill = null, showHint = false } = {}) {
  composerErrorEl.textContent = "";
  if (prefill !== null) {
    inputEl.value = prefill.slice(0, maxChars);
  }
  updateCharCount();
  prefillHint.classList.toggle("hidden", !showHint);
  jackFab.classList.add("hidden");
  jackFab.setAttribute("aria-expanded", "true");
  composerSheet.classList.remove("hidden");
  jackDock.classList.add("is-open");
  composerBackdrop.classList.remove("hidden");

  requestAnimationFrame(() => {
    inputEl.focus();
    const end = inputEl.value.length;
    inputEl.setSelectionRange(end, end);
  });
}

function closeComposer() {
  composerSheet.classList.add("hidden");
  composerBackdrop.classList.add("hidden");
  jackDock.classList.remove("is-open");
  jackFab.classList.remove("hidden");
  jackFab.setAttribute("aria-expanded", "false");
  prefillHint.classList.add("hidden");
  composerErrorEl.textContent = "";
}

function setGlobalError(msg) {
  if (!msg) {
    globalErrorEl.classList.add("hidden");
    globalErrorEl.textContent = "";
    return;
  }
  globalErrorEl.textContent = msg;
  globalErrorEl.classList.remove("hidden");
}

/* ---------- Lightbox ---------- */

function openLightbox(asset) {
  lightboxImg.src = asset.url;
  lightboxImg.alt = asset.caption || asset.file || "Project visual";
  lightboxCaption.textContent = asset.caption || asset.file || "";
  lightboxOpenRaw.href = asset.url;
  lightbox.classList.remove("hidden");
  lightboxClose.focus();
}

function closeLightbox() {
  lightbox.classList.add("hidden");
  lightboxImg.src = "";
}

/* ---------- Landing Floating Cards & Repo Shelf ---------- */

function renderHome(projects) {
  floatingCardsEl.innerHTML = "";
  projectShelfEl.innerHTML = "";

  // Round-robin starter cards across projects so visitors see every showcased repo above the fold
  const maxStarters = Math.max(0, ...projects.map((p) => (p.starter_questions || []).length));
  for (let idx = 0; idx < maxStarters; idx += 1) {
    for (const proj of projects) {
      const questions = proj.starter_questions || [];
      if (idx >= questions.length) continue;
      const question = questions[idx];

      const card = document.createElement("button");
      card.type = "button";
      card.className = "starter-card";

      const top = document.createElement("div");
      top.className = "starter-card-top";

      const tag = document.createElement("span");
      tag.className = "starter-project-tag";
      tag.textContent = proj.title;
      top.appendChild(tag);

      const previewAsset = (proj.assets || [])[idx] || proj.hero_asset;
      if (previewAsset && previewAsset.url) {
        const thumb = document.createElement("img");
        thumb.className = "starter-thumb";
        thumb.src = previewAsset.url;
        thumb.alt = "";
        thumb.loading = "lazy";
        top.appendChild(thumb);
      }

      const qEl = document.createElement("div");
      qEl.className = "starter-question";
      qEl.textContent = question;

      const cta = document.createElement("span");
      cta.className = "starter-cta";
      cta.textContent = "Ask Jack \u2192";

      card.appendChild(top);
      card.appendChild(qEl);
      card.appendChild(cta);

      card.addEventListener("click", () => {
        openComposer({ prefill: question, showHint: true });
      });

      floatingCardsEl.appendChild(card);
    }
  }

  for (const proj of projects) {
    const repoCard = document.createElement("article");
    repoCard.className = "repo-card";

    if (proj.hero_asset && proj.hero_asset.url) {
      const media = document.createElement("div");
      media.className = "repo-card-media";
      const img = document.createElement("img");
      img.src = proj.hero_asset.url;
      img.alt = proj.title;
      img.loading = "lazy";
      media.appendChild(img);
      repoCard.appendChild(media);
    }

    const body = document.createElement("div");
    body.className = "repo-card-body";

    const h3 = document.createElement("h3");
    h3.textContent = proj.title;
    const p = document.createElement("p");
    p.textContent = proj.one_liner;

    const links = document.createElement("div");
    links.className = "repo-card-links";

    const repoLink = document.createElement("a");
    repoLink.className = "inline-link";
    repoLink.href = proj.repo_url;
    repoLink.target = "_blank";
    repoLink.rel = "noopener noreferrer";
    repoLink.textContent = "Open GitHub repo \u2197";
    links.appendChild(repoLink);

    if (proj.reflection_url) {
      const refLink = document.createElement("a");
      refLink.className = "inline-link";
      refLink.href = proj.reflection_url;
      refLink.target = "_blank";
      refLink.rel = "noopener noreferrer";
      refLink.textContent = "Project reflection \u2197";
      links.appendChild(refLink);
    }

    body.appendChild(h3);
    body.appendChild(p);
    body.appendChild(links);
    repoCard.appendChild(body);
    projectShelfEl.appendChild(repoCard);
  }
}

/* ---------- Spotlight View Rendering ---------- */

function showHomeView() {
  spotlightView.classList.add("hidden");
  homeView.classList.remove("hidden");
  setGlobalError("");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function updateHistoryControls() {
  if (historyItems.length <= 1) {
    historyControls.classList.add("hidden");
    return;
  }
  historyControls.classList.remove("hidden");
  historyCounter.textContent = `${activeHistoryIdx + 1} / ${historyItems.length}`;
  prevCardBtn.disabled = activeHistoryIdx <= 0;
  nextCardBtn.disabled = activeHistoryIdx >= historyItems.length - 1;
}

function showThinkingSpotlight(question) {
  homeView.classList.add("hidden");
  spotlightView.classList.remove("hidden");
  setGlobalError("");

  spotlightStage.innerHTML = "";
  const card = document.createElement("article");
  card.className = "spotlight-card thinking-card";

  const avatar = document.createElement("div");
  avatar.className = "thinking-avatar";
  const img = document.createElement("img");
  img.src = jackIconSrc;
  img.alt = "Jack thinking";
  avatar.appendChild(img);

  const copy = document.createElement("div");
  copy.className = "thinking-copy";
  const h2 = document.createElement("h2");
  h2.textContent = "Jack is checking the project notes...";
  const p = document.createElement("p");
  p.textContent = question;
  copy.appendChild(h2);
  copy.appendChild(p);

  card.appendChild(avatar);
  card.appendChild(copy);
  spotlightStage.appendChild(card);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function renderSpotlightItem(item) {
  homeView.classList.add("hidden");
  spotlightView.classList.remove("hidden");
  updateHistoryControls();

  const { question, payload } = item;
  const cardData = payload.card || {
    headline: payload.reply || "",
    metrics: [],
    bullets: [],
    details: "",
    spotlight_assets: payload.assets || [],
    all_assets: payload.assets || [],
    follow_ups: [],
  };

  spotlightStage.innerHTML = "";
  const article = document.createElement("article");
  article.className = "spotlight-card";

  // 1. Visitor's question echo
  const qBar = document.createElement("div");
  qBar.className = "spotlight-question-bar";
  const qPrefix = document.createElement("span");
  qPrefix.textContent = "Asked:";
  const qStrong = document.createElement("strong");
  qStrong.textContent = question;
  qBar.appendChild(qPrefix);
  qBar.appendChild(qStrong);
  article.appendChild(qBar);

  // Say so when the visitor's own words were matched to a ready-made card
  if (payload.closest_question) {
    const note = document.createElement("p");
    note.className = "closest-note";
    note.textContent = "Woof, here's the closest card I have: ";
    const matched = document.createElement("strong");
    matched.textContent = payload.closest_question;
    note.appendChild(matched);
    article.appendChild(note);
  }

  // 2. Project header + direct GitHub repo CTA
  if (cardData.project_title || cardData.repo_url) {
    const headerRow = document.createElement("div");
    headerRow.className = "spotlight-header-row";

    if (cardData.project_title) {
      const badge = document.createElement("span");
      badge.className = "project-badge";
      badge.textContent = cardData.project_title;
      headerRow.appendChild(badge);
    }

    const ctaGroup = document.createElement("div");
    ctaGroup.className = "repo-cta-group";
    if (cardData.repo_url) {
      const repoBtn = document.createElement("a");
      repoBtn.className = "repo-cta-btn";
      repoBtn.href = cardData.repo_url;
      repoBtn.target = "_blank";
      repoBtn.rel = "noopener noreferrer";
      repoBtn.textContent = "Read full repo on GitHub \u2197";
      ctaGroup.appendChild(repoBtn);
    }
    if (cardData.reflection_url) {
      const refBtn = document.createElement("a");
      refBtn.className = "repo-cta-btn repo-cta-secondary";
      refBtn.href = cardData.reflection_url;
      refBtn.target = "_blank";
      refBtn.rel = "noopener noreferrer";
      refBtn.textContent = "Reflection \u2197";
      ctaGroup.appendChild(refBtn);
    }
    if (ctaGroup.childElementCount > 0) {
      headerRow.appendChild(ctaGroup);
    }
    article.appendChild(headerRow);
  }

  // 3. Punchy 1-line verdict headline
  const headline = document.createElement("h2");
  headline.className = "spotlight-headline";
  appendInlineMarkdown(headline, cardData.headline || "Portfolio highlight");
  article.appendChild(headline);

  // 4. Key verified metrics strip (0 to 3 items)
  const metrics = cardData.metrics || [];
  if (metrics.length > 0) {
    const strip = document.createElement("div");
    strip.className = "metrics-strip";
    for (const m of metrics) {
      const pill = document.createElement("div");
      pill.className = "metric-pill";
      const val = document.createElement("span");
      val.className = "metric-value";
      val.textContent = m.value;
      const lbl = document.createElement("span");
      lbl.className = "metric-label";
      lbl.textContent = m.label;
      pill.appendChild(val);
      pill.appendChild(lbl);
      strip.appendChild(pill);
    }
    article.appendChild(strip);
  }

  // 5. Selective Visual Spotlight (1 to 2 relevant assets only)
  const spotlightAssets = cardData.spotlight_assets || [];
  if (spotlightAssets.length > 0) {
    const visualsWrap = document.createElement("div");
    visualsWrap.className = "spotlight-visuals";
    for (const asset of spotlightAssets) {
      const fig = document.createElement("figure");
      fig.className = "visual-frame";

      const trigger = document.createElement("button");
      trigger.type = "button";
      trigger.className = "visual-trigger";
      trigger.setAttribute("aria-label", `Inspect ${asset.caption || asset.file}`);
      trigger.addEventListener("click", () => openLightbox(asset));

      const img = document.createElement("img");
      img.src = asset.url;
      img.alt = asset.file || "Project figure";
      img.loading = "lazy";
      trigger.appendChild(img);

      const hint = document.createElement("span");
      hint.className = "visual-zoom-hint";
      hint.textContent = "Tap to expand";
      trigger.appendChild(hint);

      const cap = document.createElement("figcaption");
      cap.textContent = asset.caption || asset.file;

      fig.appendChild(trigger);
      fig.appendChild(cap);
      visualsWrap.appendChild(fig);
    }
    article.appendChild(visualsWrap);
  }

  // 6. Crisp takeaway bullets (2 to 3 scannable lines)
  const bullets = cardData.bullets || [];
  if (bullets.length > 0) {
    const ul = document.createElement("ul");
    ul.className = "takeaway-list";
    for (const b of bullets) {
      const li = document.createElement("li");
      appendInlineMarkdown(li, b);
      ul.appendChild(li);
    }
    article.appendChild(ul);
  }

  // 6b. Optional Spotlight action button (e.g., Open Message Board from Contact or Off-topic card)
  if (cardData.action && cardData.action.type === "open_board") {
    const actionRow = document.createElement("div");
    actionRow.className = "spotlight-action-row";
    const actionBtn = document.createElement("button");
    actionBtn.type = "button";
    actionBtn.className = "spotlight-action-btn";
    actionBtn.textContent = cardData.action.label || "Open Message Board";
    actionBtn.addEventListener("click", () => openBoardModal());
    actionRow.appendChild(actionBtn);
    article.appendChild(actionRow);
  }

  // 7. Progressive-disclosure drawer: Details & caveats
  if (cardData.details && cardData.details.trim()) {
    const detailsEl = document.createElement("details");
    detailsEl.className = "drawer";
    const summary = document.createElement("summary");
    summary.textContent = "Details, setup nuances & honest caveats";
    const body = document.createElement("div");
    body.className = "drawer-body";
    renderRichBlocks(body, cardData.details);
    detailsEl.appendChild(summary);
    detailsEl.appendChild(body);
    article.appendChild(detailsEl);
  }

  // 8. Optional drawer for remaining verified visuals
  const allAssets = cardData.all_assets || [];
  if (allAssets.length > spotlightAssets.length) {
    const galleryEl = document.createElement("details");
    galleryEl.className = "drawer";
    const summary = document.createElement("summary");
    summary.textContent = `Browse all ${allAssets.length} verified visuals`;
    const body = document.createElement("div");
    body.className = "drawer-body";

    const grid = document.createElement("div");
    grid.className = "gallery-grid";
    for (const asset of allAssets) {
      const fig = document.createElement("figure");
      fig.className = "gallery-thumb";
      const btn = document.createElement("button");
      btn.type = "button";
      btn.addEventListener("click", () => openLightbox(asset));
      const img = document.createElement("img");
      img.src = asset.url;
      img.alt = asset.file || "Visual";
      img.loading = "lazy";
      btn.appendChild(img);
      const cap = document.createElement("figcaption");
      cap.textContent = asset.caption || asset.file;
      fig.appendChild(btn);
      fig.appendChild(cap);
      grid.appendChild(fig);
    }
    body.appendChild(grid);
    galleryEl.appendChild(summary);
    galleryEl.appendChild(body);
    article.appendChild(galleryEl);
  }

  // 9. Contextual Follow-up Chips (open Jack composer prefilled for Send / Enter)
  const followUps = cardData.follow_ups || [];
  if (followUps.length > 0) {
    const block = document.createElement("div");
    block.className = "followups-block";

    const label = document.createElement("span");
    label.className = "followups-label";
    label.textContent = cardData.follow_ups_label || "Keep exploring";

    const row = document.createElement("div");
    row.className = "followups-row";
    for (const q of followUps) {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "followup-chip";
      chip.textContent = q;
      chip.addEventListener("click", () => {
        openComposer({ prefill: q, showHint: true });
      });
      row.appendChild(chip);
    }

    block.appendChild(label);
    block.appendChild(row);
    article.appendChild(block);
  }

  // 10. Quiet metadata line (with measured latency and cache indicator)
  const footer = document.createElement("div");
  footer.className = "spotlight-meta-footer";
  const toolNote =
    payload.tools_used && payload.tools_used.length
      ? `Checked: ${payload.tools_used.join(", ")}`
      : payload.stop_reason;
  const effortSuffix = payload.reasoning_effort ? ` \u00b7 ${payload.reasoning_effort}` : "";
  const latencyMs = Number(payload.latency_ms || 0);
  const timingText =
    latencyMs >= 1000 ? `${(latencyMs / 1000).toFixed(1)} s` : `${Math.max(1, latencyMs)} ms`;

  const left = document.createElement("span");
  left.textContent = `${payload.provider} (${payload.model}${effortSuffix}) \u00b7 ${toolNote}`;
  footer.appendChild(left);

  const right = document.createElement("span");
  right.className = payload.cached ? "cache-pill" : "";
  right.textContent = payload.cached
    ? `Instant cache \u00b7 ${timingText}`
    : `Answered in ${timingText}`;
  footer.appendChild(right);
  article.appendChild(footer);

  spotlightStage.appendChild(article);
  window.scrollTo({ top: 0, behavior: "smooth" });
}

/* ---------- Moderated Public Message Board & Owner Review ---------- */

function formatNoteDate(isoString) {
  try {
    const d = new Date(isoString);
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
  } catch {
    return isoString || "";
  }
}

function renderPublicNotes(messages) {
  publicNotesCountEl.textContent = String(messages.length);
  publicNotesListEl.innerHTML = "";

  if (!messages.length) {
    const empty = document.createElement("p");
    empty.className = "note-empty";
    empty.textContent = "No approved public notes yet. Leave the first one above!";
    publicNotesListEl.appendChild(empty);
    return;
  }

  for (const item of messages) {
    const card = document.createElement("article");
    card.className = "note-card";

    const head = document.createElement("div");
    head.className = "note-card-head";

    const author = document.createElement("span");
    author.className = "note-author";
    author.textContent = item.name;

    const date = document.createElement("span");
    date.className = "note-date";
    date.textContent = formatNoteDate(item.created_at);

    head.appendChild(author);
    head.appendChild(date);

    const body = document.createElement("p");
    body.className = "note-body";
    body.textContent = item.message;

    card.appendChild(head);
    card.appendChild(body);
    publicNotesListEl.appendChild(card);
  }
}

async function loadPublicNotes() {
  try {
    const res = await fetch("/api/messages");
    const data = await res.json();
    renderPublicNotes(data.messages || []);
  } catch {
    publicNotesListEl.innerHTML = "";
    const err = document.createElement("p");
    err.className = "note-empty";
    err.textContent = "Could not load Message Board right now.";
    publicNotesListEl.appendChild(err);
  }
}

function renderOwnerNotes(data) {
  const counts = data.counts || {};
  ownerCountsEl.innerHTML = "";
  const badges = [
    `Pending: ${counts.pending || 0}`,
    `Approved: ${counts.approved || 0}`,
    `Private: ${counts.private || 0}`,
    `Hidden: ${counts.hidden || 0}`,
  ];
  for (const text of badges) {
    const chip = document.createElement("span");
    chip.className = "meta-chip";
    chip.textContent = text;
    ownerCountsEl.appendChild(chip);
  }
  ownerCountsEl.classList.remove("hidden");

  const items = data.messages || [];
  ownerNotesListEl.innerHTML = "";
  if (!items.length) {
    const empty = document.createElement("p");
    empty.className = "note-empty";
    empty.textContent = "No notes submitted yet.";
    ownerNotesListEl.appendChild(empty);
    return;
  }

  for (const item of items) {
    const card = document.createElement("article");
    card.className = "note-card";

    const head = document.createElement("div");
    head.className = "note-card-head";

    const author = document.createElement("span");
    author.className = "note-author";
    author.textContent = `${item.name} (${item.is_private ? "private" : item.status})`;

    const date = document.createElement("span");
    date.className = "note-date";
    date.textContent = formatNoteDate(item.created_at);

    head.appendChild(author);
    head.appendChild(date);

    const body = document.createElement("p");
    body.className = "note-body";
    body.textContent = item.message;

    const meta = document.createElement("div");
    meta.className = "note-admin-meta";

    const contactLine = document.createElement("span");
    contactLine.textContent = item.contact
      ? `Private reply contact: ${item.contact}`
      : "No reply contact left.";
    meta.appendChild(contactLine);

    const actions = document.createElement("div");
    actions.className = "note-admin-actions";

    if (!item.is_private && item.status !== "approved") {
      const approveBtn = document.createElement("button");
      approveBtn.type = "button";
      approveBtn.className = "admin-action-btn admin-action-approve";
      approveBtn.textContent = "Approve public";
      approveBtn.addEventListener("click", () => updateMessageStatus(item.id, "approved"));
      actions.appendChild(approveBtn);
    }

    if (item.status !== "hidden") {
      const hideBtn = document.createElement("button");
      hideBtn.type = "button";
      hideBtn.className = "admin-action-btn";
      hideBtn.textContent = "Hide";
      hideBtn.addEventListener("click", () => updateMessageStatus(item.id, "hidden"));
      actions.appendChild(hideBtn);
    }

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "admin-action-btn admin-action-delete";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", () => deleteMessage(item.id));
    actions.appendChild(delBtn);

    meta.appendChild(actions);
    card.appendChild(head);
    card.appendChild(body);
    card.appendChild(meta);
    ownerNotesListEl.appendChild(card);
  }
}

async function loadOwnerNotes() {
  ownerErrorEl.textContent = "";
  if (!ownerToken) return;
  try {
    const res = await fetch("/api/admin/messages", {
      headers: { Authorization: `Bearer ${ownerToken}` },
    });
    const data = await res.json();
    if (!res.ok) {
      ownerErrorEl.textContent = data.detail || `Auth failed (${res.status})`;
      if (res.status === 401 || res.status === 403) {
        ownerToken = "";
        sessionStorage.removeItem("ask_jack_admin_token");
        ownerLogoutBtn.classList.add("hidden");
        ownerCountsEl.classList.add("hidden");
        ownerNotesListEl.innerHTML = "";
      }
      return;
    }
    ownerLogoutBtn.classList.remove("hidden");
    renderOwnerNotes(data);
  } catch (err) {
    ownerErrorEl.textContent = `Could not load owner inbox: ${err.message}`;
  }
}

async function updateMessageStatus(id, status) {
  if (!ownerToken) return;
  const res = await fetch(`/api/admin/messages/${encodeURIComponent(id)}/status`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${ownerToken}`,
    },
    body: JSON.stringify({ status }),
  });
  if (res.ok) {
    await Promise.all([loadPublicNotes(), loadOwnerNotes()]);
  }
}

async function deleteMessage(id) {
  if (!ownerToken) return;
  const res = await fetch(`/api/admin/messages/${encodeURIComponent(id)}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${ownerToken}` },
  });
  if (res.ok) {
    await Promise.all([loadPublicNotes(), loadOwnerNotes()]);
  }
}

function renderStaticBoardNotice() {
  boardForm.classList.add("hidden");
  const ownerSection = ownerToggleBtn.closest(".owner-section");
  if (ownerSection) ownerSection.classList.add("hidden");
  const listHead = document.querySelector(".board-section-head");
  if (listHead) listHead.classList.add("hidden");
  const intro = document.getElementById("board-intro");
  if (intro) intro.textContent = "Reach Russell through GitHub.";

  const profileUrl = (staticBundle && staticBundle.github_profile_url) || "https://github.com/xqzr2000";
  const discUrl = (staticBundle && staticBundle.github_discussions_url) || "https://github.com/xqzr2000/ask-jack/issues/new";

  publicNotesListEl.innerHTML = "";
  const card = document.createElement("article");
  card.className = "note-card";

  const title = document.createElement("div");
  title.className = "note-author";
  title.style.marginBottom = "8px";
  title.textContent = "Open a GitHub issue";

  const p = document.createElement("p");
  p.className = "note-body";
  p.style.marginBottom = "14px";
  p.textContent =
    "Ask a question, leave feedback, or start a conversation. Issues are public and need a GitHub account, so leave out anything private.";

  const ctaGroup = document.createElement("div");
  ctaGroup.className = "repo-cta-group";

  const profileBtn = document.createElement("a");
  profileBtn.className = "repo-cta-btn repo-cta-secondary";
  profileBtn.href = profileUrl;
  profileBtn.target = "_blank";
  profileBtn.rel = "noopener noreferrer";
  profileBtn.textContent = "Visit Russell's GitHub \u2197";

  const discBtn = document.createElement("a");
  discBtn.className = "repo-cta-btn";
  discBtn.href = discUrl;
  discBtn.target = "_blank";
  discBtn.rel = "noopener noreferrer";
  discBtn.textContent = "Open a GitHub issue \u2197";

  ctaGroup.appendChild(discBtn);
  ctaGroup.appendChild(profileBtn);
  card.appendChild(title);
  card.appendChild(p);
  card.appendChild(ctaGroup);
  publicNotesListEl.appendChild(card);
}

function openBoardModal({ openOwner = false } = {}) {
  closeComposer();
  boardStatusMsg.textContent = "";
  boardStatusMsg.classList.remove("is-error");
  boardModal.classList.remove("hidden");
  if (isStaticSite) {
    renderStaticBoardNotice();
    return;
  }
  loadPublicNotes();
  if (openOwner || ownerToken) {
    ownerPanel.classList.remove("hidden");
    if (ownerToken) {
      loadOwnerNotes();
    }
  }
}

function closeBoardModal() {
  boardModal.classList.add("hidden");
}

/* ---------- Static Mode Local Card Resolution ---------- */

function resolveStaticPayload(rawMessage) {
  const norm = rawMessage.trim().toLowerCase().replace(/\s+/g, " ");
  const bundle = staticBundle || {};
  const match = findCard(rawMessage, Object.values(bundle.cards || {}));

  const cardPayload = (card, extra = {}) => ({
    session_id: "static",
    reply: card.headline || "",
    card,
    provider: "static",
    model: "curated-showcase",
    reasoning_effort: null,
    stop_reason: "static_card",
    tools_used: ["info/ brief"],
    assets: card.spotlight_assets || [],
    turns_used: 0,
    max_turns: maxTurns,
    budget_paused: false,
    cached: true,
    latency_ms: 1,
    ...extra,
  });

  if (match.kind === "exact") {
    return cardPayload(match.card);
  }

  const isId =
    norm.length <= 60 &&
    /\b(?:who are you|who is this|who is jack|who's jack|what are you|your name|introduce yourself)\b/.test(norm);
  if (isId && bundle.identity_card) {
    return {
      session_id: "static",
      reply: bundle.identity_card.headline || "",
      card: bundle.identity_card,
      provider: "static",
      model: "identity",
      reasoning_effort: null,
      stop_reason: "identity_shortcut",
      tools_used: [],
      assets: [],
      turns_used: 0,
      max_turns: maxTurns,
      budget_paused: false,
      cached: true,
      latency_ms: 1,
    };
  }

  // "How do I reach Russell?" is a contact question. "How did Astra reach the flag?" is not.
  const asksContact =
    /\b(?:contact|email|message|guestbook|(?:talk|write|speak) to (?:russell|him)|reach (?:out|russell|him)|leave (?:a |him a )?note)\b/.test(
      norm
    );

  if (!asksContact && match.kind === "closest") {
    return cardPayload(match.card, { stop_reason: "closest_card", closest_question: match.card.question });
  }
  if (!asksContact && match.kind === "choose") {
    return cardPayload(
      {
        headline: "Woof, did you mean one of these?",
        metrics: [],
        bullets: [],
        follow_ups: match.cards.map((c) => c.question),
        follow_ups_label: "Pick one",
      },
      { stop_reason: "choose_card" }
    );
  }

  const isContact = asksContact || /\b(?:reach|note|board|github)\b/.test(norm);
  if (isContact && bundle.contact_card) {
    return {
      session_id: "static",
      reply: bundle.contact_card.headline || "",
      card: bundle.contact_card,
      provider: "static",
      model: "contact-shortcut",
      reasoning_effort: null,
      stop_reason: "contact_shortcut",
      tools_used: [],
      assets: [],
      turns_used: 0,
      max_turns: maxTurns,
      budget_paused: false,
      cached: true,
      latency_ms: 1,
    };
  }

  const mentionsPortfolio =
    /\b(?:mario|dqn|astra|goomba|aws|cs336|llama|tinystories|fineweb|climbmix|hellaswag|sst|lora|modal|h100|core|dpo|sft|project|projects|portfolio|russell)\b/.test(
      norm
    );
  const chosenCard = mentionsPortfolio ? bundle.freeform_card : bundle.off_topic_card;
  return {
    session_id: "static",
    reply: (chosenCard && chosenCard.headline) || "",
    card: chosenCard || { headline: "Static showcase preview.", bullets: [], metrics: [] },
    provider: "static",
    model: mentionsPortfolio ? "static-preview" : "scope-safeguard",
    reasoning_effort: null,
    stop_reason: mentionsPortfolio ? "static_preview" : "off_topic",
    tools_used: [],
    assets: [],
    turns_used: 0,
    max_turns: maxTurns,
    budget_paused: false,
    cached: false,
    latency_ms: 1,
  };
}

/* ---------- Submitting a Question ---------- */

async function submitQuestion(rawMessage) {
  const message = rawMessage.trim();
  if (!message || inFlight) return;

  inFlight = true;
  sendBtn.disabled = true;
  inputEl.value = "";
  updateCharCount();

  // Immediately collapse the floating composer back into Jack's icon on Send
  closeComposer();

  if (isStaticSite) {
    const payload = resolveStaticPayload(message);
    historyItems.push({ question: message, payload });
    activeHistoryIdx = historyItems.length - 1;
    renderSpotlightItem(historyItems[activeHistoryIdx]);
    inFlight = false;
    sendBtn.disabled = false;
    return;
  }

  jackFab.classList.add("is-thinking");
  showThinkingSpotlight(message);

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, session_id: sessionId }),
    });
    const payload = await res.json();
    if (!res.ok) {
      setGlobalError(payload.detail || `Request failed (${res.status})`);
      if (historyItems.length > 0 && activeHistoryIdx >= 0) {
        renderSpotlightItem(historyItems[activeHistoryIdx]);
      } else {
        showHomeView();
      }
      return;
    }

    sessionId = payload.session_id;
    turnsPill.textContent = `${payload.turns_used} / ${payload.max_turns}`;

    historyItems.push({ question: message, payload });
    activeHistoryIdx = historyItems.length - 1;
    renderSpotlightItem(historyItems[activeHistoryIdx]);
  } catch (err) {
    setGlobalError(`Network error: ${err.message}`);
    if (historyItems.length > 0 && activeHistoryIdx >= 0) {
      renderSpotlightItem(historyItems[activeHistoryIdx]);
    } else {
      showHomeView();
    }
  } finally {
    inFlight = false;
    sendBtn.disabled = false;
    jackFab.classList.remove("is-thinking");
  }
}

/* ---------- Events & Initialization ---------- */

jackFab.addEventListener("click", () => openComposer());
closeComposerBtn.addEventListener("click", closeComposer);
composerBackdrop.addEventListener("click", closeComposer);
brandHomeBtn.addEventListener("click", showHomeView);
backToCardsBtn.addEventListener("click", showHomeView);

openBoardBtn.addEventListener("click", () => openBoardModal());
boardCloseBtn.addEventListener("click", closeBoardModal);
boardModal.addEventListener("click", (e) => {
  if (e.target === boardModal) closeBoardModal();
});

boardForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  boardStatusMsg.textContent = "";
  boardStatusMsg.classList.remove("is-error");
  boardSubmitBtn.disabled = true;

  try {
    const res = await fetch("/api/messages", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: boardNameEl.value.trim(),
        contact: boardContactEl.value.trim(),
        message: boardMessageEl.value.trim(),
        is_private: boardPrivateEl.checked,
        website: boardWebsiteEl.value,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      boardStatusMsg.textContent = data.detail || `Could not save note (${res.status})`;
      boardStatusMsg.classList.add("is-error");
      return;
    }
    boardStatusMsg.textContent = data.notice || "Saved for Russell's review!";
    boardNameEl.value = "";
    boardContactEl.value = "";
    boardMessageEl.value = "";
    boardPrivateEl.checked = false;
    if (ownerToken) {
      loadOwnerNotes();
    }
  } catch (err) {
    boardStatusMsg.textContent = `Network error: ${err.message}`;
    boardStatusMsg.classList.add("is-error");
  } finally {
    boardSubmitBtn.disabled = false;
  }
});

ownerToggleBtn.addEventListener("click", () => {
  ownerPanel.classList.toggle("hidden");
  if (!ownerPanel.classList.contains("hidden") && ownerToken) {
    loadOwnerNotes();
  }
});

ownerLoginForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const candidate = ownerTokenInput.value.trim();
  if (!candidate) return;
  ownerToken = candidate;
  sessionStorage.setItem("ask_jack_admin_token", ownerToken);
  ownerTokenInput.value = "";
  await loadOwnerNotes();
});

ownerLogoutBtn.addEventListener("click", () => {
  ownerToken = "";
  sessionStorage.removeItem("ask_jack_admin_token");
  ownerLogoutBtn.classList.add("hidden");
  ownerCountsEl.classList.add("hidden");
  ownerNotesListEl.innerHTML = "";
  ownerErrorEl.textContent = "";
});

prevCardBtn.addEventListener("click", () => {
  if (activeHistoryIdx > 0) {
    activeHistoryIdx -= 1;
    renderSpotlightItem(historyItems[activeHistoryIdx]);
  }
});

nextCardBtn.addEventListener("click", () => {
  if (activeHistoryIdx < historyItems.length - 1) {
    activeHistoryIdx += 1;
    renderSpotlightItem(historyItems[activeHistoryIdx]);
  }
});

composerSheet.addEventListener("submit", (e) => {
  e.preventDefault();
  submitQuestion(inputEl.value);
});

inputEl.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    submitQuestion(inputEl.value);
  } else if (e.key === "Escape") {
    closeComposer();
  }
});

inputEl.addEventListener("input", updateCharCount);

lightboxClose.addEventListener("click", closeLightbox);
lightbox.addEventListener("click", (e) => {
  if (e.target === lightbox) closeLightbox();
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    if (!lightbox.classList.contains("hidden")) {
      closeLightbox();
    } else if (!boardModal.classList.contains("hidden")) {
      closeBoardModal();
    } else if (!composerSheet.classList.contains("hidden")) {
      closeComposer();
    }
  }
});

async function init() {
  try {
    if (isStaticSite) {
      const res = await fetch("./static-data.json");
      staticBundle = await res.json();
      providerPill.textContent = "Static preview";
      turnsPill.classList.add("hidden");
      inputEl.placeholder = "Ask about BaseAgent, Mario Ops, CS336, or how to reach Russell...";
      prefillHint.append(" Or use your own words, and Jack will fetch his closest card.");
      renderHome(staticBundle.projects || []);
    } else {
      const res = await fetch("/api/projects");
      const data = await res.json();
      maxChars = data.max_input_chars || 800;
      maxTurns = data.max_turns_per_session || 12;
      inputEl.maxLength = maxChars;
      providerPill.textContent = `${data.provider} \u00b7 ${data.model}`;
      turnsPill.textContent = `0 / ${maxTurns}`;
      renderHome(data.projects || []);
    }
  } catch (err) {
    providerPill.textContent = "offline";
    setGlobalError(`Could not load project cards: ${err.message}`);
  }

  // Support ?q=..., ?board=1, and ?admin=1 URL links (never auto-sending LLM prompts)
  const params = new URLSearchParams(window.location.search);
  const prefill = (params.get("q") || "").trim();
  if (prefill) {
    openComposer({ prefill, showHint: true });
  } else if (params.get("admin") === "1" && !isStaticSite) {
    openBoardModal({ openOwner: true });
  } else if (params.get("board") === "1") {
    openBoardModal();
  }
  updateCharCount();
}

init();
