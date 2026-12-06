// Shared helpers for every page. Users never see raw JSON or HTTP codes; errors become plain Persian sentences.
const Z = (() => {
  // The base path the site is served under, set by the server (for example /zaban). Empty at the root of the domain.
  const BASE = window.ZABAN_BASE || "";
  // Puts the base path in front of a root-relative address. Other addresses, and addresses that already have it, are returned as they are.
  function url(path) {
    if (typeof path !== "string" || !path.startsWith("/") || path.startsWith("//")) return path;
    if (!BASE || path === BASE || path.startsWith(BASE + "/")) return path;
    return BASE + path;
  }
  // A page inside the shell's frame knows it is framed, so its header and menu are hidden.
  const inFrame = window.self !== window.top;
  if (inFrame) document.documentElement.classList.add("framed");
  // The member pages open inside the shell (/app), so the header and the menu stay in place while the page changes.
  const MEMBER_PATHS = ["/student", "/plan", "/learning-info", "/level", "/students", "/payments", "/requests", "/referrals"];
  function isMemberPath(path) {
    const clean = String(path).split("?")[0];
    return MEMBER_PATHS.includes(clean);
  }
  // The address the page shows. In the shell it is the page given by ?p=, otherwise it is the page itself.
  function pageUrl() {
    const here = new URL(location.href);
    const local = BASE && here.pathname.startsWith(BASE) ? here.pathname.slice(BASE.length) : here.pathname;
    if (local === "/app") return new URL(BASE + (here.searchParams.get("p") || "/student"), location.origin);
    return here;
  }
  // The address of the page shown, without the base path, so the menu can tell which page it is on.
  function pagePath() {
    const local = pageUrl().pathname;
    return BASE && local.startsWith(BASE) ? (local.slice(BASE.length) || "/") : local;
  }
  // Navigates the window. A member page opens in the shell; from inside the frame the whole window moves.
  function go(path, replace) {
    const dest = isMemberPath(path) ? url("/app?p=" + encodeURIComponent(path)) : url(path);
    const top = inFrame ? window.top : window;
    if (replace) top.location.replace(dest);
    else top.location.href = dest;
  }
  const ERROR_TEXT = [
    ["already taken", "این نام کاربری قبلاً استفاده شده است. یک نام دیگر انتخاب کنید."],
    ["Too many wrong passwords", "چند بار رمز اشتباه وارد شده است. ۱۵ دقیقه بعد دوباره تلاش کنید."],
    ["Invalid or expired code", "کد اشتباه است یا منقضی شده. کد تازه بگیرید."],
    ["Please wait a minute", "لطفاً یک دقیقه صبر کنید، سپس دوباره کد بگیرید."],
    ["Too many codes", "تعداد درخواست کد زیاد شده است. کمی بعد دوباره تلاش کنید."],
    ["This account is suspended", "این حساب موقتاً تعلیق شده است. برای پیگیری با پشتیبانی تماس بگیرید."],
    ["This token package is not available", "این بسته‌ی توکن در حال حاضر در دسترس نیست."],
    ["This plan is not available", "این پلن در حال حاضر در دسترس نیست."],
    ["Your tokens are used up", "توکن‌های شما تمام شده است. برای ادامه، توکن شارژ کنید یا پلن تازه بخرید."],
    ["Enter a valid mobile number", "شماره‌ی موبایل معتبر نیست. مثلاً 09121234567 را وارد کنید."],
    ["Your name is needed", "برای ساخت حساب، نام و نام خانوادگی لازم است."],
    ["can only be chosen before the first lesson", "سطح گفتار و نوشتار فقط قبل از اولین جلسه قابل انتخاب است."],
    ["SMS could not be sent", "پیامک ارسال نشد. لطفاً دوباره تلاش کنید."],
    ["Adults must create", "بزرگسالان باید حساب خودشان را بسازند."],
    ["not ready yet", "سرویس هنوز آماده نیست. کمی بعد دوباره تلاش کنید."],
    ["Choose a plan first", "برای ادامه، ابتدا یک پلن را انتخاب و پرداخت کنید."],
    ["Wrong phone number or password", "شماره موبایل یا رمز عبور درست نیست."],
    ["This teacher code is not valid", "این کد مربی معتبر نیست."],
    ["You cannot choose yourself as your teacher", "نمی‌توانید خودتان را مربی خود انتخاب کنید."],
    ["Please confirm that this is your teacher", "لطفاً تأیید کنید که این مربی شماست."],
    ["Too many wrong passwords", "چند بار رمز اشتباه وارد شده است. ۱۵ دقیقه بعد دوباره تلاش کنید."],
    ["already registered", "این شماره قبلاً ثبت شده است. با همین شماره وارد شوید."],
    ["not registered", "این شماره در سامانه ثبت نشده است. ابتدا ثبت‌نام کنید."],
    ["Only adults can create", "ثبت‌نام در این بخش فقط برای بزرگسالان است."],
    ["Password must", "رمز عبور باید حداقل ۸ نویسه باشد."],
    ["Your name is needed", "برای ثبت‌نام، نام و نام خانوادگی لازم است."],
    ["Too many requests", "تعداد درخواست‌ها زیاد شده است. کمی بعد دوباره تلاش کنید."],
    ["Wrong password", "رمز ورود درست نیست."],
    ["not available", "این پلن در حال حاضر در دسترس نیست."],
    ["Consent is required first", "برای شروع جلسه، ابتدا رضایت خود را ثبت کنید."],
    ["quota", "امکان ادامه‌ی جلسه‌ها فعلاً فراهم نیست. لطفاً با پشتیبانی تماس بگیرید."],
    ["Subscription expired", "اشتراک شما به پایان رسیده است."],
    ["already running", "یک جلسه هم‌اکنون در جریان است."],
    ["This lesson is closed", "این جلسه تمام شده است."],
    ["Please sign in", "لطفاً دوباره وارد شوید."],
    ["Not allowed", "شما اجازه‌ی انجام این کار را ندارید."],
    ["not found", "این مورد پیدا نشد."],
    ["Student not found", "این دانش‌آموز پیدا نشد."],
    ["A password is needed", "برای ساخت حساب ورود، رمز عبور لازم است."],
    ["Consent must be accepted", "برای ادامه، باید رضایت خود را تأیید کنید."],
    ["Enter a valid email", "ایمیل معتبر نیست. مثلاً name@example.com را وارد کنید."],
    ["already used by another", "این ایمیل برای حساب دیگری استفاده شده است."],
    ["current password is not correct", "رمز فعلی درست نیست."],
    ["photo must be", "عکس باید از نوع JPG، PNG یا WebP باشد."],
    ["This program is finished", "این برنامه‌ی یادگیری تمام شده است."],
    ["This test is finished", "این آزمون تمام شده است."],
    ["Level is already set", "سطح این دانش‌آموز قبلاً ثبت شده است."],
    ["This part of the test is not running", "این بخش از آزمون در حال اجرا نیست."],
  ];

  // English messages for the same server errors, matched by the same keys, in the same order.
  const ERROR_TEXT_EN = [
    ["already taken", "This username is already taken. Please choose another one."],
    ["Wrong username or password", "The username or password is wrong."],
    ["Too many wrong passwords", "Too many wrong passwords. Please try again in 15 minutes."],
    ["Invalid or expired code", "The code is wrong or has expired. Please request a new one."],
    ["Please wait a minute", "Please wait a minute, then request a new code."],
    ["Too many codes", "Too many codes were requested. Please try again later."],
    ["This account is suspended", "This account is suspended for now. Contact support to follow up."],
    ["This token package is not available", "This token package is not available right now."],
    ["This plan is not available", "This plan is not available right now."],
    ["Your tokens are used up", "Your tokens are used up. Buy tokens to continue, or buy a new plan."],
    ["Enter a valid mobile number", "Please enter a valid mobile number, for example 09121234567."],
    ["Your name is needed", "Please enter your full name."],
    ["can only be chosen before the first lesson", "The speaking level can only be chosen before the first lesson."],
    ["SMS could not be sent", "The SMS could not be sent. Please try again."],
    ["Adults must create", "Adults must create their own account."],
    ["not ready yet", "The service is not ready yet. Please try again later."],
    ["Choose a plan first", "Please choose and pay for a plan first."],
    ["Wrong phone number or password", "The phone number or password is wrong."],
    ["This teacher code is not valid", "This teacher code is not valid."],
    ["You cannot choose yourself as your teacher", "You cannot choose yourself as your teacher."],
    ["Please confirm that this is your teacher", "Please confirm that this is your teacher."],
    ["Too many wrong passwords", "Too many wrong passwords. Please try again in 15 minutes."],
    ["already registered", "This number is already registered. Please sign in instead."],
    ["not registered", "This number is not registered. Please sign up first."],
    ["Only adults can create", "Only adults can create an account here."],
    ["Password must", "The password must be at least 8 characters."],
    ["Too many requests", "Too many requests. Please try again later."],
    ["Wrong password", "The password is wrong."],
    ["not available", "This plan is not available right now."],
    ["Consent is required first", "Your consent is needed before a lesson can start."],
    ["quota", "Lessons are not available right now. Please contact support."],
    ["Subscription expired", "Your subscription has ended."],
    ["already running", "A lesson is already running."],
    ["This lesson is closed", "This lesson has ended."],
    ["Please sign in", "Please sign in again."],
    ["Not allowed", "You are not allowed to do this."],
    ["not found", "This item was not found."],
    ["Student not found", "This learner was not found."],
    ["A password is needed", "A password is needed to create a sign-in."],
    ["Consent must be accepted", "Your consent must be accepted to continue."],
    ["Enter a valid email", "Please enter a valid email address, for example name@example.com."],
    ["already used by another", "This email is already used by another account."],
    ["current password is not correct", "The current password is not correct."],
    ["photo must be", "The photo must be a JPG, PNG or WebP image."],
    ["This program is finished", "This learning program is finished."],
    ["This test is finished", "This test is finished."],
    ["Level is already set", "The level is already set."],
    ["This part of the test is not running", "This part of the test is not running."],
  ];

  function isEnglish() {
    return document.documentElement.lang === "en";
  }

  // The sentence in the language the page is showing. Used for text built in code.
  function pick(fa, en) {
    return isEnglish() ? en : fa;
  }

  // Picks the message in the language the page is showing, so Persian pages stay Persian.
  function friendly(detail, status) {
    const english = isEnglish();
    // The server lists the missing profile fields after the colon, for example "level, age".
    if (typeof detail === "string" && detail.startsWith("Complete the profile")) {
      const names = english
        ? { level: "level", age: "age", gender: "gender" }
        : { level: "سطح", age: "سن", gender: "جنسیت" };
      const items = detail
        .split(":")
        .pop()
        .split(",")
        .map((key) => names[key.trim()] || key.trim())
        .join(english ? ", " : "، ");
      return english
        ? `Before a lesson starts, complete: ${items}.`
        : `برای شروع جلسه، ابتدا این موارد را کامل کنید: ${items}.`;
    }
    if (typeof detail === "string") {
      const table = english ? ERROR_TEXT_EN : ERROR_TEXT;
      const match = table.find(([key]) => detail.includes(key));
      if (match) return match[1];
    }
    if (status === 401) return english ? "Please sign in again." : "لطفاً دوباره وارد شوید.";
    if (status === 403) return english ? "You are not allowed to do this." : "شما اجازه‌ی انجام این کار را ندارید.";
    if (status === 404) return english ? "This item was not found." : "این مورد پیدا نشد.";
    if (status === 422) return english ? "Please check the form and try again." : "لطفاً مقدارهای فرم را بررسی کنید.";
    if (status === 409) return english ? "This action is not possible right now." : "این کار هم‌اکنون امکان‌پذیر نیست.";
    return english ? "Something went wrong. Please try again." : "مشکلی پیش آمد. لطفاً دوباره تلاش کنید.";
  }

  async function request(method, path, body) {
    const options = { method, credentials: "same-origin", headers: {} };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    let res;
    try {
      res = await fetch(url(path), options);
    } catch (_) {
      // Without a connection the request never reaches the server. The page shows this text where its message goes.
      throw new Error(isEnglish()
        ? "You are offline. Check your internet connection and try again."
        : "اینترنت شما قطع است. وضعیت اتصال اینترنت خود را بررسی کنید و دوباره تلاش کنید.");
    }
    if (res.status === 204) return null;
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const error = new Error(friendly(data.detail, res.status));
      error.status = res.status;
      error.profileIncomplete = typeof data.detail === "string" && data.detail.startsWith("Complete the profile");
      error.retryAfter = Number(res.headers.get("Retry-After")) || 0;
      throw error;
    }
    return data;
  }

  // Reads a server-sent event stream. Each event is passed to onEvent as it arrives.
  async function stream(path, body, onEvent, signal) {
    const options = {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal,
    };
    let res;
    try {
      res = await fetch(url(path), options);
    } catch (err) {
      // A turn the learner cancelled is not an offline error: the caller ignores it.
      if (signal && signal.aborted) throw err;
      throw new Error(isEnglish()
        ? "You are offline. Check your internet connection and try again."
        : "اینترنت شما قطع است. وضعیت اتصال اینترنت خود را بررسی کنید و دوباره تلاش کنید.");
    }
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      const error = new Error(friendly(data.detail, res.status));
      error.status = res.status;
      throw error;
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    const take = (chunk) => {
      for (const line of chunk.split("\n")) {
        if (!line.startsWith("data: ")) continue;
        try {
          onEvent(JSON.parse(line.slice(6)));
        } catch (_) { /* a broken event is ignored; the final event still arrives */ }
      }
    };
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let cut;
      while ((cut = buffer.indexOf("\n\n")) !== -1) {
        take(buffer.slice(0, cut));
        buffer = buffer.slice(cut + 2);
      }
    }
    if (buffer.trim()) take(buffer);
  }

  // The server stores UTC without a timezone marker. Add "Z" so the browser converts it to local time.
  function parseUtc(iso) {
    if (!iso) return null;
    return new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + "Z");
  }

  // Dates and numbers follow the language the visitor chose.
  // The language is read from storage, so it is known before the page's first script runs.
  function currentLang() {
    try { return localStorage.getItem("zaban-lang") === "en" ? "en" : "fa"; } catch (_) { return "fa"; }
  }

  function locale() {
    return currentLang() === "en" ? "en-US" : "fa-IR";
  }

  function fmtDate(iso) {
    const d = parseUtc(iso);
    return d ? d.toLocaleDateString(locale(), { year: "numeric", month: "long", day: "numeric" }) : "—";
  }

  function fmtDateTime(iso) {
    const d = parseUtc(iso);
    return d ? d.toLocaleString(locale(), { year: "numeric", month: "long", day: "numeric", hour: "2-digit", minute: "2-digit" }) : "—";
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }

  function show(node, on) {
    node.hidden = !on;
  }

  // Development only: when no SMS provider is set, the server returns the code and it is filled in here.
  function showDevCode(hint, input, code) {
    if (!code) {
      hint.hidden = true;
      return;
    }
    input.value = code;
    hint.textContent = `حالت آزمایشی: پیامک ارسال نشد. کد ${code} خودکار وارد شد.`;
    hint.hidden = false;
  }

  function showError(node, message) {
    node.textContent = message || "";
    node.hidden = !message;
  }

  // Shows how long a one-time code stays valid. texts.running(time) while it is valid, texts.done once it expires.
  // Returns a function that stops the countdown.
  function codeTimer(node, seconds, texts, onDone) {
    const end = Date.now() + seconds * 1000;
    const locale = isEnglish() ? "en-US" : "fa-IR";
    const tick = () => {
      const left = Math.max(0, Math.ceil((end - Date.now()) / 1000));
      if (left === 0) {
        node.textContent = texts.done;
        clearInterval(timerId);
        if (onDone) onDone();
        return;
      }
      const minutes = Math.floor(left / 60).toLocaleString(locale, { minimumIntegerDigits: 2 });
      const rest = (left % 60).toLocaleString(locale, { minimumIntegerDigits: 2 });
      node.textContent = texts.running(`${minutes}:${rest}`);
    };
    const timerId = setInterval(tick, 1000);
    node.hidden = false;
    tick();
    return () => clearInterval(timerId);
  }

  // Hides the send button and counts down the wait before a new SMS code can be asked for. Then the button comes back.
  // The end time is kept in sessionStorage, so a reload in the same tab does not bring the button back too early.
  function runResendWait(button, node, key, end) {
    try {
      sessionStorage.setItem(key, String(end));
    } catch (_) {
      // Storage can be blocked. The countdown still runs on this page.
    }
    show(button, false);
    return codeTimer(
      node,
      Math.ceil((end - Date.now()) / 1000),
      {
        running: (time) => (isEnglish() ? `Please wait 1 minute: ${time}` : `لطفاً ۱ دقیقه صبر کنید: ${time}`),
        done: "",
      },
      () => {
        try {
          sessionStorage.removeItem(key);
        } catch (_) {
          // Nothing to clean up when storage is blocked.
        }
        show(node, false);
        show(button, true);
      },
    );
  }

  function startResendWait(button, node, key, seconds) {
    return runResendWait(button, node, key, Date.now() + seconds * 1000);
  }

  // Picks up a countdown started earlier in this tab, if it has not run out yet.
  function resumeResendWait(button, node, key) {
    let end = 0;
    try {
      end = Number(sessionStorage.getItem(key)) || 0;
    } catch (_) {
      end = 0;
    }
    if (end <= Date.now()) return () => {};
    return runResendWait(button, node, key, end);
  }

  const STATUS_FA = {
    insufficient_data: "هنوز جلسه‌ی کافی ثبت نشده",
    ahead: "از برنامه جلوتر است",
    on_track: "طبق برنامه پیش می‌رود",
    behind: "کمی از برنامه عقب است",
    well_behind: "فاصله‌ی قابل توجهی با برنامه دارد",
    no_plan: "هنوز برنامه‌ای ثبت نشده",
  };

  const SUGGESTION_FA = {
    insufficient_data: "حداقل ۳ جلسه لازم است تا پیشرفت سنجیده شود.",
    ahead: "می‌توان موضوع سخت‌تری را در نظر گرفت.",
    on_track: "همین مسیر را ادامه دهید.",
    behind: "مرور اشتباه‌های ۳ جلسه‌ی اخیر و یک جلسه‌ی اضافه در این هفته پیشنهاد می‌شود.",
    well_behind: "بهتر است برنامه و سطح اولیه دوباره بررسی شود.",
    no_plan: "برای سنجش پیشرفت، ابتدا یک برنامه بسازید.",
  };

  const LEVEL_FA = {
    A1: "مبتدی", A2: "مقدماتی", B1: "متوسط", B2: "متوسط بالا", C1: "پیشرفته", C2: "تسلط کامل",
  };

  const SESSION_FA = { completed: "کامل شد", active: "در حال انجام", expired: "تمام شد" };

  // Shared language switch for the public pages. Only elements with data-fa / data-en change.
  function applyLang(lang) {
    // Bootstrap has one build for each direction. The page switches between them with the language.
    const bootstrap = document.getElementById("bsCss");
    if (bootstrap) bootstrap.href = lang === "en" ? bootstrap.dataset.ltr : bootstrap.dataset.rtl;
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "en" ? "ltr" : "rtl";
    document.querySelectorAll("[data-fa]").forEach((node) => {
      node.textContent = lang === "en" ? node.dataset.en : node.dataset.fa;
    });
    // Placeholders in forms follow the language too.
    document.querySelectorAll("[data-placeholder-fa]").forEach((node) => {
      node.placeholder = lang === "en" ? node.dataset.placeholderEn : node.dataset.placeholderFa;
    });
    // The header button shows the language in use, and the list marks it.
    const langButton = document.getElementById("langToggle");
    if (langButton) langButton.textContent = lang === "en" ? "EN" : "فا";
    document.querySelectorAll(".lang-menu-list [data-lang]").forEach((node) => {
      node.classList.toggle("active", node.dataset.lang === lang);
    });
    document.querySelectorAll(".account-lang-btn").forEach((node) => {
      node.classList.toggle("active", node.dataset.lang === lang);
    });
    paintThemeToggle();
  }

  // Light or dark theme. Dark is the default. The choice is remembered in this browser.
  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    paintThemeToggle();
  }

  // The button names the theme it will switch to, in the language the page is showing.
  function paintThemeToggle() {
    const button = document.getElementById("themeToggle");
    if (!button) return;
    const english = document.documentElement.lang === "en";
    const light = document.documentElement.dataset.theme === "light";
    const label = light ? (english ? "Dark theme" : "تم تاریک") : (english ? "Light theme" : "تم روشن");
    button.setAttribute("aria-label", label);
    button.title = label;
  }

  let themeReady = false;
  function initTheme() {
    if (themeReady) return;
    themeReady = true;
    let theme = "dark";
    try { theme = localStorage.getItem("zaban-theme") === "light" ? "light" : "dark"; } catch (_) { /* storage blocked */ }
    applyTheme(theme);
    const button = document.getElementById("themeToggle");
    if (button) {
      button.addEventListener("click", () => {
        const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
        try { localStorage.setItem("zaban-theme", next); } catch (_) { /* storage blocked */ }
        applyTheme(next);
      });
    }
    // The member shell shows each page in a frame. A change made in the shell reaches the frame through this event,
    // so the page inside it follows the same theme.
    window.addEventListener("storage", (event) => {
      if (event.key === "zaban-theme") applyTheme(event.newValue === "light" ? "light" : "dark");
    });
  }

  // Runs once per page. Pages may call it again without adding a second click handler.
  let langReady = false;
  function setLanguage(next) {
    try { localStorage.setItem("zaban-lang", next); } catch (_) { /* storage blocked */ }
    applyLang(next);
    closeLangMenu();
    document.dispatchEvent(new Event("zaban:lang"));
  }

  function initLang() {
    if (langReady) return;
    langReady = true;
    let lang = "fa";
    try { lang = localStorage.getItem("zaban-lang") || "fa"; } catch (_) { /* storage blocked */ }
    applyLang(lang);
    // The header language menu: the list chooses Persian or English. Choosing one saves it and shows the page in that language.
    document.querySelectorAll(".lang-menu-list [data-lang]").forEach((item) => {
      item.addEventListener("click", () => setLanguage(item.dataset.lang));
    });
    // A language change made in the shell reaches the page inside the frame through storage; reload it in the new language.
    window.addEventListener("storage", (event) => {
      if (event.key === "zaban-lang") location.reload();
    });
  }

  // A link or button whose words follow the language switch.
  function labelled(tag, className, href, fa, en) {
    const node = el(tag, className, isEnglish() ? en : fa);
    node.dataset.fa = fa;
    node.dataset.en = en;
    if (href) node.href = url(href);
    return node;
  }

  // Resizes the picked photo to a 256 px square JPEG, so it is small enough to store with the profile.
  function readPhoto(file) {
    return new Promise((resolve, reject) => {
      const fail = () => reject(new Error(isEnglish()
        ? "This picture could not be read. Please choose another one."
        : "این عکس خوانده نشد. عکس دیگری انتخاب کنید."));
      if (!file || !file.type.startsWith("image/")) return fail();
      const reader = new FileReader();
      reader.onerror = fail;
      reader.onload = () => {
        const img = new Image();
        img.onerror = fail;
        img.onload = () => {
          const side = Math.min(img.naturalWidth, img.naturalHeight);
          const canvas = document.createElement("canvas");
          canvas.width = 256;
          canvas.height = 256;
          const ctx = canvas.getContext("2d");
          ctx.fillStyle = "#ffffff";
          ctx.fillRect(0, 0, 256, 256);
          ctx.drawImage(img, (img.naturalWidth - side) / 2, (img.naturalHeight - side) / 2, side, side, 0, 0, 256, 256);
          resolve(canvas.toDataURL("image/jpeg", 0.85));
        };
        img.src = reader.result;
      };
      reader.readAsDataURL(file);
    });
  }

  // Opens the profile form (personal details) with the values the server has right now.
  async function openPersonalDetails() {
    const dialog = byId("accInfoDialog");
    showError(byId("accInfoError"), "");
    show(byId("accInfoOk"), false);
    try {
      const me = await request("GET", "/v1/web/user/profile");
      // The name shows above the title, where the phone header has no room for it.
      byId("infoPersonName").textContent = me.name;
      byId("accName").value = me.name;
      byId("accPhone").value = me.phone;
      byId("accEmail").value = me.email;
      byId("accAge").value = me.age == null ? "" : me.age;
      byId("accGender").value = me.gender;
      setPhoto(me.avatar);
    } catch (err) {
      showError(byId("accInfoError"), err.message);
    }
    learnerReady = await hasLearnerProfile();
    dialog.showModal();
  }

  // Whether this adult already has a learner profile. It only checks; it never starts learning.
  let learnerReady = false;
  async function hasLearnerProfile() {
    try {
      await request("GET", "/v1/web/student/details");
      return true;
    } catch (_) {
      return false;
    }
  }

  // The photo shown in the personal-details form. Only a change is sent when the form is saved.
  function byId(id) {
    return document.getElementById(id);
  }

  // Shown when the adult has no photo: a plain silhouette.
  const AVATAR_ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8.5" r="4"/><path d="M4.5 20.5c1.2-3.9 4-6 7.5-6s6.3 2.1 7.5 6"/></svg>';

  function paintAvatar(node, src) {
    node.replaceChildren();
    if (src) {
      const img = el("img", "avatar-img");
      img.src = src;
      img.alt = "";
      node.appendChild(img);
    } else {
      node.insertAdjacentHTML("beforeend", AVATAR_ICON);
    }
  }

  let photoDraft = "";
  let photoChanged = false;
  function setPhoto(src) {
    photoDraft = src || "";
    photoChanged = false;
    paintAvatar(byId("accAvatar"), photoDraft);
  }

  // Wires the two account forms once, on the first page that shows them. onSaved gets the saved profile.
  // ----- Choosing a teacher: the learner enters the teacher's code, checks the name, and confirms -----

  async function loadTeacher() {
    const state = await request("GET", "/v1/web/user/teacher");
    const hasTeacher = Boolean(state.teacher);
    show(byId("accTeacherCurrent"), hasTeacher);
    show(byId("accTeacherChoose"), !hasTeacher);
    if (hasTeacher) byId("accTeacherName").textContent = state.teacher.name;
  }

  async function openTeacherDialog() {
    const dialog = byId("accTeacherDialog");
    showError(byId("accTeacherError"), "");
    show(byId("accTeacherOk"), false);
    show(byId("accTeacherFound"), false);
    byId("accTeacherCode").value = "";
    dialog.showModal();
    try {
      await loadTeacher();
    } catch (err) {
      showError(byId("accTeacherError"), err.message);
    }
  }

  let foundTeacherCode = "";

  async function checkTeacherCode() {
    showError(byId("accTeacherError"), "");
    show(byId("accTeacherFound"), false);
    foundTeacherCode = byId("accTeacherCode").value.trim();
    try {
      const found = await request("POST", "/v1/web/user/teacher/lookup", { code: foundTeacherCode });
      // Only the family name (the last word of the full name) is shown to the learner.
      const parts = found.teacher.name.trim().split(/\s+/);
      byId("accTeacherFoundName").textContent = parts[parts.length - 1];
      show(byId("accTeacherFound"), true);
    } catch (err) {
      showError(byId("accTeacherError"), err.message);
    }
  }

  async function saveTeacher() {
    showError(byId("accTeacherError"), "");
    try {
      await request("PUT", "/v1/web/user/teacher", { code: foundTeacherCode, confirm: true });
      show(byId("accTeacherOk"), true);
      byId("accTeacherOk").textContent = isEnglish() ? "Your teacher is saved." : "مربی شما ثبت شد.";
      await loadTeacher();
    } catch (err) {
      showError(byId("accTeacherError"), err.message);
    }
  }

  async function removeTeacher() {
    showError(byId("accTeacherError"), "");
    try {
      await request("DELETE", "/v1/web/user/teacher");
      show(byId("accTeacherOk"), true);
      byId("accTeacherOk").textContent = isEnglish() ? "You no longer have a teacher." : "مربی شما حذف شد.";
      await loadTeacher();
    } catch (err) {
      showError(byId("accTeacherError"), err.message);
    }
  }

  function setupTeacherForm() {
    byId("accTeacherCheck").addEventListener("click", checkTeacherCode);
    byId("accTeacherSave").addEventListener("click", saveTeacher);
    byId("accTeacherRemove").addEventListener("click", removeTeacher);
  }

  function setupAccountForms(onSaved) {
    setupTeacherForm();
    document.querySelectorAll("#accInfoDialog [data-close], #accPasswordDialog [data-close], #accSignOutDialog [data-close], #accTeacherDialog [data-close], #accPlanDialog [data-close]").forEach((button) => {
      button.addEventListener("click", () => button.closest("dialog").close());
    });
    // A click on the grey area outside a dialog closes it. Clicks inside the box have another target.
    document.querySelectorAll("dialog.account-dialog").forEach((dialog) => {
      dialog.addEventListener("click", (event) => {
        if (event.target === dialog) dialog.close();
      });
    });
    byId("accSignOutConfirm").addEventListener("click", async () => {
      const run = pendingSignOut;
      pendingSignOut = null;
      if (!run) return;
      try {
        await run();
      } catch (err) {
        showError(byId("accSignOutError"), err.message);
      }
    });
    byId("accAvatarPick").addEventListener("click", () => byId("accAvatarFile").click());
    byId("accAvatarRemove").addEventListener("click", () => {
      photoDraft = "";
      photoChanged = true;
      paintAvatar(byId("accAvatar"), "");
    });
    byId("accAvatarFile").addEventListener("change", async (event) => {
      const file = event.target.files[0];
      event.target.value = "";
      showError(byId("accInfoError"), "");
      try {
        photoDraft = await readPhoto(file);
        photoChanged = true;
        paintAvatar(byId("accAvatar"), photoDraft);
      } catch (err) {
        showError(byId("accInfoError"), err.message);
      }
    });
    byId("accInfoForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      showError(byId("accInfoError"), "");
      show(byId("accInfoOk"), false);
      const body = {
        full_name: byId("accName").value.trim(),
        email: byId("accEmail").value.trim(),
        age: byId("accAge").value ? Number(byId("accAge").value) : null,
        gender: byId("accGender").value || null,
      };
      if (photoChanged) body.avatar = photoDraft;
      try {
        const saved = await request("PUT", "/v1/web/user/profile", body);
        // The learner profile keeps its own copy of age and gender, so it follows the profile when it exists.
        if (learnerReady) {
          await request("PUT", "/v1/web/student/details", { age: body.age, gender: body.gender });
        }
        onSaved(saved);
        setPhoto(saved.avatar);
        byId("accInfoOk").textContent = isEnglish() ? "Saved." : "ذخیره شد.";
        show(byId("accInfoOk"), true);
      } catch (err) {
        showError(byId("accInfoError"), err.message);
      }
    });
    byId("accPasswordForm").addEventListener("submit", async (event) => {
      event.preventDefault();
      showError(byId("accPwError"), "");
      show(byId("accPwOk"), false);
      if (byId("accPwNew").value !== byId("accPwRepeat").value) {
        showError(byId("accPwError"), isEnglish() ? "The two new passwords do not match." : "دو رمز جدید یکسان نیست.");
        return;
      }
      try {
        await request("POST", "/v1/web/user/password", {
          current_password: byId("accPwCurrent").value,
          new_password: byId("accPwNew").value,
        });
        event.target.reset();
        byId("accPwOk").textContent = isEnglish() ? "Your new password is saved." : "رمز جدید ذخیره شد.";
        show(byId("accPwOk"), true);
      } catch (err) {
        showError(byId("accPwError"), err.message);
      }
    });
  }

  // An adult opens their own learning from the menu. The server sets the learner sign-in, then the learner page opens.
  async function startOwnLearning(event) {
    event.preventDefault();
    try {
      await request("POST", "/v1/web/user/self");
      go("/student");
    } catch (err) {
      window.alert(err.message);
    }
  }

  // The action waits until the visitor confirms in the dialog, so a mis-tap does not sign them out.
  let pendingSignOut = null;
  function askSignOut(question, action) {
    byId("accSignOutQuestion").textContent = question;
    show(byId("accSignOutError"), false);
    pendingSignOut = action;
    byId("accSignOutDialog").showModal();
  }

  async function signOut() {
    await request("POST", "/v1/web/logout").catch(() => {});
    go("/");
  }

  // Ends every sign-in for this adult and their own learning, on every device. Only the adult can do this.
  async function signOutEverywhere() {
    await request("POST", "/v1/web/user/logout-all").catch(() => {});
    go("/");
  }

  // Set by each build of the menu. The document-level listeners are added only once, in initSiteHeader.
  let closeAccountMenu = () => {};
  // Set by each build of the header, so the one-time form wiring always updates the current name and photo.
  let onProfileSaved = () => {};
  let headerWired = false;

  // The plan notice: a badge on the profile button while the plan is ending or gone, and a dialog behind it.
  // The numbers come from GET /v1/web/me, so the server stays the only place that decides a plan's state.
  function planNotice(me) {
    const days = Number(me.days_left || 0);
    const warnDays = Number(me.plan_warn_days || 7);
    const tokens = Number(me.plan_tokens_left || 0) + Number(me.extra_tokens_left || 0);
    const base = {
      days,
      expires: me.plan_expires_at || null,
      name: me.plan_name || "",
      nameEn: me.plan_name_en || me.plan_name || "",
    };
    if (!me.period_open) return { ...base, kind: "ended" };
    if (tokens <= 0) return { ...base, kind: "tokens" };
    if (days <= warnDays) return { ...base, kind: "ending" };
    return null;
  }

  function planDays(notice) {
    return notice.days.toLocaleString(isEnglish() ? "en-US" : "fa-IR");
  }

  function planBadgeLabel(notice) {
    if (notice.kind === "ended") return pick("پلن فعالی ندارید", "No active plan");
    if (notice.kind === "tokens") return pick("اعتبار توکن‌های پلن تمام شده است", "Your plan tokens are used up");
    return pick(`${planDays(notice)} روز تا پایان پلن`, `${planDays(notice)} days left on your plan`);
  }

  function planMenuLabel(notice) {
    if (notice.kind === "ended") return pick("وضعیت پلن — پلن فعالی ندارید", "Plan status — no active plan");
    if (notice.kind === "tokens") return pick("وضعیت پلن — توکن‌ها تمام شده", "Plan status — tokens are used up");
    return pick(`وضعیت پلن — ${planDays(notice)} روز باقی مانده`, `Plan status — ${planDays(notice)} days left`);
  }

  function planNoticeCopy(notice) {
    const days = planDays(notice);
    const date = notice.expires ? fmtDate(notice.expires) : "";
    const name = isEnglish() ? notice.nameEn : notice.name;
    if (notice.kind === "ended") {
      return notice.expires
        ? {
            title: pick("پلن فعالی ندارید", "Your plan has ended"),
            text: pick(
              "دورهٔ پلن شما به پایان رسیده است. برای ادامهٔ یادگیری یک پلن بخرید یا پلن قبلی را تمدید کنید.",
              "Your plan period has ended. Buy a plan or renew the last one to keep learning.",
            ),
          }
        : {
            title: pick("پلن فعالی ندارید", "No active plan"),
            text: pick(
              "هنوز پلن فعالی ندارید. برای شروع یادگیری یک پلن بخرید.",
              "You do not have an active plan yet. Buy a plan to start learning.",
            ),
          };
    }
    if (notice.kind === "tokens") {
      return {
        title: pick("اعتبار توکن‌های پلن تمام شده", "Your plan tokens are used up"),
        text: pick(
          `${days} روز از دوره باقی مانده است (تا ${date})، اما توکن‌های پلن مصرف شده‌اند. یک بستهٔ شارژ بخرید یا پلن بعدی را رزرو کنید.`,
          `${days} days are left in this period (until ${date}), but the plan tokens are used up. Buy a token package or book the next plan.`,
        ),
      };
    }
    return {
      title: pick("پلن شما رو به پایان است", "Your plan is ending soon"),
      text: pick(
        `${days} روز از اعتبار پلن${name ? ` «${name}»` : ""} باقی مانده است (تا ${date}). برای اینکه درس‌ها قطع نشود، پلن را تمدید کنید.`,
        `${days} days are left on your${name ? ` "${name}"` : ""} plan (until ${date}). Renew it so your lessons do not stop.`,
      ),
    };
  }

  let currentPlanNotice = null;

  function renderPlanNotice() {
    const dialog = byId("accPlanDialog");
    if (!dialog || !currentPlanNotice) return;
    const copy = planNoticeCopy(currentPlanNotice);
    byId("accPlanTitle").textContent = copy.title;
    byId("accPlanText").textContent = copy.text;
  }

  function openPlanNotice(notice) {
    currentPlanNotice = notice;
    renderPlanNotice();
    const dialog = byId("accPlanDialog");
    if (dialog && !dialog.open) dialog.showModal();
  }

  // The profile photo in the header. Its menu holds the account items and sign-out.
  function buildAccountMenu(signedIn, avatarSrc, name, notice) {
    const wrap = el("div", "account-menu");
    const avatar = el("button", "avatar-btn");
    avatar.type = "button";
    avatar.setAttribute("aria-haspopup", "menu");
    avatar.setAttribute("aria-expanded", "false");
    paintAvatar(avatar, avatarSrc);

    const list = el("div", "account-menu-list");
    list.setAttribute("role", "menu");
    // The language switch is the first thing in the profile menu, before the name and the account items.
    const langRow = el("div", "account-lang");
    [["fa", "فارسی"], ["en", "English"]].forEach(([code, label]) => {
      const button = el("button", "account-lang-btn", label);
      button.type = "button";
      button.dataset.lang = code;
      button.classList.toggle("active", code === currentLang());
      button.addEventListener("click", () => {
        setLanguage(code);
        close();
      });
      langRow.appendChild(button);
    });
    list.appendChild(langRow);
    list.appendChild(el("div", "account-sep"));
    // On a phone the name is not beside the photo, so it leads the menu instead.
    const who = el("div", "account-menu-name d-md-none px-2 pb-2 small text-secondary");
    who.textContent = name || "";
    list.appendChild(who);
    const close = () => {
      list.classList.remove("is-open");
      avatar.setAttribute("aria-expanded", "false");
    };
    // The plan row is the first account item, so the way to the plan page is never hidden.
    if (notice) {
      const planRow = el("button", "account-item plan-item", planMenuLabel(notice));
      planRow.type = "button";
      planRow.setAttribute("role", "menuitem");
      planRow.addEventListener("click", () => {
        close();
        openPlanNotice(notice);
      });
      list.appendChild(planRow);
    }
    const addItem = (fa, en, action, extraClass) => {
      const item = labelled("button", extraClass ? `account-item ${extraClass}` : "account-item", null, fa, en);
      item.type = "button";
      item.setAttribute("role", "menuitem");
      item.addEventListener("click", () => {
        close();
        action();
      });
      list.appendChild(item);
    };
    addItem("اطلاعات شخصی", "Personal details", openPersonalDetails);
    addItem("تعیین مربی", "Choose a teacher", openTeacherDialog);
    addItem("تغییر رمز عبور", "Change password", () => byId("accPasswordDialog").showModal());
    addItem("درخواست‌های شما", "Your requests", () => { go("/requests"); });
    addItem("کد معرف من", "My referral code", () => { go("/referrals"); });
    addItem("پرداخت‌های شما", "Your payments", () => {
      go("/payments");
    });
    list.appendChild(el("div", "account-sep"));
    addItem("خروج", "Sign out", () => askSignOut(
      isEnglish() ? "Are you sure you want to sign out?" : "آیا برای خروج اطمینان دارید؟",
      () => signOut(),
    ));
    {
      addItem("خروج از همه‌ی دستگاه‌ها", "Sign out of all devices", () => askSignOut(
        isEnglish()
          ? "Are you sure you want to sign out of all devices? You will need your password to sign in again."
          : "آیا برای خروج از همه‌ی دستگاه‌ها اطمینان دارید؟ دوباره باید با رمز عبور وارد شوید.",
        signOutEverywhere,
      ), "danger");
    }

    // The click is not stopped here, so the other menus (the phone menu, the language list, a drop-down) see it and close.
    avatar.addEventListener("click", () => {
      const open = !list.classList.contains("is-open");
      // The menu opens from the side of the button it belongs to: a button on the left opens to the right, and the reverse.
      const box = avatar.getBoundingClientRect();
      list.dataset.side = box.left + box.width / 2 < window.innerWidth / 2 ? "left" : "right";
      list.classList.toggle("is-open", open);
      avatar.setAttribute("aria-expanded", String(open));
    });
    closeAccountMenu = close;
    wrap.append(avatar, list);
    // The dot sits on the corner of the photo and opens the plan notice instead of the menu.
    // It carries no number: the days are read in the dialog.
    if (notice) {
      const dot = el("button", "plan-dot");
      dot.type = "button";
      dot.setAttribute("aria-label", planBadgeLabel(notice));
      dot.append(el("span", "plan-dot-core"));
      dot.addEventListener("click", () => {
        close();
        openPlanNotice(notice);
      });
      wrap.append(dot);
    }
    return { wrap, avatar };
  }

  // Shows who is signed in on this browser. A visitor who is signed out keeps the static "ورود" menu.
  // A sign-in that is missing is normal here, so each check only decides which buttons appear.
  async function initSiteHeader() {
    const box = document.getElementById("siteActions");
    if (!box) return;
    const signedIn = [];
    let me = null;
    try {
      me = await request("GET", "/v1/web/me");
      signedIn.push("student");
    } catch (_) { /* not signed in */ }
    if (!signedIn.length) {
      box.dataset.state = "guest";
      return;
    }
    // A member page opened on its own address moves into the shell, so the header and the menu stay in place.
    const direct = BASE && location.pathname.startsWith(BASE) ? location.pathname.slice(BASE.length) : location.pathname;
    if (!inFrame && direct !== "/app" && isMemberPath(direct)) {
      location.replace(url("/app?p=" + encodeURIComponent(direct + location.search)));
      return;
    }
    const greeting = me.name;
    const teaches = me.students || 0;
    // Inside the member frame the header is hidden and the shell owns it, so the notice is drawn only there.
    const notice = inFrame ? null : planNotice(me);

    // The logo and the home link go to the public home page for everyone, signed in or not.

    let profile = { avatar: "" };
    try {
      profile = await request("GET", "/v1/web/user/profile");
    } catch (_) { /* the header still works without the photo */ }

    box.replaceChildren();
    // The photo comes first and opens the account menu; the name follows it.
    const nameNode = el("span", "site-greeting", greeting);
    const menu = buildAccountMenu(signedIn, profile.avatar, greeting, notice);
    box.append(menu.wrap, nameNode);
    box.dataset.state = "member";
    // An ended plan shows the notice once per browser session, so it is seen without hunting for the badge.
    if (notice && notice.kind === "ended") {
      let seen = false;
      try { seen = sessionStorage.getItem("zaban-plan-notice") === "1"; } catch (_) { /* storage blocked */ }
      if (!seen) {
        try { sessionStorage.setItem("zaban-plan-notice", "1"); } catch (_) { /* storage blocked */ }
        openPlanNotice(notice);
      }
    }
    // Signed in, the language switch lives in the profile menu; guests keep it in the header.
    const headerLang = document.querySelector("#siteTools .lang-menu");
    if (headerLang) headerLang.hidden = true;

    onProfileSaved = (saved) => {
      nameNode.textContent = saved.name;
      paintAvatar(menu.avatar, saved.avatar);
    };
    if (!headerWired) {
      headerWired = true;
      setupAccountForms((saved) => onProfileSaved(saved));
      // Clicking outside the menu, or pressing Escape, closes it.
      document.addEventListener("click", (event) => {
        if (!event.target.closest(".account-menu")) closeAccountMenu();
      });
      document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") closeAccountMenu();
      });
      // The plan dialog is filled in code, so a language change redraws its words.
      document.addEventListener("zaban:lang", renderPlanNotice);
      const planBuy = byId("accPlanBuy");
      if (planBuy) {
        planBuy.addEventListener("click", () => {
          byId("accPlanDialog").close();
          go("/plan");
        });
      }
    }

    // The side menu of the signed-in area. Every learning tab is an entry of its own, next to the account pages.
    const path = pagePath();
    const tool = new URLSearchParams(pageUrl().search).get("tab");
    const onLearnerPage = path === "/student";
    const learnerSignedIn = signedIn.length > 0;
    const items = [];
    // Only one item is current at a time: free talk is its own entry, and the learning tabs follow the page's active tab.
    const onFreeTalk = onLearnerPage && new URLSearchParams(pageUrl().search).get("free") === "1";
    const learnerItem = (tab, fa, en) => ({
      // Every entry names its tab. The side menu is drawn in the shell page, so a click here moves the frame to the
      // page's address; without ?tab the learner page would open its first tab (the dashboard) instead of this one.
      href: `/student?tab=${tab}`,
      fa,
      en,
      tab,
      active: onLearnerPage && !onFreeTalk && (tool || "report") === tab,
      startOwn: !learnerSignedIn,
    });
    // The side menu, in this order. A divider line separates the groups, and the teachers' group sits between two lines.
    const divider = { divider: true };
    // The dashboard is the first entry: it is the page that opens when the learner area opens.
    items.push({ ...learnerItem("report", "داشبورد", "Dashboard"), primary: true });
    items.push({ ...learnerItem("lesson", "جلسه", "Lesson"), primary: true });
    // Free conversation (section 4.1) opens on the learner page, in the same chat, without a time limit.
    items.push({ href: "/student?free=1", fa: "گفتگوی آزاد", en: "Free talk", active: onFreeTalk, primary: true });
    items.push({ ...learnerItem("test", "آزمون‌ها", "Tests"), primary: true });
    items.push(learnerItem("accent", "لهجه", "Accent"));
    items.push({ href: "/learning-info", fa: "اطلاعات آموزشی", en: "Learning details", active: path === "/learning-info" });
    items.push(divider);
    items.push(learnerItem("help", "کمک‌آموزشی", "Help"));
    items.push({ href: "/level", fa: "تعیین سطح", en: "Set level", active: path === "/level" });
    items.push({ href: "/plan", fa: "پلن و اعتبار", en: "Plan and credit", active: path === "/plan" });
    // "My students" appears once at least one adult has chosen this account as their teacher.
    if (teaches > 0) {
      items.push(divider);
      items.push({ href: "/students", fa: "دانش‌آموزان من", en: "My students", active: path === "/students" });
      items.push(divider);
    }

    const nav = document.getElementById("memberNav");
    const header = document.querySelector(".site-header");
    if (header) header.dataset.member = String(signedIn.length > 0);
    if (nav) {
      nav.replaceChildren();
      sideTabLinks = [];
      // The main items stay in the bar on a phone. The others sit in a sheet that «بیشتر» opens. On a computer the sheet is part of the column.
      const sheet = el("div", "side-sheet");
      items.forEach((item) => {
        const target = item.primary ? nav : sheet;
        if (item.divider) {
          target.appendChild(el("div", "side-divider"));
          return;
        }
        const group = el("div", "side-group");
        const link = labelled("a", "side-item", item.href, item.fa, item.en);
        if (item.active) link.setAttribute("aria-current", "page");
        if (item.startOwn) link.addEventListener("click", startOwnLearning);
        if (item.tab && onLearnerPage && !onFreeTalk) {
          // On the learner page the entry opens the page's own tab without a reload, and the address follows it.
          link.addEventListener("click", (event) => {
            const button = document.querySelector(`#appView .tab[data-tab="${item.tab}"]`);
            if (!button) return;
            event.preventDefault();
            button.click();
            history.replaceState(null, "", url(item.href));
          });
          sideTabLinks.push([item.tab, link]);
        }
        if (!item.primary) link.addEventListener("click", () => nav.classList.remove("is-more-open"));
        group.appendChild(link);
        target.appendChild(group);
      });
      nav.appendChild(sheet);
      // The «more» button is an icon with three lines, the usual sign for more items.
      const more = el("button", "side-more-btn");
      more.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg>';
      more.type = "button";
      more.setAttribute("aria-label", isEnglish() ? "More" : "بیشتر");
      more.title = isEnglish() ? "More" : "بیشتر";
      more.setAttribute("aria-expanded", "false");
      more.addEventListener("click", () => {
        const open = nav.classList.toggle("is-more-open");
        more.setAttribute("aria-expanded", String(open));
      });
      nav.appendChild(more);
      // «more» is marked current only when the open page is one of the items in the sheet.
      if (items.some((item) => !item.primary && !item.divider && item.active)) more.setAttribute("aria-current", "page");
      sideMore = { nav, more };
      wireSideMore();
      nav.hidden = !items.length;
    }
    const tabs = onLearnerPage && !onFreeTalk ? document.querySelector("#appView .tabs") : null;
    if (tabs) {
      if (learnObserver) learnObserver.disconnect();
      const sync = () => markSideTab(tabs.querySelector(".tab.is-active")?.dataset.tab || tool || "report");
      learnObserver = new MutationObserver(sync);
      learnObserver.observe(tabs, { subtree: true, attributes: true, childList: true });
      sync();
    }
  }

  // The learner page's tabs are the side menu's entries. Each entry opens the page's own tab; the marked entry follows the active tab.
  let learnObserver = null;
  let sideTabLinks = [];
  // The «more» sheet of a phone: it is closed by a tap outside it, or by Escape.
  let sideMore = null;
  let sideMoreWired = false;
  function closeSideMore() {
    if (!sideMore) return;
    sideMore.nav.classList.remove("is-more-open");
    sideMore.more.setAttribute("aria-expanded", "false");
  }
  function wireSideMore() {
    if (sideMoreWired) return;
    sideMoreWired = true;
    document.addEventListener("click", (event) => {
      if (sideMore && !sideMore.nav.contains(event.target)) closeSideMore();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") closeSideMore();
    });
  }

  function markSideTab(current) {
    sideTabLinks.forEach(([tab, link]) => {
      if (tab === current) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  }

  // Blocks marked .reveal rise in once they reach the screen. Each one animates only once.
  function initReveal() {
    const items = document.querySelectorAll(".reveal");
    if (!items.length) return;
    if (!("IntersectionObserver" in window)) {
      items.forEach((node) => node.classList.add("is-visible"));
      return;
    }
    const observer = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("is-visible");
        observer.unobserve(entry.target);
      });
    }, { threshold: 0.12 });
    items.forEach((node) => observer.observe(node));
  }

  // A question with two answers. Only the yes button resolves true, so nothing is cancelled without a second click.
  function confirmDialog(question, yesText, noText) {
    return new Promise((resolve) => {
      const dialog = el("dialog", "account-dialog");
      const text = el("p", "", question);
      const no = el("button", "ghost", noText);
      no.type = "button";
      const yes = el("button", "", yesText);
      yes.type = "button";
      const actions = el("div", "dialog-actions");
      actions.append(no, yes);
      dialog.append(text, actions);
      document.body.appendChild(dialog);
      const finish = (answer) => {
        dialog.close();
        resolve(answer);
      };
      yes.addEventListener("click", () => finish(true));
      no.addEventListener("click", () => finish(false));
      dialog.addEventListener("close", () => {
        dialog.remove();
        resolve(false);
      });
      dialog.showModal();
    });
  }

  // Level bars for a microphone: while it listens, the bars in `box` move with the sound it hears.
  // Without the bars the recording still works, because the blue microphone already shows that it is on.
  // On a touch screen the bars are left out: a second microphone stream stops the phone's speech recognition from hearing anything.
  const TOUCH_SCREEN = window.matchMedia("(pointer: coarse)").matches;

  function levelMeter(box) {
    let run = 0;
    let stopper = null;
    return {
      async start() {
        if (TOUCH_SCREEN) return;
        const current = ++run;
        const bars = box.querySelectorAll("span");
        box.hidden = false;
        try {
          const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
          if (current !== run) {
            stream.getTracks().forEach((t) => t.stop());
            return;
          }
          const context = new (window.AudioContext || window.webkitAudioContext)();
          // A new audio context can start suspended; without resuming it the bars would stay flat.
          if (context.state === "suspended") await context.resume();
          const analyser = context.createAnalyser();
          analyser.fftSize = 256;
          analyser.smoothingTimeConstant = 0.4;
          context.createMediaStreamSource(stream).connect(analyser);
          const data = new Uint8Array(analyser.fftSize);
          // Each bar has its own height in the wave, so the row looks like a voice, not a flat block.
          const shape = Array.from(bars, (_, i) => 0.55 + 0.45 * Math.abs(Math.sin(i * 1.7)));
          // The tallest bar: 30px in a row under the lesson's microphone, less in a small box beside a microphone (data-max).
          const top = Number(box.dataset.max) || 30;
          // A timer, not an animation frame: the bars keep moving even when the browser pauses frames.
          let timer = null;
          const draw = () => {
            analyser.getByteTimeDomainData(data);
            let sum = 0;
            data.forEach((v) => { const x = (v - 128) / 128; sum += x * x; });
            // Speech is quiet: the gain makes ordinary talking fill the bars.
            const level = Math.min(1, Math.sqrt(sum / data.length) * 5);
            bars.forEach((bar, i) => {
              bar.style.height = `${Math.max(4, Math.round(level * shape[i] * top))}px`;
            });
          };
          draw();
          timer = setInterval(draw, 60);
          stopper = () => {
            clearInterval(timer);
            stream.getTracks().forEach((t) => t.stop());
            context.close();
          };
        } catch (err) {
          // The recording still works without the bars; the reason is kept for a developer.
          console.warn("Level bars are off:", err);
        }
      },
      stop() {
        run++;
        if (stopper) stopper();
        stopper = null;
        box.hidden = true;
      },
    };
  }

  // ----- Microphone access -----
  // Speech results on phones (Chrome on Android with continuous listening) can keep earlier interim entries
  // in event.results, so joining the whole list writes the same word again and again. Take every final piece
  // once and only the newest interim piece. `state` belongs to one recognizer and is passed back on each event.
  function speechTranscript(event, state) {
    const seen = state.seen || (state.seen = new Set());
    const finals = state.finals || (state.finals = []);
    let interim = "";
    const start = typeof event.resultIndex === "number" ? event.resultIndex : 0;
    for (let i = start; i < event.results.length; i++) {
      const result = event.results[i];
      const text = ((result[0] && result[0].transcript) || "").trim();
      if (!text) continue;
      if (result.isFinal) {
        if (seen.has(i)) continue;
        seen.add(i);
        finals.push(text);
      } else {
        interim = text;
      }
    }
    return [...finals, interim].filter(Boolean).join(" ").replace(/\s+/g, " ").trim();
  }

  // The browser allows the microphone only on a secure page: https, or localhost during development.
  // Asking once here gives the page a clear reason when it fails, instead of a silent "not allowed".
  async function micPermission() {
    if (!window.isSecureContext) return { ok: false, reason: "insecure" };
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      return { ok: false, reason: "unsupported" };
    }
    // On a touch screen a separate microphone stream can stop the phone's speech recognition from hearing anything.
    // There the recognizer asks for permission itself, and its error is shown with the same guide.
    if (TOUCH_SCREEN) return { ok: true };
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      stream.getTracks().forEach((track) => track.stop());
      return { ok: true };
    } catch (err) {
      const name = (err && err.name) || "";
      if (name === "NotAllowedError" || name === "SecurityError") return { ok: false, reason: "denied" };
      if (name === "NotFoundError" || name === "DevicesNotFoundError") return { ok: false, reason: "no-device" };
      if (name === "NotReadableError" || name === "TrackStartError") return { ok: false, reason: "busy" };
      return { ok: false, reason: "error" };
    }
  }

  // A short, bilingual guide for each reason. `retry` runs again inside the button tap, so the browser can ask again.
  function micHelp(reason, retry) {
    const english = isEnglish();
    const copy = {
      insecure: english
        ? ["Microphone needs a secure page", "This page was opened over http. Open the site with https:// (or ask the site owner to enable a secure certificate). You can type your answer in the meantime."]
        : ["میکروفون به نشانی امن نیاز دارد", "این صفحه با http باز شده است. سایت را با https:// باز کنید یا از مدیر بخواهید گواهی امن را فعال کند. تا آن زمان می‌توانید تایپ کنید."],
      denied: english
        ? ["Microphone is blocked", "The browser has blocked the microphone for this site. Click the lock or microphone icon in the address bar, set Microphone to Allow, then reload the page. You can also allow this site in browser settings under Site settings > Microphone."]
        : ["میکروفون بسته است", "مرورگر اجازه‌ی میکروفون را برای این سایت بسته است. روی آیکن قفل یا میکروفون در نوار نشانی بزنید، «میکروفون» را روی «اجازه» بگذارید و صفحه را دوباره بارگذاری کنید. در تنظیمات مرورگر هم از بخش «تنظیمات سایت» > «میکروفون» می‌توانید این سایت را مجاز کنید."],
      unsupported: english
        ? ["This browser cannot hear you", "Use Chrome or Edge to turn speech into text. Typing still works."]
        : ["این مرورگر صدا را به متن تبدیل نمی‌کند", "برای تبدیل گفتار به متن از Chrome یا Edge استفاده کنید. تایپ همچنان کار می‌کند."],
      "no-device": english
        ? ["No microphone found", "Connect a microphone and try again."]
        : ["میکروفونی پیدا نشد", "یک میکروفون وصل کنید و دوباره تلاش کنید."],
      busy: english
        ? ["Microphone is busy", "Another app is using the microphone. Close it and try again."]
        : ["میکروفون مشغول است", "برنامه‌ی دیگری از میکروفون استفاده می‌کند. آن را ببندید و دوباره تلاش کنید."],
      network: english
        ? ["Speech service is unreachable", "Turning speech into text uses the browser's online service, which some networks block. Check your connection or type instead."]
        : ["سرویس تبدیل گفتار در دسترس نیست", "تبدیل گفتار به متن از سرویس آنلاین مرورگر استفاده می‌کند که در بعضی شبکه‌ها مسدود است. اتصال اینترنت را بررسی کنید یا تایپ کنید."],
      error: english
        ? ["Microphone did not start", "Try again, or type your answer instead."]
        : ["میکروفون شروع نشد", "دوباره تلاش کنید یا به‌جای آن تایپ کنید."],
    };
    const [title, body] = copy[reason] || copy.error;
    const dialog = el("dialog", "account-dialog mic-help");
    const heading = el("strong", "", title);
    const text = el("p", "", body);
    const actions = el("div", "dialog-actions");
    const close = el("button", "ghost", english ? "Close" : "بستن");
    close.type = "button";
    close.addEventListener("click", () => dialog.close());
    actions.appendChild(close);
    if (retry) {
      const again = el("button", "", english ? "Try again" : "دوباره تلاش کن");
      again.type = "button";
      again.addEventListener("click", () => { dialog.close(); retry(); });
      actions.appendChild(again);
    }
    dialog.append(heading, text, actions);
    dialog.addEventListener("close", () => dialog.remove());
    document.body.appendChild(dialog);
    dialog.showModal();
  }

  return {
    url, go, pagePath, isMemberPath, confirmDialog, openPersonalDetails, request, stream, refreshMenu: initSiteHeader, closeSideMore, closeAccountMenu: () => closeAccountMenu(), friendly, parseUtc, locale, currentLang, fmtDate, fmtDateTime, el, show, showError, showDevCode, codeTimer, startResendWait, resumeResendWait, levelMeter, speechTranscript, micPermission, micHelp, isTouchScreen: TOUCH_SCREEN, initLang, initTheme, initReveal,
    initSiteHeader, STATUS_FA, SUGGESTION_FA, LEVEL_FA, SESSION_FA,
  };
})();

