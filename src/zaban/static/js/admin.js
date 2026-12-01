(() => {
  const $ = (id) => document.getElementById(id);
  const API = "/v1/admin/api";

  function show(id, on) {
    Z.show($(id), on);
  }

  function setError(id, message) {
    Z.showError($(id), message);
  }

  // Builds a table from plain text values. Values go through textContent, never innerHTML.
  function fill(table, headers, rows) {
    table.innerHTML = "";
    const head = document.createElement("tr");
    headers.forEach((h) => head.appendChild(Z.el("th", null, h)));
    table.appendChild(head);
    if (!rows.length) {
      const empty = document.createElement("tr");
      const cell = Z.el("td", "muted", "موردی وجود ندارد.");
      cell.colSpan = headers.length;
      empty.appendChild(cell);
      table.appendChild(empty);
      return;
    }
    rows.forEach((cells) => {
      const tr = document.createElement("tr");
      cells.forEach((value) => {
        const td = document.createElement("td");
        if (value instanceof Node) td.appendChild(value);
        else td.textContent = value ?? "—";
        tr.appendChild(td);
      });
      table.appendChild(tr);
    });
  }

  function button(label, onClick) {
    const b = Z.el("button", label.startsWith("رد") ? "danger" : "ghost", label);
    b.type = "button";
    b.addEventListener("click", onClick);
    return b;
  }

  function actions(...buttons) {
    const box = Z.el("div", "actions");
    buttons.forEach((b) => box.appendChild(b));
    return box;
  }

  async function run(fn) {
    setError("adminError", "");
    try {
      await fn();
    } catch (err) {
      setError("adminError", err.message);
    }
  }

  // ----- Tabs -----

  const loaders = {
    consults: () => loadRequests("consult"),
    cooperations: () => loadRequests("cooperation"),
    overview: loadOverview,
    helpcontent: loadHelpSection,
    settings: loadSettings,
    connections: loadSms,
    ai: loadAi,
    partner: loadPartner,
    partnerrules: loadPartnerRules,
    partnerpolicy: loadPartnerPolicy,
    partnercontent: loadPartnerContent,
    payment: loadPayment,
    sessions: loadSessions,
    selftest: loadSelfTest,
    placementbank: loadBank,
    adults: loadAdults,
    payments: loadPayments,
    plans: loadPlans,
    packages: loadPackages,
    global: loadGlobalPrompt,
    voices: loadVoices,
    curriculum: loadCurriculum,
  };

  function openTab(name) {
    document.querySelectorAll(".admin-tabs .tab").forEach((t) => t.classList.toggle("is-active", t.dataset.tab === name));
    ["overview", "consults", "cooperations", "helpcontent", "settings", "connections", "ai", "payment", "sessions", "selftest", "placementbank", "adults", "payments", "plans", "packages", "curriculum", "global", "voices", "partner", "partnerrules", "partnerpolicy", "partnercontent"]
      .forEach((n) => show(`tab-${n}`, n === name));
    return run(loaders[name]);
  }

  // ----- Consultation and cooperation requests -----

  // Each kind lists its statuses in the order the team works through them. The status is chosen, not clicked.
  const REQUEST_KINDS = {
    consult: {
      path: "consults",
      table: "consultTable",
      filter: "consultFilter",
      title: "درخواست مشاوره",
      statuses: [
        ["new", "جدید"],
        ["reviewed", "بررسی شد"],
        ["called", "تماس گرفته شد"],
        ["recall", "تماس مجدد"],
        ["awaiting_reply", "منتظر پاسخ"],
        ["closed", "بسته شد"],
      ],
      headers: ["زمان", "نام", "موضوع", "شماره", "پیام", "وضعیت", "عملیات"],
      list: (r) => [Z.fmtDateTime(r.created_at), fullName(r), r.subject, r.phone, r.message],
      details: (r) => [
        ["زمان ثبت", Z.fmtDateTime(r.created_at)],
        ["نام", fullName(r)],
        ["موضوع", r.subject || "—"],
        ["شماره", r.phone],
        ["اجازه‌ی تماس", r.contact_permission ? "بله" : "نه"],
        ["زمان ترجیحی", r.preferred_time || "—"],
      ],
    },
    cooperation: {
      path: "cooperations",
      table: "cooperationTable",
      filter: "cooperationFilter",
      title: "درخواست همکاری",
      statuses: [
        ["new", "جدید"],
        ["contacted", "تماس گرفته شد"],
        ["closed", "بسته شد"],
      ],
      headers: ["زمان", "موضوع", "شماره", "ایمیل", "پیام", "وضعیت", "عملیات"],
      list: (r) => [Z.fmtDateTime(r.created_at), r.subject, r.phone, r.email, r.message],
      details: (r) => [
        ["زمان ثبت", Z.fmtDateTime(r.created_at)],
        ["موضوع", r.subject],
        ["شماره", r.phone],
        ["ایمیل", r.email || "—"],
      ],
    },
  };

  // Rows as the server last returned them. A status change updates the row here too, so the list and the dialog agree.
  const requestRows = { consult: [], cooperation: [] };

  // Status labels for a status that is no longer in the list (for example «contacted» on old consultation requests).
  const LEGACY_STATUS = { contacted: "تماس گرفته شد" };

  function fullName(r) {
    return `${r.name} ${r.last_name || ""}`.trim();
  }

  function option(value, label) {
    const o = Z.el("option", "", label);
    o.value = value;
    return o;
  }

  function statusLabel(cfg, status) {
    const hit = cfg.statuses.find(([value]) => value === status);
    return hit ? hit[1] : LEGACY_STATUS[status] || status;
  }

  function statusClass(status) {
    if (status === "new") return "is-new";
    if (status === "closed") return "is-closed";
    return "";
  }

  // A long text is cut in the list. The full text shows on hover and in the details dialog.
  function textCell(value, max = 50) {
    const text = value == null || value === "" ? "—" : String(value);
    if (text.length <= max) return text;
    const clip = Z.el("span", "clip", `${text.slice(0, max)}…`);
    clip.title = text;
    return clip;
  }

  // The status is picked from a list, and «اعمال» saves it. «اعمال» stays off until the choice differs from the saved status.
  function statusControl(kind, row, errorId, onSaved) {
    const cfg = REQUEST_KINDS[kind];
    const select = Z.el("select", "");
    select.setAttribute("aria-label", "وضعیت");
    cfg.statuses.forEach(([value, label]) => select.appendChild(option(value, label)));
    if (!cfg.statuses.some(([value]) => value === row.status)) select.appendChild(option(row.status, statusLabel(cfg, row.status)));
    select.value = row.status;
    const apply = Z.el("button", "", "اعمال");
    apply.type = "button";
    apply.disabled = true;
    select.addEventListener("change", () => { apply.disabled = select.value === row.status; });
    apply.addEventListener("click", async () => {
      apply.disabled = true;
      setError(errorId, "");
      try {
        await Z.request("POST", `${API}/${cfg.path}/${row.id}/status`, { status: select.value });
        row.status = select.value;
        renderRequests(kind);
        if (onSaved) onSaved();
      } catch (err) {
        setError(errorId, err.message);
        apply.disabled = select.value === row.status;
      }
    });
    const box = Z.el("div", "status-control");
    box.append(select, apply);
    return box;
  }

  async function loadRequests(kind) {
    requestRows[kind] = await Z.request("GET", `${API}/${REQUEST_KINDS[kind].path}`);
    renderRequests(kind);
  }

  function renderRequests(kind) {
    const cfg = REQUEST_KINDS[kind];
    const filter = $(cfg.filter).value;
    const rows = requestRows[kind].filter((r) => !filter || r.status === filter);
    fill($(cfg.table), cfg.headers,
      rows.map((r) => [
        ...cfg.list(r).map((value) => textCell(value)),
        statusControl(kind, r, "adminError"),
        actions(button("مشاهده", () => showRequest(kind, r.id))),
      ]));
  }

  function fillRequestFilter(kind) {
    const cfg = REQUEST_KINDS[kind];
    $(cfg.filter).replaceChildren(option("", "همه"), ...cfg.statuses.map(([value, label]) => option(value, label)));
    $(cfg.filter).addEventListener("change", () => renderRequests(kind));
  }

  // The details dialog shows every field, the full message and the status control.
  function showRequest(kind, id) {
    const cfg = REQUEST_KINDS[kind];
    const row = requestRows[kind].find((r) => r.id === id);
    if (!row) return;
    $("requestTitle").textContent = cfg.title;
    $("requestDetails").replaceChildren(...cfg.details(row).flatMap(([label, value]) => [Z.el("dt", "", label), Z.el("dd", "", value)]));
    $("requestMessage").textContent = row.message || "—";
    showRequestStatus(kind, row);
    setError("requestError", "");
    $("requestDialog").showModal();
  }

  function showRequestStatus(kind, row) {
    const cfg = REQUEST_KINDS[kind];
    const badge = $("requestCurrent");
    badge.textContent = statusLabel(cfg, row.status);
    badge.className = `status-badge ${statusClass(row.status)}`;
    $("requestStatusSlot").replaceChildren(statusControl(kind, row, "requestError", () => showRequestStatus(kind, row)));
  }

  function closeRequestDialog() {
    $("requestDialog").close();
  }

  // ----- Overview, learner detail, help content and settings -----

  // Persian names for the stored values. A value that is not listed here is shown as it is.
  const PAYMENT_LABELS = {
    pending: "در انتظار پرداخت",
    paid: "پرداخت شده، منتظر تأیید",
    confirmed: "تأیید شده",
    failed: "ناموفق",
  };
  const GENDER_LABELS = { male: "پسر", female: "دختر" };
  const CONVERSATION_LABELS = { story: "داستان", quiz: "پرسش و پاسخ", mixed: "ترکیبی" };
  const RESPONSE_LABELS = { playful: "شاد", gentle: "ملایم", direct: "مستقیم" };
  const SELF_TEST_KIND_LABELS = { qa: "پرسش و پاسخ", conversation: "گفتگو", mixed: "ترکیبی", suggested: "پیشنهاد سیستم" };
  const SELF_TEST_SKILL_LABELS = { writing: "نوشتن", listening: "شنیداری", speaking: "گفتار", mixed: "ترکیبی" };
  const SELF_TEST_STATUS_LABELS = { active: "در جریان", finished: "تمام شده" };

  function fa(number) {
    return Number(number || 0).toLocaleString("fa-IR");
  }

  function sum(counts) {
    return Object.values(counts).reduce((total, n) => total + n, 0);
  }

  // One card: a title, the big number, and a short note under it.
  function statCard(label, value, note, chips = []) {
    const card = Z.el("div", "stat-card");
    card.append(Z.el("span", "stat-label", label), Z.el("span", "stat-value", value));
    if (note) card.appendChild(Z.el("p", "stat-note", note));
    if (chips.length) {
      const row = Z.el("div", "chip-row");
      chips.forEach((text) => row.appendChild(Z.el("span", "", text)));
      card.appendChild(row);
    }
    return card;
  }

  // A block of the overview: a heading, one short line about it, and its cards.
  function overviewSection(title, intro, cards) {
    const section = Z.el("div", "overview-section");
    section.append(Z.el("h3", "", title), Z.el("p", "muted", intro));
    const grid = Z.el("div", "stat-grid");
    grid.append(...cards);
    section.appendChild(grid);
    return section;
  }

  // Each status with its count, in the order the statuses are listed. Statuses with no rows are left out.
  function statusChips(counts, labelOf) {
    return Object.entries(counts).map(([status, n]) => `${labelOf(status)}: ${fa(n)}`);
  }

  function consultLabel(status) {
    return statusLabel(REQUEST_KINDS.consult, status);
  }

  function cooperationLabel(status) {
    return statusLabel(REQUEST_KINDS.cooperation, status);
  }

  function tokenCard(t) {
    const note = `مصرف ${fa(t.used)} از ${fa(t.quota)} توکن، باقی‌مانده ${fa(t.remaining)}`
      + (t.expires_at ? ` — انقضا ${Z.fmtDate(t.expires_at)}` : "");
    return statCard(t.tenant, `${fa(t.percent_used)}٪ مصرف شد`, note);
  }

  async function loadOverview() {
    loadLearnerChoices();
    const data = await Z.request("GET", `${API}/overview`);
    const box = $("overviewBox");
    const payments = statusChips(data.payments, (s) => PAYMENT_LABELS[s] || s);
    box.replaceChildren(
      overviewSection("کاربران", "ثبت‌نام‌ها و دانش‌آموزان در سیستم.", [
        statCard("بزرگسالان ثبت‌نام‌شده", fa(data.users.adults), "بزرگسالانی که برای خودشان یاد می‌گیرند"),
        statCard("دانش‌آموزان", fa(data.users.learners), "بزرگسالانی که برای خودشان یاد می‌گیرند"),
        statCard("پلن‌های فعال", fa(data.active_plans), "بزرگسالانی که پلنشان هنوز تمام نشده است"),
      ]),
      overviewSection("پرداخت‌ها", "پرداخت‌هایی که ثبت شده‌اند. پرداخت‌های منتظر تأیید در بخش «مالی» دیده می‌شوند.", [
        statCard("کل پرداخت‌ها", fa(sum(data.payments)), "", payments),
      ]),
      overviewSection("درخواست‌ها", "درخواست‌های مشاوره و همکاری که از سایت رسیده‌اند.", [
        statCard("درخواست مشاوره", fa(sum(data.consults)), "", statusChips(data.consults, consultLabel)),
        statCard("درخواست همکاری", fa(sum(data.cooperations)), "", statusChips(data.cooperations, cooperationLabel)),
      ]),
      overviewSection("جلسه‌ها", "جلسه‌های گفتگو و آزمون‌ها.", [
        statCard("کل جلسه‌ها", fa(data.lessons.total), "هر جلسه‌ای که شروع شده است"),
        statCard("جلسه‌های کامل‌شده", fa(data.lessons.completed), "جلسه‌هایی که تا پایان رفته‌اند"),
        statCard("آزمون‌ها", fa(data.self_tests), ""),
      ]),
      overviewSection("مصرف توکن",
        "توکن واحد محاسبه‌ی مصرف هوش مصنوعی است. هر پاسخ مدل تعدادی توکن مصرف می‌کند. هر مشتری سقف توکن دارد و مصرف او از همان سقف کم می‌شود. "
        + "این عددها نشان می‌دهند هر مشتری چقدر از سهمیه‌اش را مصرف کرده است.",
        data.tokens.length ? data.tokens.map(tokenCard) : [statCard("هنوز مشتری‌ای نیست", "—", "مشتری‌ای با سقف توکن ثبت نشده است")]),
    );
  }

  // Every learner in one list. The list is used to pick the learner for the details below.
  async function loadLearnerChoices() {
    const learners = await Z.request("GET", `${API}/learners`);
    const select = $("learnerSelect");
    const current = select.value;
    fillSelect(select, learners.map((l) => [
      l.id,
      l.parent ? `${l.name} — ${l.parent}` : l.name,
    ]));
    if (current) select.value = current;
  }

  function factCard(label, value) {
    const card = Z.el("div", "stat-card");
    card.append(Z.el("span", "stat-label", label), Z.el("span", "stat-value", value));
    return card;
  }

  async function loadLearner(event) {
    event.preventDefault();
    const id = $("learnerSelect").value;
    const box = $("learnerBox");
    box.replaceChildren();
    if (!id) return;
    try {
      const d = await Z.request("GET", `${API}/learners/${encodeURIComponent(id)}`);
      const details = d.details || {};
      const program = d.progress.program;
      const facts = Z.el("div", "learner-facts");
      facts.append(
        factCard("نام", d.display_name || "—"),
        factCard("سن", details.age ? `${fa(details.age)} سال` : "—"),
        factCard("جنسیت", GENDER_LABELS[details.gender] || "—"),
        factCard("سطح گفتاری", d.levels?.speaking || "تعیین نشده"),
        factCard("سبک گفتگو", CONVERSATION_LABELS[details.conversation_style] || "—"),
        factCard("سبک پاسخ", RESPONSE_LABELS[details.response_style] || "—"),
        factCard("برنامه", program ? `${program.name} — ${fa(d.progress.percent)}٪` : "بدون برنامه"),
      );
      box.appendChild(facts);

      if (details.attributes || details.free_text) {
        box.appendChild(Z.el("p", "muted", [details.attributes, details.free_text].filter(Boolean).join(" — ")));
      }

      const evaluations = Z.el("div", "overview-section");
      evaluations.appendChild(Z.el("h3", "", "ارزیابی‌های اخیر"));
      if (d.evaluations) {
        d.evaluations.split("\n").filter(Boolean).forEach((line) => evaluations.appendChild(Z.el("p", "", line.replace(/^- /, ""))));
      } else {
        evaluations.appendChild(Z.el("p", "muted", "هنوز ارزیابی‌ای ثبت نشده است."));
      }
      box.appendChild(evaluations);

      const tests = Z.el("div", "overview-section");
      tests.appendChild(Z.el("h3", "", "آزمون‌ها"));
      if (d.self_tests.length) {
        const grid = Z.el("div", "stat-grid");
        d.self_tests.forEach((t) => grid.appendChild(statCard(
          SELF_TEST_SKILL_LABELS[t.skill] || t.skill,
          SELF_TEST_STATUS_LABELS[t.status] || t.status,
          `نوع: ${SELF_TEST_KIND_LABELS[t.kind] || t.kind}`,
        )));
        tests.appendChild(grid);
      } else {
        tests.appendChild(Z.el("p", "muted", "هنوز آزمونی انجام نشده است."));
      }
      box.appendChild(tests);

      const lessons = Z.el("div", "overview-section");
      lessons.appendChild(Z.el("h3", "", "جلسه‌ها، نمره و مصرف توکن"));
      if (d.sessions.length) {
        const grid = Z.el("div", "stat-grid");
        d.sessions.forEach((s) => grid.appendChild(statCard(
          Z.fmtDateTime(s.started_at),
          s.score === null || s.score === undefined ? "بدون نمره" : `نمره ${fa(s.score)} از ۱۰۰`,
          `مصرف ${fa(s.tokens)} توکن — هزینه حدود ${s.cost_usd.toFixed(4)} دلار`,
        )));
        lessons.appendChild(grid);
      } else {
        lessons.appendChild(Z.el("p", "muted", "هنوز جلسه‌ای ثبت نشده است."));
      }
      box.appendChild(lessons);
    } catch (err) {
      box.appendChild(Z.el("p", "error", err.message));
    }
  }

  // ----- Help content tags: facets (groups) and their tags, defined by the administrator -----

  let helpFacets = [];

  async function loadFacets() {
    helpFacets = await Z.request("GET", `${API}/help-facets`);
    renderFacets();
    renderTagPicker($("hcTags"), []);
  }

  // Checkboxes for every tag, grouped by facet. Returns nothing; the picked ids are read with pickedTags.
  function renderTagPicker(picker, selected) {
    const chosen = new Set(selected);
    if (!helpFacets.length) {
      picker.replaceChildren(Z.el("p", "muted", "هنوز برچسبی تعریف نشده است."));
      return;
    }
    picker.replaceChildren(...helpFacets.map((facet) => {
      const group = Z.el("div", "tag-group");
      group.appendChild(Z.el("strong", "", facet.name));
      facet.tags.forEach((tag) => {
        const choice = Z.el("label", "tag-choice");
        const check = document.createElement("input");
        check.type = "checkbox";
        check.value = tag.id;
        check.checked = chosen.has(tag.id);
        choice.append(check, ` ${tag.label}`);
        group.appendChild(choice);
      });
      return group;
    }));
  }

  function pickedTags(picker) {
    return [...picker.querySelectorAll("input[type=checkbox]:checked")].map((check) => check.value);
  }

  function renderFacets() {
    const list = $("facetList");
    if (!helpFacets.length) {
      list.replaceChildren(Z.el("p", "muted", "موردی وجود ندارد."));
      return;
    }
    list.replaceChildren(...helpFacets.map(facetCard));
  }

  function facetCard(facet) {
    const card = Z.el("div", "card facet-card");
    const head = Z.el("div", "row");
    head.append(Z.el("strong", "", facet.name), button("حذف گروه", () => removeFacet(facet)));
    const chips = Z.el("div", "tag-chips");
    facet.tags.forEach((tag) => {
      const chip = Z.el("span", "tag-chip", tag.label);
      chip.appendChild(button("×", () => removeTag(tag)));
      chips.appendChild(chip);
    });
    const form = document.createElement("form");
    form.className = "row";
    const input = document.createElement("input");
    input.placeholder = "برچسب تازه";
    input.maxLength = 60;
    input.required = true;
    const add = Z.el("button", "", "افزودن برچسب");
    add.type = "submit";
    form.append(input, add);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      addTag(facet.id, input.value.trim());
    });
    card.append(head, chips, form);
    return card;
  }

  function addFacet(event) {
    event.preventDefault();
    return run(async () => {
      await Z.request("POST", `${API}/help-facets`, { name: $("facetName").value.trim() });
      event.target.reset();
      await loadFacets();
    });
  }

  function removeFacet(facet) {
    return run(async () => {
      if (!confirm(`گروه «${facet.name}» و همه‌ی برچسب‌هایش حذف شود؟ این کار روی محتواها هم اثر می‌گذارد.`)) return;
      await Z.request("DELETE", `${API}/help-facets/${facet.id}`);
      await loadFacets();
      await loadHelpContent();
    });
  }

  function addTag(facetId, label) {
    return run(async () => {
      await Z.request("POST", `${API}/help-facets/${facetId}/tags`, { label });
      await loadFacets();
    });
  }

  function removeTag(tag) {
    return run(async () => {
      if (!confirm(`برچسب «${tag.label}» از همه‌ی محتواها برداشته و حذف شود؟`)) return;
      await Z.request("DELETE", `${API}/help-tags/${tag.id}`);
      await loadFacets();
      await loadHelpContent();
    });
  }

  // ----- Help content list and edit -----

  async function loadHelpSection() {
    await loadFacets();
    await loadHelpContent();
  }

  async function loadHelpContent() {
    const rows = await Z.request("GET", `${API}/help-content`);
    fill($("helpTable"), ["عنوان", "دسته", "گروه سنی", "سطح", "جنسیت", "برچسب‌ها", "منبع", "عملیات"],
      rows.map((r) => [
        textCell(r.title, 60),
        r.category,
        r.age_band,
        r.level,
        r.gender === "female" ? "دختر" : r.gender === "male" ? "پسر" : "برای همه",
        textCell(r.tags.map((t) => t.label).join("، ") || "—", 40),
        r.url ? textCell(r.url, 40) : `فایل (${Math.round(r.size_bytes / 1024)} کیلوبایت)`,
        actions(
          button("ویرایش", () => editHelpContent(r)),
          button("حذف", () => deleteHelpContent(r.id)),
        ),
      ]));
  }

  let editingHelpId = null;

  function editHelpContent(row) {
    editingHelpId = row.id;
    $("helpEditName").textContent = row.title;
    $("hbBand").value = row.age_band;
    $("hbLevel").value = row.level;
    $("hbGender").value = row.gender || "";
    renderTagPicker($("hbTags"), row.tags.map((t) => t.id));
    Z.showError($("helpEditError"), "");
    $("helpEditDialog").showModal();
  }

  async function saveHelpClassification(event) {
    event.preventDefault();
    Z.showError($("helpEditError"), "");
    try {
      await Z.request("PUT", `${API}/help-content/${editingHelpId}/classification`, {
        age_band: $("hbBand").value,
        level: $("hbLevel").value,
        gender: $("hbGender").value || null,
        tag_ids: pickedTags($("hbTags")),
      });
      $("helpEditDialog").close();
      await loadHelpContent();
    } catch (err) {
      Z.showError($("helpEditError"), err.message);
    }
  }

  function deleteHelpContent(id) {
    return run(async () => {
      if (!confirm("این محتوا حذف شود؟")) return;
      await Z.request("DELETE", `${API}/help-content/${id}`);
      await loadHelpContent();
    });
  }

  function readFileBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(",")[1]);
      reader.onerror = () => reject(new Error("فایل خوانده نشد"));
      reader.readAsDataURL(file);
    });
  }

  async function addHelpContent(event) {
    event.preventDefault();
    Z.showError($("hcError"), "");
    const file = $("hcFile").files[0];
    const url = $("hcUrl").value.trim();
    const body = {
      title: $("hcTitle").value.trim(),
      category: $("hcCategory").value,
      age_band: $("hcBand").value,
      level: $("hcLevel").value,
      gender: $("hcGender").value || null,
      tag_ids: pickedTags($("hcTags")),
      stage: $("hcStage").value.trim() || null,
    };
    if (file) {
      body.data_base64 = await readFileBase64(file);
      body.mime = file.type || "application/octet-stream";
    } else {
      body.url = url || null;
    }
    try {
      await Z.request("POST", `${API}/help-content`, body);
      event.target.reset();
      await loadHelpContent();
    } catch (err) {
      Z.showError($("hcError"), err.message);
    }
  }

  async function loadSettings() {
    const data = await Z.request("GET", `${API}/settings`);
    $("setPromptTtl").value = data.conversation_prompt_ttl_seconds;
    $("setContactPhone").value = data.contact_phone || "";
    $("setContactEmail").value = data.contact_email || "";
  }

  function saveSettings() {
    return run(async () => {
      await Z.request("POST", `${API}/settings`, {
        conversation_prompt_ttl_seconds: Number($("setPromptTtl").value),
        contact_phone: $("setContactPhone").value.trim(),
        contact_email: $("setContactEmail").value.trim(),
      });
      $("settingsNotice").hidden = false;
      $("settingsNotice").textContent = "تنظیمات ذخیره شد.";
    });
  }

  // ----- Self-test prompt: template, rules and a preview for one learner -----

  let stDefaultTemplate = "";

  async function loadSelfTest() {
    const data = await Z.request("GET", `${API}/self-test/template`);
    stDefaultTemplate = data.default_template;
    $("stTemplate").value = data.template;
    $("stPlaceholders").replaceChildren(
      ...data.placeholders.map((p) => Z.el("li", "", `{{${p.key}}}  ${p.label}`)),
    );
    renderSelfTestRules(data.rules);
    const students = await Z.request("GET", `${API}/students`);
    $("stLearner").replaceChildren(
      ...students.map((s) => {
        const option = Z.el("option", "", `${s.name || "—"}${s.kind === "self" ? " (یادگیری خود)" : ""}`);
        option.value = s.id;
        return option;
      }),
    );
  }

  function saveSelfTestTemplate(text) {
    return run(async () => {
      await Z.request("POST", `${API}/self-test/template`, { template: text });
      Z.show($("stNotice"), true);
      $("stNotice").textContent = "قالب پرامپت آزمون ذخیره شد.";
    });
  }

  function renderSelfTestRules(rules) {
    const box = $("stRules");
    if (!rules.length) {
      box.replaceChildren(Z.el("p", "muted", "هنوز قاعده‌ای ثبت نشده است."));
      return;
    }
    box.replaceChildren(...rules.map((rule) => {
      const card = Z.el("div", "card facet-card");
      const title = Z.el("strong", "", `{{rule.${rule.key}}}`);
      const hint = Z.el("span", "muted", rule.default ? "  (قاعده‌ی پیش‌فرض)" : "  (قاعده‌ی تازه)");
      const text = document.createElement("textarea");
      text.rows = 3;
      text.maxLength = 1500;
      text.value = rule.text;
      const save = button("ذخیره", () => saveSelfTestRule(rule.key, text.value));
      const reset = button(rule.default ? "برگشت به پیش‌فرض" : "حذف", () => removeSelfTestRule(rule));
      card.append(title, hint, text, actions(save, reset));
      return card;
    }));
  }

  function saveSelfTestRule(key, text) {
    return run(async () => {
      await Z.request("POST", `${API}/self-test/rules`, { key, text });
      await loadSelfTest();
    });
  }

  function removeSelfTestRule(rule) {
    return run(async () => {
      const question = rule.default ? `قاعده‌ی ${rule.key} به پیش‌فرض برگردد؟` : `قاعده‌ی ${rule.key} حذف شود؟`;
      if (!confirm(question)) return;
      await Z.request("DELETE", `${API}/self-test/rules/${encodeURIComponent(rule.key)}`);
      await loadSelfTest();
    });
  }

  async function addSelfTestRule(event) {
    event.preventDefault();
    await run(async () => {
      await Z.request("POST", `${API}/self-test/rules`, { key: $("stRuleKey").value.trim(), text: $("stRuleText").value.trim() });
      event.target.reset();
      await loadSelfTest();
    });
  }

  async function previewSelfTest(event) {
    event.preventDefault();
    Z.showError($("stError"), "");
    Z.show($("stUnknown"), false);
    try {
      const result = await Z.request("POST", `${API}/self-test/preview`, {
        student_id: $("stLearner").value,
        kind: $("stKind").value,
        skill: $("stSkill").value,
        minutes: Number($("stMinutes").value),
      });
      $("stOutput").value = result.prompt;
      if (result.unknown_placeholders.length) {
        $("stUnknown").hidden = false;
        $("stUnknown").textContent = `این کلیدها در سامانه نیستند و خالی ماندند: ${result.unknown_placeholders.join("، ")}`;
      }
    } catch (err) {
      Z.showError($("stError"), err.message);
    }
  }

  // ----- Sign-ups -----

  async function loadAdults() {
    const rows = await Z.request("GET", `${API}/adults`);
    // Plans are extended only when a payment is confirmed in the payments tab, never by hand here.
    fill($("adultTable"), ["ثبت‌نام", "نام", "شماره", "هدف", "نوع پلن", "اعتبار پلن تا", "توکن پلن (مصرف از سقف)", "توکن پلن (مانده)", "شارژ توکن (مانده)", "وضعیت", "عملیات"],
      rows.map((a) => [
        Z.fmtDate(a.created_at),
        a.name,
        a.phone,
        a.goal,
        a.plan_name || "—",
        a.plan_expires_at && new Date(a.plan_expires_at) > new Date() ? Z.fmtDate(a.plan_expires_at) : "بدون پلن فعال",
        `${Number(a.plan_tokens_used || 0).toLocaleString("fa-IR")} از ${Number(a.plan_token_allowance || 0).toLocaleString("fa-IR")}`,
        Number(a.plan_tokens_left || 0).toLocaleString("fa-IR"),
        Number(a.extra_tokens_remaining || 0).toLocaleString("fa-IR"),
        a.suspended ? "تعلیق" : "فعال",
        button(a.suspended ? "فعال کردن" : "تعلیق کردن", () => setSuspension(a.id, !a.suspended)),
      ]));
  }

  // A suspended adult cannot sign in and cannot open any page until the suspension is lifted.
  function setSuspension(adultId, suspended) {
    const message = suspended
      ? "این کاربر تعلیق شود؟ ورود او بسته می‌شود و همه‌ی نشست‌های فعالش بسته می‌شوند."
      : "تعلیق این کاربر برداشته شود؟";
    if (!confirm(message)) return;
    return run(async () => {
      await Z.request("POST", `${API}/adults/${adultId}/suspension`, { suspended });
      await loadAdults();
    });
  }

  // ----- Payments -----

  async function loadPayments() {
    const rows = await Z.request("GET", `${API}/payments?status=paid`);
    // Confirming adds the plan's days to the adult's plan period, counted from today or from the current end date.
    fill($("paymentTable"), ["زمان", "نام", "شماره", "پلن", "مدت (روز)", "مبلغ (تومان)", "درگاه", "عملیات"],
      rows.map((p) => [
        Z.fmtDateTime(p.created_at),
        p.adult,
        p.phone,
        p.plan,
        p.days,
        p.amount_toman.toLocaleString("fa-IR"),
        p.gateway,
        actions(
          button("تأیید پرداخت", () => decide(p.id, true)),
          button("رد پرداخت", () => decide(p.id, false)),
        ),
      ]));
  }

  function decide(id, ok) {
    return run(async () => {
      await Z.request("POST", `${API}/payments/${id}/decision`, { ok });
      await loadPayments();
    });
  }

  // ----- Plans: the list shows the plans; adding and editing happen in a dialog -----

  let editingPlanId = null;

  const ICON_EDIT = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/></svg>';
  const ICON_TRASH = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16"/><path d="M9 7V4h6v3"/><path d="M6.5 7l1 13h9l1-13"/><path d="M10 11v5M14 11v5"/></svg>';

  function iconButton(icon, label, onClick, danger = false) {
    const b = Z.el("button", danger ? "icon-btn danger" : "icon-btn ghost");
    b.type = "button";
    b.title = label;
    b.setAttribute("aria-label", label);
    b.insertAdjacentHTML("beforeend", icon);
    b.addEventListener("click", onClick);
    return b;
  }

  async function loadPlans() {
    const rows = await Z.request("GET", `${API}/plans`);
    fill($("planTable"), ["پلن", "قیمت (تومان)", "مدت (روز)", "سقف توکن", "وضعیت", "عملیات"],
      rows.map((p) => {
        const status = Z.el("span", `status-badge ${p.active ? "" : "is-off"}`, p.active ? "فعال" : "غیرفعال");
        const toggle = button(p.active ? "غیرفعال کردن" : "فعال کردن", () => setPlanActive(p.id, !p.active));
        return [
          p.name,
          p.price_toman.toLocaleString("fa-IR"),
          p.days,
          p.token_allowance.toLocaleString("fa-IR"),
          status,
          actions(
            toggle,
            iconButton(ICON_EDIT, "ویرایش پلن", () => openPlanDialog(p)),
            iconButton(ICON_TRASH, "حذف پلن", () => removePlan(p), true),
          ),
        ];
      }));
  }

  function setPlanActive(id, active) {
    return run(async () => {
      await Z.request("POST", `${API}/plans/${id}/active`, { active });
      await loadPlans();
    });
  }

  function removePlan(plan) {
    return run(async () => {
      if (!confirm(`پلن «${plan.name}» حذف شود؟ اگر پرداختی با آن ثبت شده باشد، حذف نمی‌شود.`)) return;
      await Z.request("DELETE", `${API}/plans/${plan.id}`);
      $("planNotice").hidden = false;
      $("planNotice").textContent = "پلن حذف شد.";
      await loadPlans();
    });
  }

  // One dialog for adding and editing. editingPlanId is null when adding.
  function openPlanDialog(plan) {
    editingPlanId = plan ? plan.id : null;
    $("planDialogTitle").textContent = plan ? "ویرایش پلن" : "افزودن پلن";
    $("planName").value = plan ? plan.name : "";
    $("planNameEn").value = plan ? plan.name_en || "" : "";
    $("planPrice").value = plan ? plan.price_toman : "";
    $("planDays").value = plan ? plan.days : "";
    $("planTokens").value = plan ? plan.token_allowance : 1000000;
    $("planDescription").value = plan ? plan.description || "" : "";
    Z.showError($("planFormError"), "");
    $("planDialog").showModal();
  }

  async function savePlan(event) {
    event.preventDefault();
    Z.showError($("planFormError"), "");
    const body = {
      name: $("planName").value.trim(),
      name_en: $("planNameEn").value.trim(),
      price_toman: Number($("planPrice").value),
      days: Number($("planDays").value),
      token_allowance: Number($("planTokens").value),
      description: $("planDescription").value.trim(),
    };
    try {
      if (editingPlanId) await Z.request("POST", `${API}/plans/${editingPlanId}/update`, body);
      else await Z.request("POST", `${API}/plans`, body);
      $("planDialog").close();
      $("planNotice").hidden = false;
      $("planNotice").textContent = editingPlanId ? "پلن ذخیره شد." : "پلن اضافه شد.";
      await loadPlans();
    } catch (err) {
      Z.showError($("planFormError"), err.message);
    }
  }

  // ----- Token packages: bought on top of a plan, and never expiring -----

  let editingPackageId = null;

  async function loadPackages() {
    const rows = await Z.request("GET", `${API}/token-packages`);
    fill($("packageTable"), ["بسته", "قیمت (تومان)", "تعداد توکن", "وضعیت", "عملیات"],
      rows.map((p) => {
        const status = Z.el("span", `status-badge ${p.active ? "" : "is-off"}`, p.active ? "فعال" : "غیرفعال");
        const toggle = button(p.active ? "غیرفعال کردن" : "فعال کردن", () => setPackageActive(p.id, !p.active));
        return [
          p.name,
          p.price_toman.toLocaleString("fa-IR"),
          p.tokens.toLocaleString("fa-IR"),
          status,
          actions(
            toggle,
            iconButton(ICON_EDIT, "ویرایش بسته", () => openPackageDialog(p)),
            iconButton(ICON_TRASH, "حذف بسته", () => removePackage(p), true),
          ),
        ];
      }));
  }

  function setPackageActive(id, active) {
    return run(async () => {
      await Z.request("POST", `${API}/token-packages/${id}/active`, { active });
      await loadPackages();
    });
  }

  function removePackage(pack) {
    return run(async () => {
      if (!confirm(`بسته‌ی «${pack.name}» حذف شود؟ اگر پرداختی با آن ثبت شده باشد، حذف نمی‌شود.`)) return;
      await Z.request("DELETE", `${API}/token-packages/${pack.id}`);
      $("packageNotice").hidden = false;
      $("packageNotice").textContent = "بسته حذف شد.";
      await loadPackages();
    });
  }

  // One dialog for adding and editing. editingPackageId is null when adding.
  function openPackageDialog(pack) {
    editingPackageId = pack ? pack.id : null;
    $("packageDialogTitle").textContent = pack ? "ویرایش بسته‌ی توکن" : "افزودن بسته‌ی توکن";
    $("packageName").value = pack ? pack.name : "";
    $("packageNameEn").value = pack ? pack.name_en || "" : "";
    $("packagePrice").value = pack ? pack.price_toman : "";
    $("packageTokens").value = pack ? pack.tokens : 1000000;
    $("packageDescription").value = pack ? pack.description || "" : "";
    Z.showError($("packageFormError"), "");
    $("packageDialog").showModal();
  }

  async function savePackage(event) {
    event.preventDefault();
    Z.showError($("packageFormError"), "");
    const body = {
      name: $("packageName").value.trim(),
      name_en: $("packageNameEn").value.trim(),
      price_toman: Number($("packagePrice").value),
      tokens: Number($("packageTokens").value),
      description: $("packageDescription").value.trim(),
    };
    try {
      if (editingPackageId) await Z.request("POST", `${API}/token-packages/${editingPackageId}/update`, body);
      else await Z.request("POST", `${API}/token-packages`, body);
      $("packageDialog").close();
      $("packageNotice").hidden = false;
      $("packageNotice").textContent = editingPackageId ? "بسته ذخیره شد." : "بسته اضافه شد.";
      await loadPackages();
    } catch (err) {
      Z.showError($("packageFormError"), err.message);
    }
  }

  async function loadVoices() {
    const rows = await Z.request("GET", `${API}/voice-samples`);
    fill($("voiceTable"), ["نام", "لهجه", "حجم", "افزوده شده", "عملیات"],
      rows.map((s) => [
        s.name,
        s.accent,
        `${Math.round(s.size_bytes / 1024)} KB`,
        Z.fmtDate(s.created_at),
        actions(button("حذف", () => deleteVoice(s.id))),
      ]));
  }

  // The file type comes from the browser, or from the extension when the browser sends none.
  function audioTypeOf(file) {
    if (VOICE_TYPES[file.type]) return VOICE_TYPES[file.type];
    const ext = file.name.split(".").pop().toLowerCase();
    return VOICE_EXT[ext] || null;
  }

  function readAsBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result).split(",")[1]);
      reader.onerror = () => reject(new Error("فایل خوانده نشد."));
      reader.readAsDataURL(file);
    });
  }

  async function addVoice(event) {
    event.preventDefault();
    Z.showError($("voiceError"), "");
    Z.show($("voiceOk"), false);
    const file = $("voiceFile").files[0];
    if (!file) return;
    const mime = audioTypeOf(file);
    if (!mime) {
      Z.showError($("voiceError"), "این نوع فایل پشتیبانی نمی‌شود. فایل mp3، wav، ogg یا m4a انتخاب کنید.");
      return;
    }
    if (file.size > VOICE_LIMIT) {
      Z.showError($("voiceError"), "فایل بزرگ‌تر از ۳ مگابایت است.");
      return;
    }
    try {
      await Z.request("POST", `${API}/voice-samples`, {
        name: $("voiceName").value.trim(),
        accent: $("voiceAccent").value,
        mime,
        data_base64: await readAsBase64(file),
      });
      event.target.reset();
      $("voiceOk").textContent = "نمونه ذخیره شد.";
      Z.show($("voiceOk"), true);
      await loadVoices();
    } catch (err) {
      Z.showError($("voiceError"), err.message);
    }
  }

  function deleteVoice(id) {
    return run(async () => {
      await Z.request("DELETE", `${API}/voice-samples/${id}`);
      await loadVoices();
    });
  }

  // ----- General prompt -----

  async function loadGlobalPrompt() {
    const data = await Z.request("GET", `${API}/global-prompt`);
    $("globalText").value = data.text;
    updateGlobalCount();
  }

  function updateGlobalCount() {
    $("globalCount").textContent = `${$("globalText").value.length} / 4000`;
  }

  async function saveGlobalPrompt(event) {
    event.preventDefault();
    setError("globalError", "");
    Z.show($("globalOk"), false);
    try {
      await Z.request("POST", `${API}/global-prompt`, { text: $("globalText").value });
      $("globalOk").textContent = "پرامپت کلی ذخیره شد. از جلسه‌ی بعدی همه استفاده می‌شود.";
      Z.show($("globalOk"), true);
    } catch (err) {
      setError("globalError", err.message);
    }
  }

  // ----- Conversation partner settings: the numbers and rules the partner uses -----

  // Each field is drawn from the server's list. Values are checked on the server, so the panel only shapes the input.
  function partnerField(spec) {
    const wrap = Z.el("div", "partner-field");
    const label = Z.el("label", "", spec.label);
    let input;
    if (spec.kind === "choice") {
      input = Z.el("select", "");
      spec.choices.forEach((choice) => input.appendChild(option(choice, choice)));
    } else if (spec.kind === "text" || spec.kind === "mode_rules") {
      input = Z.el("textarea", "");
      input.rows = spec.key === "partner_evaluation_rules" ? 16 : 4;
      input.maxLength = 4000;
    } else {
      input = Z.el("input", "ltr-field");
      input.type = "text";
      input.autocomplete = "off";
    }
    input.id = `partner_${spec.key}`;
    label.htmlFor = input.id;
    input.dataset.key = spec.key;
    input.value = spec.value;
    wrap.append(label, input);
    if (spec.help) wrap.append(Z.el("p", "muted", spec.help));
    wrap.append(Z.el("p", "muted", `پیش‌فرض: ${spec.default || "(خالی)"}`));
    return wrap;
  }

  // The rules, the level policy and the numbers are three tabs. Each one saves only its own keys.
  const PARTNER_RULE_KEYS = ["partner_shared_rules", "partner_mode_rules", "partner_free_rules", "partner_notebook_rules", "partner_evaluation_rules"];
  const PARTNER_POLICY_KEY = "partner_level_policy";
  const POLICY_FIELDS = ["sentence", "vocab", "question", "correction", "turn"];
  const POLICY_LABELS = ["جمله", "واژگان", "پرسش", "اصلاح", "نوبت"];
  const POLICY_LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"];

  function renderPartnerNumbers(specs) {
    $("partnerFields").replaceChildren(...specs.filter((s) => !PARTNER_RULE_KEYS.includes(s.key) && s.key !== PARTNER_POLICY_KEY).map(partnerField));
  }

  async function loadPartner() {
    const specs = await Z.request("GET", `${API}/partner-settings`);
    renderPartnerNumbers(specs);
    const learners = await Z.request("GET", `${API}/learners`);
    $("partnerLearner").replaceChildren(...learners.map((l) => option(l.id, l.name)));
    await loadLearnerPartner();
    await loadPhraseReview();
  }

  async function loadPartnerRules() {
    const specs = await Z.request("GET", `${API}/partner-settings`);
    const fixed = await Z.request("GET", `${API}/partner-fixed-rules`);
    $("fixedRules").textContent = fixed.text;
    $("rulesFields").replaceChildren(...specs.filter((s) => PARTNER_RULE_KEYS.includes(s.key)).map(partnerField));
  }

  async function savePartnerRules(event) {
    event.preventDefault();
    setError("rulesError", "");
    $("rulesNotice").hidden = true;
    const values = {};
    document.querySelectorAll("#rulesFields [data-key]").forEach((field) => { values[field.dataset.key] = field.value; });
    try {
      await Z.request("POST", `${API}/partner-settings`, { values });
      $("rulesNotice").hidden = false;
      $("rulesNotice").textContent = "قواعد گفتاریار ذخیره شد.";
      await loadPartnerRules();
    } catch (err) {
      setError("rulesError", err.message);
    }
  }

  // The level policy as a table. Each cell is written as one line per level when the table is saved.
  async function loadPartnerPolicy() {
    const rows = await Z.request("GET", `${API}/partner-policy`);
    const table = Z.el("table", "partner-policy");
    const head = Z.el("tr", "");
    head.append(Z.el("th", "", "سطح"), ...POLICY_LABELS.map((label) => Z.el("th", "", label)));
    table.appendChild(head);
    rows.forEach((row) => {
      const tr = Z.el("tr", "");
      tr.appendChild(Z.el("td", "", row.level));
      POLICY_FIELDS.forEach((field) => {
        const cell = Z.el("td", "");
        const input = Z.el("input", "ltr-field");
        input.type = "text";
        input.maxLength = 200;
        input.value = row[field];
        input.dataset.level = row.level;
        input.dataset.field = field;
        cell.appendChild(input);
        tr.appendChild(cell);
      });
      table.appendChild(tr);
    });
    $("policyTable").replaceChildren(table);
  }

  async function savePartnerPolicy() {
    setError("policyError", "");
    $("policyNotice").hidden = true;
    const lines = POLICY_LEVELS.map((level) => {
      const cells = POLICY_FIELDS.map((field) => document.querySelector(`#policyTable input[data-level="${level}"][data-field="${field}"]`).value.trim());
      return [level, ...cells].join(" | ");
    });
    try {
      await Z.request("POST", `${API}/partner-settings`, { values: { [PARTNER_POLICY_KEY]: lines.join("\n") } });
      $("policyNotice").hidden = false;
      $("policyNotice").textContent = "سیاست سطح ذخیره شد.";
      await loadPartnerPolicy();
    } catch (err) {
      setError("policyError", err.message);
    }
  }

  // The content library (section 8 and 4.12): stories, poems and listening texts, each with its source and licence.
  async function loadPartnerContent() {
    $("contentLevel").replaceChildren(...POLICY_LEVELS.map((level) => option(level, level)));
    const rows = await Z.request("GET", `${API}/content`);
    const kindName = { story: "داستان کوتاه", poem: "شعر", listening: "متن شنیداری" };
    fill($("contentTable"), ["نوع", "سطح", "عنوان", "منبع", "مجوز", "فعال", "عملیات"],
      rows.map((r) => {
        const toggle = Z.el("button", "ghost", r.active ? "خاموش کردن" : "روشن کردن");
        toggle.type = "button";
        toggle.addEventListener("click", () => run(async () => {
          await Z.request("POST", `${API}/content/${r.id}/active`, { active: !r.active });
          await loadPartnerContent();
        }));
        return [kindName[r.kind] || r.kind, r.level, r.title, r.source, r.licence, r.active ? "بله" : "خیر", toggle];
      }));
  }

  async function savePartnerContent(event) {
    event.preventDefault();
    setError("contentError", "");
    $("contentNotice").hidden = true;
    try {
      await Z.request("POST", `${API}/content`, {
        kind: $("contentKind").value,
        level: $("contentLevel").value,
        title: $("contentTitle").value,
        text: $("contentText").value,
        source: $("contentSource").value,
        licence: $("contentLicence").value,
      });
      $("contentForm").reset();
      $("contentNotice").hidden = false;
      $("contentNotice").textContent = "متن به کتابخانه اضافه شد.";
      await loadPartnerContent();
    } catch (err) {
      setError("contentError", err.message);
    }
  }

  // Shows each part of the partner prompt for the chosen learner. The text goes through textContent only.
  async function showPartnerPrompt() {
    setError("partnerPreviewError", "");
    const id = encodeURIComponent($("partnerLearner").value);
    const data = await Z.request("GET", `${API}/partner-prompt?student_id=${id}`);
    $("partnerParts").replaceChildren(...data.parts.map((part) => {
      const block = Z.el("div", "partner-part");
      block.append(Z.el("h4", "", part.name), Z.el("p", "muted", `منبع: ${part.source}`), Z.el("pre", "ltr-field", part.text));
      return block;
    }));
  }

  async function savePartner(event) {
    event.preventDefault();
    setError("partnerError", "");
    $("partnerNotice").hidden = true;
    const values = {};
    document.querySelectorAll("#partnerFields [data-key]").forEach((field) => {
      values[field.dataset.key] = field.value;
    });
    try {
      const specs = await Z.request("POST", `${API}/partner-settings`, { values });
      renderPartnerNumbers(specs);
      $("partnerNotice").hidden = false;
      $("partnerNotice").textContent = "تنظیمات گفتاریار ذخیره شد.";
    } catch (err) {
      setError("partnerError", err.message);
    }
  }

  // ----- Conversation partner: one learner's levels, notebook and lessons, and the phrase review queue -----

  const PARTNER_LEVELS = ["A1", "A2", "B1", "B2", "C1", "C2"];
  const PARTNER_CRITERIA = [["range", "دامنه"], ["accuracy", "دقت"], ["fluency", "روانی"], ["interaction", "تعامل"], ["coherence", "انسجام"]];

  function partnerNote(text) {
    $("partnerLearnerNotice").hidden = false;
    $("partnerLearnerNotice").textContent = text;
  }

  function shortTime(iso) {
    return iso.slice(0, 16).replace("T", " ");
  }

  async function loadLearnerPartner() {
    const id = $("partnerLearner").value;
    if (!id) return;
    const data = await Z.request("GET", `${API}/learners/${encodeURIComponent(id)}/partner`);
    $("partnerCriteria").replaceChildren(...PARTNER_CRITERIA.map(([key, label]) => {
      const wrap = Z.el("div", "partner-field");
      const select = Z.el("select", "");
      select.id = `partner_criteria_${key}`;
      select.dataset.key = key;
      PARTNER_LEVELS.forEach((level) => select.appendChild(option(level, level)));
      select.value = data.criteria[key];
      wrap.append(Z.el("label", "", label), select);
      return wrap;
    }));
    $("partnerNotebook").value = data.notebook;
    $("partnerVersions").replaceChildren(...data.versions.map((v) => option(String(v.id), `${shortTime(v.created_at)} — ${v.event}`)));
    $("partnerSessions").replaceChildren(...data.sessions.map(partnerSessionRow));
  }

  function partnerSessionRow(s) {
    const row = Z.el("div", "partner-session");
    const engine = s.engine === "new" ? "گفتگوگر" : "روال قدیم";
    row.appendChild(Z.el("span", "", `${shortTime(s.started_at)} — ${engine} — ${s.end_status}`));
    if (s.engine === "new" && (s.end_status === "pending" || s.end_status === "no_evaluation")) {
      const button = Z.el("button", "ghost", "پردازش دوباره");
      button.type = "button";
      button.addEventListener("click", () => run(async () => {
        const result = await Z.request("POST", `${API}/sessions/${s.id}/reprocess`);
        partnerNote(`وضعیت جلسه: ${result.end_status}`);
        await loadLearnerPartner();
      }));
      row.appendChild(button);
    }
    if (s.evaluation) row.appendChild(Z.el("p", "muted", s.evaluation));
    return row;
  }

  function savePartnerCriteria() {
    return run(async () => {
      const values = {};
      document.querySelectorAll("#partnerCriteria [data-key]").forEach((field) => { values[field.dataset.key] = field.value; });
      await Z.request("POST", `${API}/learners/${encodeURIComponent($("partnerLearner").value)}/partner/criteria`, { values });
      partnerNote("پنج معیار ذخیره شد.");
      await loadLearnerPartner();
    });
  }

  function savePartnerNotebook() {
    return run(async () => {
      await Z.request("POST", `${API}/learners/${encodeURIComponent($("partnerLearner").value)}/partner/notebook`, { text: $("partnerNotebook").value });
      partnerNote("دفترچه ذخیره شد و نسخه‌ی تازه ساخته شد.");
      await loadLearnerPartner();
    });
  }

  function revertPartnerNotebook() {
    return run(async () => {
      if (!$("partnerVersions").value) return;
      await Z.request("POST", `${API}/learners/${encodeURIComponent($("partnerLearner").value)}/partner/notebook/revert`, { version_id: Number($("partnerVersions").value) });
      partnerNote("دفترچه به نسخه‌ی قبل برگشت.");
      await loadLearnerPartner();
    });
  }

  async function loadPhraseReview() {
    const rows = await Z.request("GET", `${API}/phrase-review`);
    $("partnerReview").replaceChildren(...(rows.length ? rows.map(reviewRow) : [Z.el("p", "muted", "صف خالی است.")]));
  }

  function reviewRow(item) {
    const row = Z.el("div", "partner-review");
    row.append(Z.el("strong", "ltr-field", item.text), Z.el("span", "muted", ` ${item.situation}`));
    const level = Z.el("select", "");
    PARTNER_LEVELS.forEach((code) => level.appendChild(option(code, code)));
    const add = Z.el("button", "", "افزودن به کتابخانه");
    add.type = "button";
    add.addEventListener("click", () => run(async () => {
      await Z.request("POST", `${API}/phrase-review/${item.id}`, { action: "add", level: level.value, tone: item.register });
      await loadPhraseReview();
    }));
    const dismiss = Z.el("button", "ghost", "رد");
    dismiss.type = "button";
    dismiss.addEventListener("click", () => run(async () => {
      await Z.request("POST", `${API}/phrase-review/${item.id}`, { action: "dismiss" });
      await loadPhraseReview();
    }));
    row.append(level, add, dismiss);
    return row;
  }

  // ----- Curriculum: topic, conversation goal and the points to talk about -----

  // Keeps the current choice of a select when it still exists after the list is refilled.
  function fillSelect(select, pairs) {
    const current = select.value;
    select.innerHTML = "";
    pairs.forEach(([value, label]) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      select.appendChild(option);
    });
    if (pairs.some(([value]) => value === current)) select.value = current;
  }

  let curTopics = [];
  let curOpenId = null;

  function renderTopicTable() {
    fill($("topicTable"), ["شناسه", "موضوع", "هدف گفتگو", "موارد آموزشی", "عملیات"],
      curTopics.map((t) => [
        t.id,
        t.title,
        textCell(t.goal, 60),
        String(t.points.length),
        actions(button("مشاهده", () => openTopic(t.id))),
      ]));
    enableTopicDrag();
  }

  // The rows can be dragged up and down. The order saved here is the order of the lessons for every learner.
  function enableTopicDrag() {
    const rows = [...$("topicTable").querySelectorAll("tr")].slice(1);
    let dragId = null;
    rows.forEach((row, index) => {
      const topicId = curTopics[index] && curTopics[index].id;
      if (!topicId) return;
      row.dataset.topicId = topicId;
      row.draggable = true;
      row.classList.add("drag-row");
      row.addEventListener("dragstart", (event) => {
        dragId = topicId;
        event.dataTransfer.effectAllowed = "move";
        row.classList.add("dragging");
      });
      row.addEventListener("dragend", () => {
        dragId = null;
        row.classList.remove("dragging");
      });
      row.addEventListener("dragover", (event) => {
        if (dragId) event.preventDefault();
      });
      row.addEventListener("drop", (event) => {
        event.preventDefault();
        if (!dragId || dragId === topicId) return;
        moveTopic(dragId, topicId);
      });
    });
  }

  function moveTopic(fromId, toId) {
    const ids = curTopics.map((t) => t.id);
    ids.splice(ids.indexOf(fromId), 1);
    ids.splice(ids.indexOf(toId), 0, fromId);
    return run(async () => {
      await Z.request("PUT", `${API}/curriculum/order`, { ids });
      await loadCurriculum();
    });
  }

  async function loadCurriculum() {
    curTopics = await Z.request("GET", `${API}/curriculum/topics`);
    renderTopicTable();
  }

  function renderPoints(topic) {
    const list = $("curPoints");
    if (!topic.points.length) {
      list.replaceChildren(Z.el("li", "muted", "هنوز موردی ثبت نشده است."));
      return;
    }
    list.replaceChildren(...topic.points.map((point) => {
      const li = Z.el("li", "point-row");
      li.append(Z.el("span", "", point.text), button("حذف", () => removePoint(point)));
      return li;
    }));
  }

  // The dialog holds the full goal and every point, so the list stays short.
  function openTopic(id) {
    const topic = curTopics.find((t) => t.id === id);
    if (!topic) return;
    curOpenId = id;
    $("curDialogTitle").textContent = `${topic.title} (${topic.id})`;
    $("curTitle").value = topic.title;
    $("curGoal").value = topic.goal;
    Z.showError($("curFormError"), "");
    renderPoints(topic);
    $("curDialog").showModal();
  }

  async function saveTopic(event) {
    event.preventDefault();
    Z.showError($("curFormError"), "");
    try {
      await Z.request("PUT", `${API}/curriculum/topics/${curOpenId}`, {
        title: $("curTitle").value.trim(),
        goal: $("curGoal").value.trim(),
      });
      await loadCurriculum();
      openTopic(curOpenId);
    } catch (err) {
      Z.showError($("curFormError"), err.message);
    }
  }

  async function addPoint(event) {
    event.preventDefault();
    await run(async () => {
      await Z.request("POST", `${API}/curriculum/topics/${curOpenId}/points`, { text: $("curPointText").value.trim() });
      $("curPointForm").reset();
      await loadCurriculum();
      openTopic(curOpenId);
    });
  }

  function removePoint(point) {
    return run(async () => {
      if (!confirm(`«${point.text}» حذف شود؟`)) return;
      await Z.request("DELETE", `${API}/curriculum/points/${point.id}`);
      await loadCurriculum();
      openTopic(curOpenId);
    });
  }

