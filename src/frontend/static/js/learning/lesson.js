// Turn-taking voice lesson. Only one side talks at a time:
// the student speaks or types, then presses Send -> معلم thinks and speaks -> the student's turn again.
const Lesson = (() => {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  const canSpeak = "speechSynthesis" in window;
  const OPENING = "Hi, I am ready.";
  const GUARD_NOTE = Z.tr("این موضوع خارج از درس است. دوباره به انگلیسی و درباره‌ی درس حرف بزن.");

  const CHIP = {
    your_turn: [Z.tr("نوبت توست. بنویس یا میکروفون را بزن"), "turn-you"],
    recording: [Z.tr("در حال ضبط صدای تو… وقتی تمام شد «ارسال» را بزن"), "turn-recording"],
    waiting: [Z.tr("معلم در حال فکر کردن است…"), "turn-niko"],
    speaking: [Z.tr("معلم در حال صحبت است… لطفاً صبر کن"), "turn-niko"],
    ended: [Z.tr("جلسه تمام شد"), "turn-ended"],
    idle: ["", "turn-ended"],
    ready: [Z.tr("جلسه آماده است. برای شروع، «شروع کنیم» را بزن"), "turn-you"],
  };
  const HINT = {
    recording: Z.tr("حرف بزن. هر وقت تمام شد، روی «ارسال» بزن."),
    waiting: Z.tr("منتظر جواب معلم باش."),
    speaking: Z.tr("وقت معلم است. بعد از تمام شدن جواب، نوبت تو می‌شود."),
    ended: "",
  };

  const $ = (id) => document.getElementById(id);
  const S = {
    sessionId: null,
    phase: "idle",
    recognizer: null,
    pendingSend: false,
    base: "",
    lastError: "",
    requestingMic: false,
    endsAt: 0,
    tickTimer: null,
    onEnded: null,
    queued: "",
    timeUpRow: null,
    turn: 0,
    abort: null,
    starting: false,
  };

  // The window waits in the middle of the chat screen until the learner starts or cancels. Escape does not close it.
  function syncReadyDialog(open) {
    const dialog = $("readyDialog");
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }

  function render() {
    const phase = S.phase;
    // The learner can type at any time during a lesson, even while the teacher is thinking or speaking,
    // so the box stays editable and a tap on a phone always opens the keyboard.
    const active = Boolean(S.sessionId) && phase !== "idle" && phase !== "ready" && phase !== "ended";
    const writable = phase === "your_turn" || phase === "recording";
    const [chipText, chipClass] = CHIP[phase] || CHIP.ended;
    $("turnChip").textContent = chipText;
    $("turnChip").className = `chip ${chipClass}`;

    $("micBtn").disabled = !SpeechRec || !writable;
    $("micBtn").classList.toggle("is-recording", phase === "recording");
    $("micBtn").setAttribute("aria-pressed", String(phase === "recording"));

    $("msgInput").disabled = !active;
    $("msgInput").readOnly = false;

    const hasText = $("msgInput").value.trim().length > 0;
    $("sendBtn").disabled = !(active && (phase === "recording" || hasText));

    $("endBtn").disabled = phase === "ended" || phase === "idle" || phase === "ready";
    // Each kind names the two buttons in its own words: a lesson, a free talk or a test.
    $("endBtn").textContent = S.free ? Z.pick("پایان گفتگو", "End talk") : Z.pick("پایان جلسه", "End lesson");
    $("cancelBtn").disabled = phase === "ended" || phase === "idle" || phase === "ready";
    $("cancelBtn").textContent = S.free ? Z.pick("لغو گفتگو", "Cancel talk") : Z.pick("لغو جلسه", "Cancel lesson");
    syncReadyDialog(phase === "ready");
    $("composerHint").textContent = S.lastError || HINT[phase] || "";
  }

  function setPhase(phase) {
    S.phase = phase;
    render();
  }

  function bubble(role, text) {
    const node = Z.el("div", `bubble ${role}`);
    node.appendChild(Z.el("span", "who-label", role === "user" ? Z.tr("شما") : Z.tr("معلم")));
    node.appendChild(document.createTextNode(text));
    $("chat").appendChild(node);
    $("chat").scrollTop = $("chat").scrollHeight;
    return node;
  }

  // The partner's correction and new phrase, shown under its reply. The English text is left to right, the Persian labels follow the page.
  function partnerCards(partner) {
    if (!partner || !partner.valid) return;
    if (partner.feedback) {
      const card = Z.el("div", "bubble note partner-card");
      card.dir = "ltr";
      card.append(
        Z.el("strong", "", Z.tr("جمله‌ی شما")), document.createTextNode(`: ${partner.feedback.original}`), document.createElement("br"),
        Z.el("strong", "", Z.tr("نسخه‌ی درست‌تر")), document.createTextNode(`: ${partner.feedback.better}`),
      );
      if (partner.feedback.reason) {
        card.append(document.createElement("br"), Z.el("strong", "", Z.tr("دلیل")), document.createTextNode(`: ${partner.feedback.reason}`));
      }
      $("chat").appendChild(card);
    }
    if (partner.new_phrase) {
      const card = Z.el("div", "bubble note partner-card");
      card.dir = "ltr";
      card.append(
        Z.el("strong", "", Z.tr("عبارت تازه")), document.createTextNode(`: ${partner.new_phrase.text}`), document.createElement("br"),
        Z.el("strong", "", Z.tr("کاربرد")), document.createTextNode(`: ${partner.new_phrase.situation}`),
      );
      $("chat").appendChild(card);
    }
    $("chat").scrollTop = $("chat").scrollHeight;
  }

  // The part of the rhythm that is running (section 4.15). It is shown when the part changes, and the question about the next part is asked once when the time is up.
  const RHYTHM_LABELS = {
    conversation: "گفتگو", translation: "ترجمه‌ی ذهنی", review: "مرور عبارت‌ها", summary: "جمع‌بندی", shadowing: "شادوینگ",
    pronunciation: "تلفظ و آهنگ", task: "گفتگوی هدف‌دار", functions: "کارکردهای گفتاری", phrases: "عبارت‌ها و اصطلاحات",
    casual: "محاوره‌ای کردن", listening: "شنیدن", story: "داستان کوتاه", poetry: "شعر و ریتم", repeat: "تکرار زمان‌دار",
  };
  let shownRhythmMode = "";
  let askedAboutMode = "";
  const RHYTHM_EN = {
    conversation: "Conversation", translation: "Sentence translation", review: "Phrase review", summary: "Wrap-up",
    shadowing: "Shadowing", pronunciation: "Pronunciation and rhythm", task: "Goal task", functions: "Speech functions",
    phrases: "Phrases", casual: "Casual speech", listening: "Listening", story: "Short story", poetry: "Poem", repeat: "Timed repetition",
  };
  const rhythmLabel = (mode) => Z.pick(RHYTHM_LABELS[mode] || mode, RHYTHM_EN[mode] || mode);

  function rhythmNote(rhythm) {
    if (rhythm.mode !== shownRhythmMode) {
      shownRhythmMode = rhythm.mode;
      note(`${Z.tr("الان")}: ${rhythmLabel(rhythm.mode)}`);
    }
    if (rhythm.over && askedAboutMode !== rhythm.mode) {
      askedAboutMode = rhythm.mode;
      note(Z.tr("زمان این قسمت تمام شد. ادامه‌ی همین قسمت یا رفتن به قسمت بعد؟"));
      const row = Z.el("div", "bubble note rhythm-choice");
      const same = Z.el("button", "", Z.tr("ادامه‌ی همین قسمت"));
      same.type = "button";
      same.addEventListener("click", () => run(() => moveRhythm("current")));
      row.appendChild(same);
      if (rhythm.next_mode) {
        const next = Z.el("button", "ghost", Z.pick(`رفتن به ${rhythmLabel(rhythm.next_mode)}`, `Go to ${rhythmLabel(rhythm.next_mode)}`));
        next.type = "button";
        next.addEventListener("click", () => run(() => moveRhythm("next")));
        row.appendChild(next);
      }
      const edit = Z.el("button", "ghost", Z.tr("ویرایش ریتم"));
      edit.type = "button";
      edit.addEventListener("click", () => openRhythmEditor(rhythm.parts));
      row.appendChild(edit);
      $("chat").appendChild(row);
      $("chat").scrollTop = $("chat").scrollHeight;
    }
  }

  // Moves to another part of the rhythm, or starts the same part again. The server keeps the new state.
  async function moveRhythm(to) {
    const state = await Z.request("POST", `/v1/sessions/${S.sessionId}/rhythm/move`, { to });
    shownRhythmMode = "";
    askedAboutMode = "";
    rhythmNote(state);
  }

  // The rhythm editor: the order, the part and the minutes of each part (section 4.15). The server checks the total.
  function openRhythmEditor(parts) {
    const box = Z.el("div", "bubble note rhythm-editor");
    const rows = [];
    const addRow = (part) => {
      const line = Z.el("div", "rhythm-row");
      const mode = Z.el("select", "");
      Object.keys(RHYTHM_LABELS).forEach((key) => {
        const choice = Z.el("option", "", rhythmLabel(key));
        choice.value = key;
        mode.appendChild(choice);
      });
      mode.value = part ? part.mode : "conversation";
      const minutes = Z.el("input", "ltr-field");
      minutes.type = "number";
      minutes.min = "1";
      minutes.value = part ? String(part.minutes) : "5";
      line.append(mode, minutes);
      rows.push({ mode, minutes });
      box.insertBefore(line, box.lastChild);
    };
    (parts || []).forEach(addRow);
    const add = Z.el("button", "ghost", Z.tr("قسمت تازه"));
    add.type = "button";
    add.addEventListener("click", () => addRow(null));
    const save = Z.el("button", "", Z.tr("ذخیره‌ی ریتم"));
    save.type = "button";
    save.addEventListener("click", () => run(async () => {
      const body = { parts: rows.map((r) => ({ mode: r.mode.value, minutes: Number(r.minutes.value) })) };
      const state = await Z.request("PUT", `/v1/sessions/${S.sessionId}/rhythm`, body);
      box.remove();
      shownRhythmMode = "";
      rhythmNote(state);
    }));
    box.append(add, save);
    $("chat").appendChild(box);
    $("chat").scrollTop = $("chat").scrollHeight;
  }

  // The plan warnings the server sends with a reply (section 13.7).
  function warningText(warning) {
    if (warning.kind === "tokens") return `توکن‌های پلن شما به ${warning.percent}٪ رسیده است. بهتر است جلسه را جمع‌بندی کنید.`;
    // The days left on the plan are shown only by the badge on the profile button, not inside the chat.
    return "";
  }

  // Shadowing (section 4.3): the words the browser heard are checked against the sentence to repeat. The sample voice of the accent is played on request.
  let voiceSamples = null;
  async function sampleForAccent(accent) {
    if (voiceSamples === null) {
      try {
        voiceSamples = await Z.request("GET", "/v1/web/student/voice-samples");
      } catch (_) {
        voiceSamples = [];
      }
    }
    return voiceSamples.find((s) => s.accent === accent) || null;
  }

  async function playSample() {
    const sample = await sampleForAccent(Accents.current);
    if (!sample) {
      note(Z.tr("نمونه‌ی صوتی برای این لهجه ثبت نشده است."));
      return;
    }
    await new Audio(`/v1/web/student/voice-samples/${sample.id}/audio`).play();
  }

  function shadowingNote(shadowing) {
    if (!shadowing) return;
    if (shadowing.check) {
      const check = shadowing.check;
      const parts = [`${Z.tr("نمره‌ی کلمه‌ها")}: ${check.score}٪`];
      if (check.missing.length) parts.push(`${Z.tr("جا افتاد")}: ${check.missing.join(", ")}`);
      if (check.extra.length) parts.push(`${Z.tr("اضافه گفتی")}: ${check.extra.join(", ")}`);
      note(parts.join(" — "));
    }
    if (shadowing.target) {
      const card = Z.el("div", "bubble note shadow-target");
      card.dir = "ltr";
      const play = Z.el("button", "ghost", Z.tr("پخش نمونه"));
      play.type = "button";
      play.addEventListener("click", () => run(playSample));
      card.append(Z.el("strong", "", Z.tr("جمله‌ی تکرار")), document.createTextNode(`: ${shadowing.target}`), play);
      $("chat").appendChild(card);
      $("chat").scrollTop = $("chat").scrollHeight;
    }
  }

  // Runs an action from a button. A failure is shown in the chat instead of breaking the lesson.
  async function run(action) {
    try {
      await action();
    } catch (err) {
      note(err.message);
    }
  }

  function note(text) {
    $("chat").appendChild(Z.el("div", "bubble note", text));
    $("chat").scrollTop = $("chat").scrollHeight;
  }

  function setTimer(secondsLeft) {
    S.endsAt = Date.now() + secondsLeft * 1000;
    clearInterval(S.tickTimer);
    tick();
    S.tickTimer = setInterval(tick, 1000);
  }

  function clockText(left) {
    const minutes = String(Math.floor(left / 60)).padStart(2, "0");
    const seconds = String(left % 60).padStart(2, "0");
    return Z.pick(`زمان باقی‌مانده: ${minutes}:${seconds}`, `Time left: ${minutes}:${seconds}`);
  }

  function tick() {
    const left = Math.max(0, Math.round((S.endsAt - Date.now()) / 1000));
    $("timeLeft").textContent = clockText(left);
    if (left === 0 && S.sessionId && S.phase !== "ended" && !S.askedTimeUp) askTimeUp();
  }

  // When the time runs out the learner decides: go on without a time limit, or end the lesson (section 13.3).
  function askTimeUp() {
    S.askedTimeUp = true;
    clearInterval(S.tickTimer);
    note(Z.tr("زمان تمام شد، ادامه می‌دهی؟"));
    const row = Z.el("div", "bubble note time-up");
    const more = Z.el("button", "", Z.tr("ادامه بدون محدودیت"));
    more.type = "button";
    more.addEventListener("click", () => run(continueLesson));
    const finish = Z.el("button", "ghost", Z.tr("پایان جلسه"));
    finish.type = "button";
    finish.addEventListener("click", () => endLesson(false));
    row.append(more, finish);
    $("chat").appendChild(row);
    S.timeUpRow = row;
    $("chat").scrollTop = $("chat").scrollHeight;
  }

  // The talk goes on with no countdown: the clock is cleared and the question about the time is taken away.
  function showNoLimit() {
    clearInterval(S.tickTimer);
    S.askedTimeUp = false;
    if (S.timeUpRow) {
      S.timeUpRow.remove();
      S.timeUpRow = null;
    }
    $("timeLeft").textContent = Z.pick("بدون محدودیت زمان", "No time limit");
  }

  async function continueLesson() {
    await Z.request("POST", `/v1/sessions/${S.sessionId}/continue`);
    showNoLimit();
    note(Z.tr("ادامه می‌دهیم. هر وقت خواستی، دکمه‌ی پایان را بزن."));
    setPhase("your_turn");
  }

  function speak(text) {
    return new Promise((resolve) => {
      if (!canSpeak || !$("autoSpeak").checked) return resolve();
      // A talk that was cancelled or ended must not start speaking a reply that arrived late.
      if (!S.sessionId || S.phase === "ended") return resolve();
      setPhase("speaking");
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(text);
      utterance.lang = Accents.current;
      utterance.rate = 0.95;
      const voice = Accents.voiceFor(Accents.current);
      if (voice) utterance.voice = voice;
      let finished = false;
      const finish = () => {
        if (finished) return;
        finished = true;
        clearTimeout(fallback);
        resolve();
      };
      // Some browsers never fire "end". This timeout keeps the lesson from getting stuck.
      const fallback = setTimeout(finish, 3000 + text.length * 90);
      utterance.onend = finish;
      utterance.onerror = finish;
      window.speechSynthesis.speak(utterance);
    });
  }

  // Some phones keep speaking after the fallback timer fires, and the microphone cannot start while the
  // teacher's voice is still playing. Wait until the voice is really quiet, with a cap so nothing hangs.
  function speechIdle() {
    return new Promise((resolve) => {
      if (!canSpeak || !window.speechSynthesis.speaking) return resolve();
      let waited = 0;
      const timer = setInterval(() => {
        waited += 200;
        if (!window.speechSynthesis.speaking) {
          clearInterval(timer);
          resolve();
        } else if (waited >= 10000) {
          // A stuck phone voice must not keep the microphone closed.
          window.speechSynthesis.cancel();
          clearInterval(timer);
          resolve();
        }
      }, 200);
    });
  }

  // Sends one message to the server and plays معلم's reply. Used for the opening line and for student turns.
  async function ask(text, showUser) {
    // Each turn has its own number and its own request. A cancel or a new start bumps the number, so a reply
    // that arrives late is neither shown nor spoken.
    const turn = ++S.turn;
    const controller = new AbortController();
    S.abort = controller;
    const stale = () => controller.signal.aborted || turn !== S.turn;
    setPhase("waiting");
    if (showUser) bubble("user", text);
    $("msgInput").value = "";
    const thinking = bubble("assistant", "");
    thinking.classList.add("thinking");
    const dots = Z.el("span", "typing-dots");
    dots.setAttribute("aria-label", Z.tr("معلم در حال نوشتن است"));
    dots.append(document.createElement("i"), document.createElement("i"), document.createElement("i"));
    thinking.appendChild(dots);
    let shown = null;
    let shownText = null;
    let final = null;
    let streamError = "";
    try {
      await Z.stream(`/v1/sessions/${S.sessionId}/messages/stream`, { content: text }, (event) => {
        if (event.delta) {
          // The answer is shown while the model is still writing it.
          if (!shown) {
            thinking.remove();
            shown = bubble("assistant", "");
            shownText = shown.lastChild;
          }
          shownText.appendData(event.delta);
          $("chat").scrollTop = $("chat").scrollHeight;
        } else if (event.done) {
          final = event;
        } else if (event.error) {
          streamError = event.error;
        }
      }, controller.signal);
      if (stale()) return;
      if (streamError) throw new Error(streamError);
      if (!final) throw new Error(Z.pick("پاسخ کامل نشد. دوباره تلاش کنید.", "The reply did not finish. Please try again."));
      if (!shown) {
        thinking.remove();
        shown = bubble("assistant", "");
        shownText = shown.lastChild;
      }
      // Never rewrite words the learner has already seen. If the final reply is longer, only add the rest.
      const streamed = shownText.data;
      if (final.reply && final.reply.startsWith(streamed)) {
        shownText.appendData(final.reply.slice(streamed.length));
      } else if (!streamed) {
        shownText.data = final.reply || "";
      }
      $("chat").scrollTop = $("chat").scrollHeight;
      if (final.guarded) note(GUARD_NOTE);
      partnerCards(final.partner);
      shadowingNote(final.shadowing);
      (final.warnings || []).map(warningText).filter(Boolean).forEach((text) => note(text));
      if (final.rhythm) rhythmNote(final.rhythm);
      // No seconds left means the talk has no time limit: the learner chose it, or kept talking after the time ran out.
      if (final.seconds_left === null || final.seconds_left === undefined) showNoLimit();
      else setTimer(final.seconds_left);
      await speak(final.reply);
      if (stale()) return;
      if (final.closed) {
        await endLesson(false, final.notice);
        return;
      }
    } catch (err) {
      // A cancelled turn is not an error for the learner: the setup card is already back.
      if (stale()) return;
      thinking.remove();
      note(err.message);
    } finally {
      if (S.abort === controller) S.abort = null;
    }
    if (stale()) return;
    if (S.phase !== "ended") {
      setPhase("your_turn");
      // A message typed while the teacher was busy is sent now, as soon as the learner's turn comes.
      if (S.queued) {
        const text = S.queued;
        S.queued = "";
        submit(text);
        return;
      }
      // Do not open the microphone when the learner has already typed something.
      if ($("autoListen").checked && !$("msgInput").value.trim()) {
        await speechIdle();
        if (S.phase === "your_turn") startRecording(false);
      }
    }
  }

  function submit(text) {
    if (!text || !S.sessionId || S.phase !== "your_turn") return;
    S.lastError = "";
    ask(text, true);
  }

  function send() {
    if (S.phase === "recording") {
      // Stop listening first. The final words arrive in onend, which then sends them.
      S.pendingSend = true;
      if (S.recognizer) S.recognizer.stop();
      return;
    }
    const text = $("msgInput").value.trim();
    if (!text) return;
    if (S.phase === "your_turn") {
      submit(text);
      return;
    }
    if (S.phase === "waiting" || S.phase === "speaking") {
      // The teacher is still busy. Keep the message and send it when the learner's turn comes.
      S.queued = text;
      $("msgInput").value = "";
      render();
      note(Z.pick("پیامت آماده است. وقتی نوبتت شد فرستاده می‌شود.", "Your message is ready. It will be sent when it is your turn."));
    }
  }

  async function startRecording(userInitiated) {
    // One recognizer at a time: a second start while one is opening throws and leaves the microphone closed.
    if (!SpeechRec || S.phase !== "your_turn" || S.requestingMic || S.recognizer) return;
    S.lastError = "";
    // The microphone takes the stage: put the phone's keyboard away while the learner speaks.
    $("msgInput").blur();
    if (!window.isSecureContext) {
      S.lastError = Z.pick(
        "دسترسی به میکروفون ممکن نشد. برای راهنما روی میکروفون بزنید یا تایپ کنید.",
        "The microphone could not be used. Press the microphone for help, or type instead.",
      );
      render();
      if (userInitiated) Z.micHelp("insecure", () => startRecording(true));
      return;
    }
    // On a touch screen the recognizer must start inside the tap, so it asks for permission itself.
    if (!Z.isTouchScreen) {
      S.requestingMic = true;
      let permission;
      try {
        permission = await Z.micPermission();
      } finally {
        S.requestingMic = false;
      }
      if (!permission.ok) {
        S.lastError = Z.pick(
          "دسترسی به میکروفون ممکن نشد. برای راهنما روی میکروفون بزنید یا تایپ کنید.",
          "The microphone could not be used. Press the microphone for help, or type instead.",
        );
        render();
        if (userInitiated) Z.micHelp(permission.reason, () => startRecording(true));
        return;
      }
      if (S.phase !== "your_turn") return;
    }
    const rec = new SpeechRec();
    rec.lang = Accents.current;
    $("msgInput").dir = "ltr";
    rec.continuous = true;
    rec.interimResults = true;
    const typed = $("msgInput").value.trimEnd();
    S.base = typed ? `${typed} ` : "";
    const speech = {};

    rec.onresult = (event) => {
      if (S.phase !== "recording") return;
      const spoken = Z.speechTranscript(event, speech);
      $("msgInput").value = `${S.base}${spoken}`.trimStart();
      render();
    };
    rec.onerror = (event) => {
      if (event.error === "network") {
        S.lastError = Z.tr("اینترنت شما قطع است. وضعیت اتصال اینترنت خود را بررسی کنید و دوباره تلاش کنید.");
        if (userInitiated) Z.micHelp("network", () => { if (S.phase === "your_turn") startRecording(true); });
      } else if (event.error === "not-allowed" || event.error === "service-not-allowed") {
        S.lastError = Z.tr(userInitiated
          ? "مرورگر اجازه‌ی استفاده از میکروفون را نداده است."
          : "میکروفون خودکار باز نشد. دکمه‌ی میکروفون را بزن.");
        if (userInitiated) Z.micHelp("denied", () => { if (S.phase === "your_turn") startRecording(true); });
      } else if (event.error === "no-speech") S.lastError = Z.tr("صدایی شنیده نشد. دوباره میکروفون را بزن.");
      else if (event.error === "audio-capture") {
        S.lastError = Z.tr(userInitiated
          ? "میکروفون در دسترس نیست. می‌توانی تایپ کنی."
          : "میکروفون خودکار باز نشد. دکمه‌ی میکروفون را بزن.");
        if (userInitiated) Z.micHelp("no-device", () => { if (S.phase === "your_turn") startRecording(true); });
      } else if (event.error !== "aborted") S.lastError = Z.tr("میکروفون در دسترس نیست. می‌توانی تایپ کنی.");
      render();
    };
    rec.onend = () => {
      S.recognizer = null;
      stopMeter();
      if (S.phase !== "recording") return;
      setPhase("your_turn");
      if (S.pendingSend) {
        S.pendingSend = false;
        submit($("msgInput").value.trim());
      }
    };

    S.recognizer = rec;
    setPhase("recording");
    startMeter();
    try {
      rec.start();
    } catch (_) {
      // A recognizer can refuse to start right after the previous one stopped. Try once more.
      setTimeout(() => {
        if (S.recognizer !== rec || S.phase !== "recording") return;
        try {
          rec.start();
        } catch (_) {
          S.recognizer = null;
          stopMeter();
          setPhase("your_turn");
          if (!userInitiated) S.lastError = Z.tr("میکروفون خودکار باز نشد. دکمه‌ی میکروفون را بزن.");
          render();
        }
      }, 300);
    }
  }

  // Shows the sound level while the microphone is on, so the learner can see that something is being recorded.
  const meter = Z.levelMeter($("voiceMeter"));
  function startMeter() {
    meter.start();
  }

  function stopMeter() {
    meter.stop();
  }

  function toggleMic() {
    if (S.phase === "recording") S.recognizer.stop();
    else if (S.phase === "your_turn") startRecording(true);
  }

  async function endLesson(automatic, customNote) {
    if (!S.sessionId || S.phase === "ended") return;
    // Stop a reply that is still on its way: it must not speak after the talk ends.
    S.turn += 1;
    if (S.abort) {
      S.abort.abort();
      S.abort = null;
    }
    S.queued = "";
    if (S.recognizer) S.recognizer.abort();
    stopMeter();
    if (canSpeak) window.speechSynthesis.cancel();
    clearInterval(S.tickTimer);
    const sessionId = S.sessionId;
    S.sessionId = null;
    note(Z.tr("در حال ساختن ارزیابی این جلسه… چند لحظه صبر کن."));
    let scoreText = "";
    try {
      const ended = await Z.request("POST", `/v1/sessions/${sessionId}/end`);
      if (ended.score !== null && ended.score !== undefined) {
        scoreText = Z.pick(` نمره‌ی این جلسه: ${ended.score} از ۱۰۰.`, ` Your score for this lesson: ${ended.score} of 100.`);
      }
    } catch (_) { /* the lesson still closes on screen; the score is made later */ }
    setPhase("ended");
    $("timeLeft").textContent = "";
    note((customNote || (automatic ? Z.tr("زمان جلسه تمام شد. کار خوبی بود!") : Z.tr("جلسه تمام شد. آفرین!"))) + scoreText);
    // Open the same report dialog the reports page uses. Closing it returns to the setup card.
    await openEvaluation(sessionId, Boolean(S.free));
  }

  // Cancels the open lesson or free talk after a second confirmation. It is not counted, not evaluated and not kept in the reports.
  async function cancelLesson() {
    if (!S.sessionId || S.phase === "ended") return;
    S.queued = "";
    const free = Boolean(S.free);
    const question = free
      ? Z.pick("آیا از لغو این گفتگو اطمینان دارید؟", "Are you sure you want to cancel this talk?")
      : Z.pick("آیا از لغو این جلسه اطمینان دارید؟", "Are you sure you want to cancel this lesson?");
    const yes = await Z.confirmDialog(question, Z.pick("بله، لغو کن", "Yes, cancel"), Z.pick("نه، ادامه می‌دهم", "No, keep going"));
    if (!yes) return;
    // A reply already on its way is dropped here: the learner is leaving the talk.
    S.turn += 1;
    if (S.abort) {
      S.abort.abort();
      S.abort = null;
    }
    try {
      await Z.request("POST", `/v1/sessions/${S.sessionId}/cancel`);
    } catch (err) {
      note(err.message);
      return;
    }
    if (S.recognizer) S.recognizer.abort();
    stopMeter();
    if (canSpeak) window.speechSynthesis.cancel();
    clearInterval(S.tickTimer);
    S.askedTimeUp = false;
    if (S.timeUpRow) {
      S.timeUpRow.remove();
      S.timeUpRow = null;
    }
    S.sessionId = null;
    setPhase("ended");
    $("timeLeft").textContent = "";
    note(free ? Z.tr("گفتگو لغو شد.") : Z.tr("جلسه لغو شد."));
    if (S.onEnded) S.onEnded(free);
  }

  // The end-of-lesson page: the summary, the five criteria and the phrases of this lesson (section 15.5).
  const CRITERIA_LABELS = { range: "دامنه", accuracy: "دقت", fluency: "روانی", interaction: "تعامل", coherence: "انسجام" };
  const PHRASE_STATUS = { seen: "دیده‌شده", used: "به‌کار رفته", mastered: "متسلط" };

  async function openEvaluation(sessionId, wasFree) {
    // The server writes the evaluation before the end request returns. A short wait covers a slow or retried run.
    for (let attempt = 0; attempt < 5; attempt += 1) {
      let summary = null;
      try {
        summary = await Z.request("GET", `/v1/sessions/${sessionId}/summary`);
      } catch (_) { /* try again below */ }
      if (summary && summary.end_status === "evaluated") {
        try {
          const item = await Z.request("GET", `/v1/sessions/${sessionId}/report`);
          if (window.ReportView && typeof window.ReportView.open === "function") {
            window.ReportView.open(item, () => {
              if (S.onEnded) S.onEnded(wasFree);
            });
            return true;
          }
        } catch (_) { /* fall back to the card inside the chat */ }
        if (await showSummary(sessionId)) {
          addCloseButton(wasFree);
          return true;
        }
      }
      if (summary && summary.end_status === "no_evaluation") {
        note(Z.tr("ارزیابی این جلسه ثبت نشد."));
        addCloseButton(wasFree);
        return true;
      }
      await new Promise((resolve) => setTimeout(resolve, 1500));
    }
    note(Z.tr("ارزیابی هنوز آماده نشده است. می‌توانید بعداً از گزارش‌ها ببینید."));
    addCloseButton(wasFree);
    return false;
  }

  function addCloseButton(wasFree) {
    const row = Z.el("div", "bubble note");
    const close = Z.el("button", "", Z.pick("بستن و بازگشت", "Close and go back"));
    close.type = "button";
    close.addEventListener("click", () => {
      if (S.onEnded) S.onEnded(wasFree);
    });
    row.appendChild(close);
    $("chat").appendChild(row);
    $("chat").scrollTop = $("chat").scrollHeight;
  }

  async function showSummary(sessionId) {
    let data;
    try {
      data = await Z.request("GET", `/v1/sessions/${sessionId}/summary`);
    } catch (_) {
      return false;
    }
    if (data.end_status === "no_evaluation") {
      note(Z.tr("ارزیابی این جلسه ثبت نشد."));
      return true;
    }
    if (data.end_status !== "evaluated") return false;
    const card = Z.el("div", "bubble note lesson-summary");
    card.dir = "auto";
    card.append(Z.el("strong", "", Z.tr("جمع‌بندی جلسه")), document.createElement("br"), document.createTextNode(data.summary));
    const list = Z.el("ul", "plain");
    Object.entries(CRITERIA_LABELS).forEach(([key, label]) => {
      list.appendChild(Z.el("li", "", `${Z.tr(label)}: ${data.criteria[key] || "—"}`));
    });
    card.append(list);
    if (data.phrases.length) {
      const phrases = Z.el("ul", "plain");
      data.phrases.forEach((p) => phrases.appendChild(Z.el("li", "", `${p.text} — ${Z.tr(PHRASE_STATUS[p.status] || p.status)}`)));
      card.append(Z.el("strong", "", Z.tr("عبارت‌های این جلسه")), phrases);
    }
    $("chat").appendChild(card);
    $("chat").scrollTop = $("chat").scrollHeight;
    return true;
  }

  // Starts a fresh lesson. The server has already created the session.
  // The session is created, and the screen shows it as ready. Nothing is said until the learner presses "شروع کنیم".
  function start(session) {
    S.sessionId = session.id;
    S.askedTimeUp = false;
    S.timeUpRow = null;
    S.lastError = "";
    S.queued = "";
    S.turn += 1;
    S.abort = null;
    $("chat").innerHTML = "";
    showReadyClock(session);
    setPhase("ready");
  }

  // The ready window shows the length the learner chose, but the clock does not run yet: it starts with "شروع کنیم".
  function showReadyClock(session) {
    S.free = Boolean(session.free);
    if (session.seconds_left === null || session.seconds_left === undefined) {
      showNoLimit();
      return;
    }
    clearInterval(S.tickTimer);
    $("timeLeft").textContent = clockText(session.seconds_left);
  }

  async function begin() {
    if (S.phase !== "ready" || S.starting) return;
    S.starting = true;
    try {
      // The server starts the clock now, not when the setup card made the session, so waiting here costs no time.
      const started = await Z.request("POST", `/v1/sessions/${S.sessionId}/start`);
      // The learner may have cancelled while the request was in flight.
      if (S.phase !== "ready" || !S.sessionId) return;
      showClock(started);
    } catch (err) {
      if (S.phase !== "ready") return;
      note(err.message);
      return;
    } finally {
      S.starting = false;
    }
    if (S.phase !== "ready") return;
    ask(OPENING, false);
  }

  // The learner changes their mind before the talk begins. The session is cancelled and the setup card comes back.
  async function cancelReady() {
    if (S.phase !== "ready" || !S.sessionId) return;
    try {
      await Z.request("POST", `/v1/sessions/${S.sessionId}/cancel`);
    } catch (err) {
      note(err.message);
      return;
    }
    const wasFree = Boolean(S.free);
    S.sessionId = null;
    clearInterval(S.tickTimer);
    setPhase("idle");
    if (S.onEnded) S.onEnded(wasFree);
  }

  // A lesson and a free talk with a length show the clock. A free talk with no time limit shows no clock; it ends when the learner ends it.
  function showClock(session) {
    S.free = Boolean(session.free);
    if (session.seconds_left === null || session.seconds_left === undefined) {
      showNoLimit();
      return;
    }
    setTimer(session.seconds_left);
  }

  // Resumes a lesson that is still running, for example after a page reload.
  function resume(session) {
    S.sessionId = session.id;
    S.timeUpRow = null;
    S.lastError = "";
    S.queued = "";
    S.turn += 1;
    S.abort = null;
    $("chat").innerHTML = "";
    // A session with no messages has not begun: the learner gets the ready window again, with the clock still stopped.
    if (!session.messages.length) {
      showReadyClock(session);
      setPhase("ready");
      return;
    }
    for (const message of session.messages) {
      if (message.role === "user" && message.content === OPENING) continue;
      bubble(message.role === "user" ? "user" : "assistant", message.content);
    }
    showClock(session);
    setPhase("your_turn");
  }

  function init({ onEnded }) {
    S.onEnded = onEnded;
    if (!window.isSecureContext) {
      $("voiceNotice").textContent = Z.pick(
        "میکروفون فقط روی نشانی امن (https) کار می‌کند. این صفحه با http باز شده است؛ برای صحبت کردن، سایت را با https باز کنید. تایپ همچنان کار می‌کند.",
        "The microphone only works on a secure page (https). This page was opened over http; open the site with https to speak. Typing still works.",
      );
      Z.show($("voiceNotice"), true);
    } else if (!SpeechRec) {
      $("voiceNotice").textContent = Z.tr("این مرورگر میکروفون ندارد. از Chrome یا Edge استفاده کنید. تایپ همچنان کار می‌کند.");
      Z.show($("voiceNotice"), true);
    }
    $("micBtn").addEventListener("click", toggleMic);
    $("readyConfirm").addEventListener("click", begin);
    $("readyDialog").addEventListener("cancel", (event) => event.preventDefault());
    $("readyCancel").addEventListener("click", cancelReady);
    $("sendBtn").addEventListener("click", send);
    $("endBtn").addEventListener("click", () => endLesson(false));
    $("cancelBtn").addEventListener("click", cancelLesson);
    $("helpUnderstood").addEventListener("click", () => {
      if (S.phase === "your_turn") ask("I did not understand. Please explain it again, more simply.", true);
    });
    // The talk settings live in a small dialog on the phone, so the chat keeps the room.
    const settings = $("lessonSettings");
    $("lessonSettingsBtn").addEventListener("click", () => settings.showModal());
    $("lessonSettingsClose").addEventListener("click", () => settings.close());
    settings.addEventListener("click", (event) => {
      if (event.target === settings) settings.close();
    });
    // Tapping the message box while the microphone is on stops listening, so the learner can correct
    // the transcribed text or type instead. Typing does the same: the microphone never overwrites the keyboard.
    const takeOverTyping = () => {
      if (S.phase !== "recording" || !S.recognizer) return;
      S.pendingSend = false;
      const rec = S.recognizer;
      setPhase("your_turn");
      rec.stop();
    };
    $("msgInput").addEventListener("focus", takeOverTyping);
    $("msgInput").addEventListener("input", () => {
      takeOverTyping();
      render();
    });
    // Enter only makes a new line. A message is sent only by the send button.
    render();
  }

  return { init, start, begin, cancelReady, resume, isActive: () => S.sessionId !== null };
})();