// The language list opens from its button, on the side of the button, like the profile menu.
function closeLangMenu() {
  document.querySelectorAll(".lang-menu-list.show").forEach((list) => list.classList.remove("show"));
  const button = document.getElementById("langToggle");
  if (button) button.setAttribute("aria-expanded", "false");
}
document.addEventListener("click", (event) => {
  const button = event.target.closest("#langToggle");
  if (button) {
    const list = button.parentElement.querySelector(".lang-menu-list");
    const open = !list.classList.contains("show");
    closeLangMenu();
    if (open) {
      const box = button.getBoundingClientRect();
      list.dataset.side = box.left + box.width / 2 < window.innerWidth / 2 ? "left" : "right";
      list.classList.add("show");
      button.setAttribute("aria-expanded", "true");
    }
    return;
  }
  if (!event.target.closest(".lang-menu")) closeLangMenu();
});

// The phone menu: the button opens the list of items, and a tap outside it closes the list.
document.addEventListener("click", (event) => {
  const nav = document.getElementById("siteDrawer");
  const toggle = document.getElementById("menuToggle");
  if (!nav || !toggle) return;
  if (event.target.closest("#menuToggle")) {
    const open = !nav.classList.contains("is-open");
    // The list opens from the side of the button: a button on the left opens to the right, and the reverse.
    const box = toggle.getBoundingClientRect();
    nav.dataset.side = box.left + box.width / 2 < window.innerWidth / 2 ? "left" : "right";
    nav.classList.toggle("is-open", open);
    toggle.setAttribute("aria-expanded", String(open));
    return;
  }
  if (!event.target.closest("#siteDrawer")) {
    nav.classList.remove("is-open");
    toggle.setAttribute("aria-expanded", "false");
  }
});

