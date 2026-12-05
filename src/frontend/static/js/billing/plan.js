(() => {
  const $ = (id) => document.getElementById(id);
  const english = () => document.documentElement.lang === "en";
  const t = (fa, en) => (english() ? en : fa);
  const num = (value) => Number(value || 0).toLocaleString(english() ? "en-US" : "fa-IR");

  // Shows the adult's plan: its name, when the paid period began, when it ends, and the days left.
  function show(plan) {
    $("planName").textContent = (english() ? plan.plan_name_en : plan.plan_name) || (english() ? "No plan yet" : "هنوز پلنی فعال نشده است");
    $("planStarted").textContent = plan.plan_started_at ? Z.fmtDate(plan.plan_started_at) : "—";
    $("planExpires").textContent = plan.plan_expires_at ? Z.fmtDate(plan.plan_expires_at) : "—";
    $("planDays").textContent = String(plan.days_left);
    const allowance = plan.token_allowance || 0;
    $("planTokens").textContent = allowance
      ? `${num(plan.tokens_used)} ${english() ? "of" : "از"} ${num(allowance)} — ${english() ? "left" : "مانده"} ${num(plan.plan_tokens_left)}`
      : "—";
    $("planExtra").textContent = num(plan.extra_tokens_remaining);
    $("planReserved").textContent = num(plan.reserved_plans);
    $("planPercent").textContent = `${plan.tokens_percent}٪`;
    $("planBar").style.width = `${plan.tokens_percent}%`;
    Z.show($("planMeter"), allowance > 0);
    // Three different situations, and each one has its own sentence.
    if (!plan.period_open) {
      $("planStatus").textContent = t("پلن شما فعال نیست. برای ادامه، یک پلن تهیه کنید.", "Your plan is not active. Buy a plan to continue.");
    } else if (!plan.has_active_plan) {
      $("planStatus").textContent = t(
        "توکن‌های پلن شما تمام شده است. برای ادامه، توکن شارژ کنید یا پلن بعدی را رزرو کنید.",
        "Your plan tokens are used up. Buy tokens to continue, or book the next plan.",
      );
    } else {
      $("planStatus").textContent = t("پلن شما فعال است.", "Your plan is active.");
    }
    Z.show($("planStatus"), true);
    Z.show($("planFacts"), true);
    // A plan bought while the running one still has days is booked, not started.
    const hint = $("planReserveHint");
    if (plan.period_open) {
      hint.textContent = t(
        `دوره‌ی فعلی تا ${Z.fmtDate(plan.plan_expires_at)} ادامه دارد. پلنی که الان بخرید رزرو می‌شود و از پایان همین دوره شروع می‌شود.`,
        `The running period ends on ${Z.fmtDate(plan.plan_expires_at)}. A plan bought now is booked and starts when it ends.`,
      );
      Z.show(hint, true);
    } else {
      Z.show(hint, false);
    }
  }

  // Each plan on sale has its own button, so the price and the token allowance are both visible before paying.
  function renderPlans(plans) {
    const box = $("planList");
    box.textContent = "";
    if (!plans.length) {
      box.textContent = t("پلنی برای فروش تعریف نشده است.", "No plan is on sale yet.");
      return;
    }
    for (const plan of plans) {
      const card = Z.el("div", "d-flex flex-column gap-2 border rounded-3 p-3");
      card.appendChild(Z.el("strong", "", english() ? (plan.name_en || plan.name) : plan.name));
      card.appendChild(Z.el("span", "muted", `${num(plan.token_allowance)} ${t("توکن", "tokens")} · ${num(plan.days)} ${t("روز", "days")}`));
      card.appendChild(Z.el("span", "fw-bold", `${num(plan.price_toman)} ${t("تومان", "toman")}`));
      const buy = Z.el("button", "", t("خرید", "Buy"));
      buy.type = "button";
      buy.addEventListener("click", () => pay("/v1/web/billing/checkout", { plan_id: plan.id }, $("planError")));
      card.appendChild(buy);
      box.appendChild(card);
    }
  }

  // Token packages. They never expire and are only used after the plan's own tokens.
  function renderPackages(packages) {
    const box = $("packageList");
    box.textContent = "";
    if (!packages.length) {
      box.textContent = t("بسته‌ی شارژ توکن تعریف نشده است.", "No token package is on sale yet.");
      return;
    }
    for (const pack of packages) {
      const card = Z.el("div", "d-flex flex-column gap-2 border rounded-3 p-3");
      card.appendChild(Z.el("strong", "", english() ? (pack.name_en || pack.name) : pack.name));
      card.appendChild(Z.el("span", "muted", `${num(pack.token_allowance)} ${t("توکن", "tokens")}`));
      card.appendChild(Z.el("span", "fw-bold", `${num(pack.price_toman)} ${t("تومان", "toman")}`));
      const buy = Z.el("button", "", t("خرید", "Buy"));
      buy.type = "button";
      buy.addEventListener("click", () => pay("/v1/web/billing/topup/checkout", { package_id: pack.id }, $("packageError")));
      card.appendChild(buy);
      box.appendChild(card);
    }
  }

  async function pay(path, body, errorBox) {
    Z.showError(errorBox, "");
    try {
      const paid = await Z.request("POST", path, body);
      Z.go(paid.redirect);
    } catch (err) {
      Z.showError(errorBox, err.message);
    }
  }

  // After the gateway returns the buyer here, the result is shown. A failed payment shows its reason in the payments page.
  function showResult() {
    const result = new URLSearchParams(location.search).get("payment");
    if (!result) return;
    const node = $("planNotice");
    node.hidden = false;
    if (result === "paid") {
      node.textContent = t("پرداخت شما موفق بود و به اعتبار شما اضافه شد.", "Your payment went through and was added to your credit.");
    } else {
      node.className = "error";
      node.textContent = t("پرداخت انجام نشد. دلیل آن را در بخش پرداخت‌ها ببینید.", "The payment did not go through. See the reason in the payments page.");
    }
    history.replaceState(null, "", location.pathname);
    // The plan may have just changed, so the header badge and its notice are drawn again.
    Z.initSiteHeader();
  }

  async function load() {
    try {
      show(await Z.request("GET", "/v1/web/billing/plan"));
    } catch (err) {
      Z.showError($("planError"), err.message);
    }
    try {
      renderPlans(await Z.request("GET", "/v1/web/billing/plans"));
    } catch (err) {
      Z.showError($("planError"), err.message);
    }
    try {
      renderPackages(await Z.request("GET", "/v1/web/billing/packages"));
    } catch (err) {
      Z.showError($("packageError"), err.message);
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    Z.initLang();
    showResult();
    load();
  });
})();