// ----- Sign-in and boot -----

  async function signIn(event) {
    event.preventDefault();
    setError("adminLoginError", "");
    try {
      await Z.request("POST", `${API}/login`, { password: $("adminPassword").value });
      $("adminPassword").value = "";
      enterConsole();
    } catch (err) {
      setError("adminLoginError", err.message);
    }
  }

  function enterConsole() {
    show("adminLogin", false);
    show("adminApp", true);
    mountAdminMenu();
    mountAdminNav();
    openTab("consults");
  }

  // The sign-out lives in the profile menu of the header, as it does for the website.
  function mountAdminMenu() {
    const box = document.getElementById("siteActions");
    if (!box) return;
    box.replaceChildren();
    box.appendChild(Z.el("span", "site-greeting", "مدیر"));
    const wrap = Z.el("div", "account-menu");
    const avatar = Z.el("button", "avatar-btn");
    avatar.type = "button";
    avatar.setAttribute("aria-haspopup", "menu");
    avatar.setAttribute("aria-expanded", "false");
    avatar.insertAdjacentHTML("beforeend", '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8.5" r="4"/><path d="M4.5 20.5c1.2-3.6 4-5.5 7.5-5.5s6.3 1.9 7.5 5.5"/></svg>');
    const list = Z.el("div", "account-menu-list");
    list.setAttribute("role", "menu");
    const item = Z.el("button", "account-item danger", "خروج");
    item.type = "button";
    const everywhere = Z.el("button", "account-item danger", "خروج از همه‌ی دستگاه‌ها");
    everywhere.type = "button";
    everywhere.setAttribute("role", "menuitem");
    everywhere.addEventListener("click", signOutEverywhere);
    item.setAttribute("role", "menuitem");
    item.addEventListener("click", signOut);
    list.append(item, everywhere);
    const close = () => {
      list.classList.remove("is-open");
      avatar.setAttribute("aria-expanded", "false");
    };
    avatar.addEventListener("click", (event) => {
      event.stopPropagation();
      const open = !list.classList.contains("is-open");
      list.classList.toggle("is-open", open);
      avatar.setAttribute("aria-expanded", String(open));
    });
    document.addEventListener("click", (event) => {
      if (!event.target.closest(".account-menu")) close();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") close();
    });
    wrap.append(avatar, list);
    box.appendChild(wrap);
  }

  // On a desktop the console sections are listed in the side menu. On a phone they stay as a row under the header.
  function mountAdminNav() {
    const side = document.getElementById("memberNav");
    const tabs = document.querySelector("#adminApp .admin-tabs");
    if (!side || !tabs || !window.matchMedia("(min-width: 761px)").matches) return;
    side.appendChild(tabs);
    side.hidden = false;
    // Every group starts folded. The administrator opens the group they need, and it folds again on its title.
    tabs.querySelectorAll(".admin-group").forEach((group) => {
      group.classList.add("is-closed");
      group.querySelector(".admin-group-title").setAttribute("aria-expanded", "false");
    });
    tabs.querySelectorAll(".admin-group-title").forEach((title) => {
      title.addEventListener("click", () => {
        const group = title.parentElement;
        const closed = group.classList.toggle("is-closed");
        title.setAttribute("aria-expanded", String(!closed));
      });
    });
  }

  // Tabs are only visible when their group is open, so choosing a tab never needs to open a group.

  // ----- Level test question bank -----

  let bankRows = [];

  async function loadBank() {
    bankRows = await Z.request("GET", `${API}/placement-questions`);
    const skillName = { reading: "خواندن", grammar: "دستور و واژگان", listening: "شنیداری" };
    fill($("bankTable"), ["مهارت", "سطح", "سؤال", "گزینه‌ها", "درست", "فعال", "عملیات"],
      bankRows.map((q) => [
        skillName[q.skill] || q.skill,
        q.level,
        q.text,
        q.options.join(" / "),
        String(q.answer),
        q.active ? "بله" : "خیر",
        button("ویرایش", () => editBank(q)),
      ]));
  }

  function editBank(q) {
    $("bankId").value = String(q.id);
    $("bankFormTitle").textContent = `ویرایش سؤال ${q.id}`;
    $("bankSkill").value = q.skill;
    $("bankLevel").value = q.level;
    $("bankText").value = q.text;
    $("bankOptions").value = q.options.join("\n");
    $("bankAnswer").value = String(q.answer);
    $("bankAudio").value = q.audio_text || "";
    $("bankActive").checked = q.active;
  }

  function resetBank() {
    $("bankId").value = "";
    $("bankFormTitle").textContent = "افزودن سؤال";
    $("bankForm").reset();
    $("bankActive").checked = true;
  }

  function saveBank(event) {
    event.preventDefault();
    return run(async () => {
      show("bankError", false);
      const options = $("bankOptions").value.split("\n").map((line) => line.trim()).filter(Boolean);
      const body = {
        skill: $("bankSkill").value,
        level: $("bankLevel").value,
        text: $("bankText").value.trim(),
        options,
        answer: Number($("bankAnswer").value),
        audio_text: $("bankAudio").value.trim(),
        active: $("bankActive").checked,
      };
      const id = $("bankId").value;
      await Z.request("POST", id ? `${API}/placement-questions/${id}` : `${API}/placement-questions`, body);
      $("bankNotice").hidden = false;
      $("bankNotice").textContent = "سؤال ذخیره شد.";
      resetBank();
      await loadBank();
    });
  }

  // ----- Active sign-ins -----

  let sessionGroups = [];
  const selectedSessions = new Set();
  const expandedPeople = new Set();

  async function loadSessions() {
    sessionGroups = await Z.request("GET", `${API}/sessions`);
    const live = new Set(sessionGroups.flatMap((g) => g.sessions.map((s) => s.id)));
    [...selectedSessions].forEach((id) => { if (!live.has(id)) selectedSessions.delete(id); });
    renderSessions();
  }

  function renderSessions() {
    const total = sessionGroups.reduce((n, g) => n + g.sessions.length, 0);
    $("sesCount").textContent = `${sessionGroups.length} کاربر، ${total} نشست`;
    const all = $("sesAll");
    all.checked = total > 0 && selectedSessions.size === total;
    all.indeterminate = selectedSessions.size > 0 && selectedSessions.size < total;
    $("sesRevoke").disabled = selectedSessions.size === 0;
    $("sesRevoke").textContent = selectedSessions.size
      ? `بستن ${selectedSessions.size} نشست انتخاب‌شده`
      : "بستن نشست‌های انتخاب‌شده";
    const list = $("sesList");
    list.replaceChildren();
    if (!sessionGroups.length) {
      list.appendChild(Z.el("p", "muted", "نشست فعالی وجود ندارد."));
      return;
    }
    sessionGroups.forEach((group) => list.appendChild(sessionGroupRow(group)));
  }

  function sessionGroupRow(group) {
    const key = `${group.role}:${group.subject_id}`;
    const ids = group.sessions.map((s) => s.id);
    const picked = ids.filter((id) => selectedSessions.has(id)).length;
    const card = Z.el("div", "card session-group");

    const head = Z.el("div", "session-head");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = picked === ids.length;
    box.indeterminate = picked > 0 && picked < ids.length;
    box.setAttribute("aria-label", "انتخاب همه‌ی نشست‌های این کاربر");
    box.addEventListener("change", () => {
      ids.forEach((id) => (box.checked ? selectedSessions.add(id) : selectedSessions.delete(id)));
      renderSessions();
    });
    const info = Z.el("div", "session-info");
    info.appendChild(Z.el("strong", "", group.name || "—"));
    info.appendChild(Z.el("span", "muted", `${group.role === "guardian" ? "بزرگسال" : "یادگیری خود"} · ${group.contact}`));
    const badge = Z.el("span", "session-badge", `${ids.length} نشست`);
    const toggle = Z.el("button", "ghost session-toggle", expandedPeople.has(key) ? "بستن فهرست" : "نمایش نشست‌ها");
    toggle.type = "button";
    toggle.setAttribute("aria-expanded", String(expandedPeople.has(key)));
    toggle.addEventListener("click", () => {
      if (expandedPeople.has(key)) expandedPeople.delete(key);
      else expandedPeople.add(key);
      renderSessions();
    });
    head.append(box, info, badge, toggle);
    card.appendChild(head);

    if (expandedPeople.has(key)) {
      group.sessions.forEach((session) => {
        const row = Z.el("label", "session-row");
        const one = document.createElement("input");
        one.type = "checkbox";
        one.checked = selectedSessions.has(session.id);
        one.addEventListener("change", () => {
          if (one.checked) selectedSessions.add(session.id);
          else selectedSessions.delete(session.id);
          renderSessions();
        });
        const text = Z.el("span", "session-text");
        text.appendChild(Z.el("span", "", `شروع: ${Z.fmtDateTime(session.started_at)}`));
        text.appendChild(Z.el("span", "muted", `${session.ip || "—"} · ${(session.user_agent || "دستگاه نامشخص").slice(0, 70)}`));
        row.append(one, text);
        card.appendChild(row);
      });
    }
    return card;
  }

  function revokeSessions() {
    const ids = [...selectedSessions];
    if (!ids.length) return;
    if (!confirm(`${ids.length} نشست بسته شود؟ دستگاه‌های مربوط باید دوباره وارد شوند.`)) return;
    return run(async () => {
      const result = await Z.request("POST", `${API}/sessions/revoke`, { ids });
      selectedSessions.clear();
      $("sesNotice").hidden = false;
      $("sesNotice").textContent = `${result.revoked} نشست بسته شد.`;
      await loadSessions();
    });
  }

  // The SMS and payment sections read the same endpoint, but each one saves only its own fields.
  async function loadConnections() {
    return Z.request("GET", `${API}/connections`);
  }

  async function loadSms() {
    const data = await loadConnections();
    $("connSmsProvider").value = data.sms_provider;
    $("connSmsKeyHint").textContent = data.sms_api_key_set ? `کلید فعلی: ${data.sms_api_key_masked}` : "کلیدی ثبت نشده است.";
    $("connSmsTemplate").value = data.sms_otp_template || "";
    $("connSmsKey").value = "";
  }

  async function loadPayment() {
    const data = await loadConnections();
    $("connPayProvider").value = data.payment_provider;
    $("connMerchantHint").textContent = data.zarinpal_merchant_set ? `کد فعلی: ${data.zarinpal_merchant_masked}` : "کدی ثبت نشده است.";
    $("connCallback").textContent = data.callback_url;
    $("connSiteAddress").textContent = data.site_address || "";
    $("connMerchant").value = "";
  }

  function saveSms() {
    return run(async () => {
      const body = {
        sms_provider: $("connSmsProvider").value,
        sms_otp_template: $("connSmsTemplate").value,
      };
      if ($("connSmsKey").value.trim()) body.sms_api_key = $("connSmsKey").value.trim();
      await Z.request("POST", `${API}/connections`, body);
      $("smsNotice").hidden = false;
      $("smsNotice").textContent = "تنظیمات پیامک ذخیره شد.";
      await loadSms();
    });
  }

  // Estimated cost of one 45-minute lesson, using the same rough token assumptions as the planning notes.
  const LESSON_INPUT_MTOK = 0.48;
  const LESSON_OUTPUT_MTOK = 0.012;

  function showModelPrice(model) {
    const entry = (aiCatalog || []).find((m) => m.id === model);
    if (!entry) {
      $("aiModelPrice").textContent = "قیمت این مدل در فهرست نیست. قیمت آن را از سرویس بررسی کنید.";
      return;
    }
    const perLesson = entry.input * LESSON_INPUT_MTOK + entry.output * LESSON_OUTPUT_MTOK;
    $("aiModelPrice").textContent = `${entry.provider}: ورودی ${entry.input} دلار و خروجی ${entry.output} دلار در هر یک میلیون توکن. برآورد تقریبی یک جلسه‌ی ۴۵ دقیقه‌ای: حدود ${perLesson.toFixed(2)} دلار.`;
  }

  let aiCatalog = [];

  // The language model: provider, address, model, and the key shown masked.
  async function loadAi() {
    const data = await loadConnections();
    aiCatalog = data.ai_model_catalog || [];
    $("aiProvider").value = data.ai_provider;
    $("aiBaseUrl").value = data.ai_base_url || "";
    $("aiModel").value = data.ai_model || "";
    $("aiPriceInput").value = data.price_input_per_mtok;
    $("aiPriceOutput").value = data.price_output_per_mtok;
    $("aiModelSelect").replaceChildren(
      option("", "— انتخاب از فهرست —"),
      ...aiCatalog.map((m) => option(m.id, `${m.id} (${m.provider})`)),
    );
    $("aiModelSelect").value = aiCatalog.some((m) => m.id === data.ai_model) ? data.ai_model : "";
    showModelPrice(data.ai_model || "");
    $("aiKeyHint").textContent = data.ai_api_key_set ? `کلید فعلی: ${data.ai_api_key_masked}` : "کلیدی ثبت نشده است.";
    $("aiKey").value = "";
  }

  function saveAi() {
    return run(async () => {
      const body = {
        ai_provider: $("aiProvider").value,
        ai_base_url: $("aiBaseUrl").value.trim(),
        ai_model: $("aiModel").value.trim(),
      };
      if ($("aiPriceInput").value !== "") body.price_input_per_mtok = Number($("aiPriceInput").value);
      if ($("aiPriceOutput").value !== "") body.price_output_per_mtok = Number($("aiPriceOutput").value);
      if ($("aiKey").value.trim()) body.ai_api_key = $("aiKey").value.trim();
      await Z.request("POST", `${API}/connections`, body);
      $("aiNotice").hidden = false;
      $("aiNotice").textContent = "تنظیمات مدل هوش مصنوعی ذخیره شد.";
      await loadAi();
    });
  }

  function savePayment() {
    return run(async () => {
      const body = { payment_provider: $("connPayProvider").value };
      if ($("connMerchant").value.trim()) body.zarinpal_merchant_id = $("connMerchant").value.trim();
      await Z.request("POST", `${API}/connections`, body);
      $("payNotice").hidden = false;
      $("payNotice").textContent = "درگاه پرداخت ذخیره شد.";
      await loadPayment();
    });
  }

  async function signOut() {
    await Z.request("POST", `${API}/logout`).catch(() => {});
    location.reload();
  }

  async function signOutEverywhere() {
    if (!confirm("از همه‌ی دستگاه‌ها خارج شوید؟ همین دستگاه هم خارج می‌شود.")) return;
    await Z.request("POST", `${API}/logout-all`).catch(() => {});
    location.reload();
  }

  document.addEventListener("DOMContentLoaded", async () => {
    Z.initLang();
    window.AdminI18n.refresh();
    fillRequestFilter("consult");
    fillRequestFilter("cooperation");
    $("requestClose").addEventListener("click", closeRequestDialog);
    $("adminLoginForm").addEventListener("submit", signIn);
    $("smsSave").addEventListener("click", saveSms);
    $("paySave").addEventListener("click", savePayment);
    $("aiSave").addEventListener("click", saveAi);
    $("aiModelSelect").addEventListener("change", () => {
      if (!$("aiModelSelect").value) return;
      $("aiModel").value = $("aiModelSelect").value;
      showModelPrice($("aiModel").value);
    });
    $("aiModel").addEventListener("input", () => showModelPrice($("aiModel").value.trim()));

    $("planForm").addEventListener("submit", savePlan);
    $("planAddOpen").addEventListener("click", () => openPlanDialog(null));
    $("planClose").addEventListener("click", () => $("planDialog").close());
    $("packageForm").addEventListener("submit", savePackage);
    $("packageAddOpen").addEventListener("click", () => openPackageDialog(null));
    $("packageClose").addEventListener("click", () => $("packageDialog").close());
    $("bankForm").addEventListener("submit", saveBank);
    $("bankReset").addEventListener("click", resetBank);
    $("sesAll").addEventListener("change", () => {
      sessionGroups.forEach((g) => g.sessions.forEach((s) => ($("sesAll").checked ? selectedSessions.add(s.id) : selectedSessions.delete(s.id))));
      renderSessions();
    });
    $("sesRevoke").addEventListener("click", revokeSessions);
    $("globalForm").addEventListener("submit", saveGlobalPrompt);
    $("partnerForm").addEventListener("submit", savePartner);
    $("rulesForm").addEventListener("submit", savePartnerRules);
    $("policySave").addEventListener("click", savePartnerPolicy);
    $("contentForm").addEventListener("submit", savePartnerContent);
    $("partnerPreview").addEventListener("click", () => run(showPartnerPrompt));
    $("partnerLearner").addEventListener("change", () => run(loadLearnerPartner));
    $("partnerCriteriaSave").addEventListener("click", savePartnerCriteria);
    $("partnerNotebookSave").addEventListener("click", savePartnerNotebook);
    $("partnerRevert").addEventListener("click", revertPartnerNotebook);
    $("voiceForm").addEventListener("submit", addVoice);
    $("globalText").addEventListener("input", updateGlobalCount);
    $("learnerForm").addEventListener("submit", loadLearner);
    $("helpForm").addEventListener("submit", addHelpContent);
    $("curForm").addEventListener("submit", saveTopic);
    $("curPointForm").addEventListener("submit", addPoint);
    $("curClose").addEventListener("click", () => $("curDialog").close());
    $("facetForm").addEventListener("submit", addFacet);
    $("helpEditForm").addEventListener("submit", saveHelpClassification);
    $("helpEditClose").addEventListener("click", () => $("helpEditDialog").close());
    $("setSave").addEventListener("click", saveSettings);
    $("stTemplateSave").addEventListener("click", () => saveSelfTestTemplate($("stTemplate").value));
    $("stTemplateReset").addEventListener("click", async () => {
      if (!confirm("قالب به پیش‌فرض برگردد؟")) return;
      $("stTemplate").value = stDefaultTemplate;
      await saveSelfTestTemplate(stDefaultTemplate);
    });
    $("stRuleForm").addEventListener("submit", addSelfTestRule);
    $("stPreviewForm").addEventListener("submit", previewSelfTest);
    document.querySelectorAll(".admin-tabs .tab").forEach((t) =>
      t.addEventListener("click", () => openTab(t.dataset.tab)));

    // If the admin cookie is still valid, go straight to the console.
    try {
      await Z.request("GET", `${API}/consults`);
      enterConsole();
    } catch (_) {
      show("adminLogin", true);
    }
  });
})();