// Every page gets the language switch and the sign-in state of the header.
document.addEventListener("DOMContentLoaded", () => {
  Z.initLang();
  Z.initTheme();
  Z.initReveal();
  Z.initSiteHeader();
});

// Every drop-down list of the site is drawn by the site, with Bootstrap's own menu, so its colours follow the theme.
// The native <select> stays in the page and keeps the value, so the scripts that read or set it do not change.
(() => {
  const nativeValue = Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, "value");

  function build(select) {
    if (select.dataset.styled === "1" || select.multiple) return;
    select.dataset.styled = "1";
    select.classList.add("d-none");

    const wrap = document.createElement("div");
    wrap.className = "dropdown w-100";
    const button = document.createElement("button");
    button.type = "button";
    button.className = "btn btn-outline-secondary w-100 d-flex justify-content-between align-items-center text-start";
    button.setAttribute("aria-haspopup", "listbox");
    button.setAttribute("aria-expanded", "false");
    const label = document.createElement("span");
    const caret = document.createElement("span");
    caret.setAttribute("aria-hidden", "true");
    caret.textContent = "▾";
    button.append(label, caret);
    const menu = document.createElement("div");
    menu.className = "dropdown-menu w-100 select-menu";
    menu.setAttribute("role", "listbox");
    wrap.append(button, menu);
    select.after(wrap);

    const close = () => {
      menu.classList.remove("show");
      button.setAttribute("aria-expanded", "false");
    };
    const render = () => {
      const chosen = select.options[select.selectedIndex];
      label.textContent = chosen ? chosen.textContent : "";
      button.disabled = select.disabled;
      menu.replaceChildren(...Array.from(select.options).map((option) => {
        const item = document.createElement("button");
        item.type = "button";
        item.className = "dropdown-item" + (option.selected ? " active" : "");
        item.setAttribute("role", "option");
        item.setAttribute("aria-selected", String(option.selected));
        item.disabled = option.disabled;
        item.textContent = option.textContent;
        item.addEventListener("click", () => {
          nativeValue.set.call(select, option.value);
          select.dispatchEvent(new Event("change", { bubbles: true }));
          render();
          close();
          button.focus();
        });
        return item;
      }));
    };

    button.addEventListener("click", () => {
      const open = !menu.classList.contains("show");
      document.querySelectorAll(".select-menu.show").forEach((other) => other.classList.remove("show"));
      menu.classList.toggle("show", open);
      button.setAttribute("aria-expanded", String(open));
    });
    document.addEventListener("click", (event) => {
      if (!wrap.contains(event.target)) close();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") close();
    });
    // Values set by the scripts, and option lists that change, are shown at once.
    Object.defineProperty(select, "value", {
      configurable: true,
      get() { return nativeValue.get.call(this); },
      set(value) { nativeValue.set.call(this, value); render(); },
    });
    select.addEventListener("change", render);
    new MutationObserver(render).observe(select, { childList: true, subtree: true, attributes: true, attributeFilter: ["disabled"] });
    render();
  }

  function buildAll(root) {
    if (root.matches && root.matches("select")) build(root);
    if (root.querySelectorAll) root.querySelectorAll("select").forEach(build);
  }

  document.addEventListener("DOMContentLoaded", () => {
    buildAll(document);
    // Drop-downs added later by the scripts get the same drawing.
    new MutationObserver((records) => {
      records.forEach((record) => record.addedNodes.forEach((node) => {
        if (node.nodeType === 1) buildAll(node);
      }));
    }).observe(document.body, { childList: true, subtree: true });
  });
})();

// The site keeps its look without the internet: the worker keeps the pages and styles (see static/sw.js).
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register(Z.url("/sw.js")).catch(() => { /* the site works online without it */ });
  });
}
