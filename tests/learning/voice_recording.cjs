const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

function section(path, start, end) {
  const source = fs.readFileSync(path, "utf8");
  const first = source.indexOf(start);
  const last = source.indexOf(end, first + start.length);
  assert.ok(first >= 0 && last > first, `Missing section: ${start}`);
  return source.slice(first, last);
}

function environment() {
  const elements = {};
  function element(id) {
    return elements[id] ||= {
      value: "", hidden: false, disabled: false, readOnly: false,
      classList: { toggle() {} }, setAttribute() {}, blur() {},
    };
  }
  class Recognition {
    constructor() { environment.last = this; }
    start() {}
    stop() { this.stopped = true; }
    abort() { this.aborted = true; }
  }
  const meter = { start() {}, stop() {} };
  const Z = {
    isTouchScreen: true, pick: (fa, en) => en, tr: value => value,
    speechTranscript: event => event.text, levelMeter: () => meter,
    showError() {}, micHelp() {},
  };
  return { $, elements, Recognition, Z, meter };
  function $(id) { return element(id); }
}

async function lesson() {
  const env = environment();
  const context = vm.createContext({
    ...env, SpeechRec: env.Recognition, window: { isSecureContext: true },
    Accents: { language: "en-US" }, S: { phase: "your_turn" },
    render() {}, startMeter() {}, stopMeter() {},
    setPhase(phase) { context.S.phase = phase; }, submit() {}, setTimeout,
  });
  vm.runInContext(section("src/frontend/static/js/learning/lesson.js", "  async function startRecording(", "  // Shows the sound level"), context);
  env.$("msgInput").value = "typed";
  await context.startRecording(true);
  const rec = environment.last;
  assert.equal(rec.lang, "en-US");
  rec.onresult({ text: "spoken words" });
  assert.equal(env.$("msgInput").value, "typed");
  rec.onend();
  assert.equal(env.$("msgInput").value, "typed spoken words");
  assert.equal(context.S.phase, "your_turn");
}

async function selfTest() {
  const env = environment();
  const context = vm.createContext({ ...env, window: { isSecureContext: true }, Accents: { language: "en-US" }, console });
  const source = section("src/frontend/static/js/learning/student-tools.js", "  const SpeechRec =", "  // The teacher's reply")
    + section("src/frontend/static/js/learning/student-tools.js", "  async function toggleTestMic()", "  function renderTest(");
  context.window.SpeechRecognition = env.Recognition;
  vm.runInContext(source, context);
  env.$("testInput").value = "typed";
  await context.toggleTestMic();
  const rec = environment.last;
  assert.equal(rec.lang, "en-US");
  assert.equal(env.$("testInput").readOnly, true);
  assert.equal(env.$("testSend").disabled, true);
  rec.onresult({ text: "spoken words" });
  assert.equal(env.$("testInput").value, "typed");
  rec.onend();
  assert.equal(env.$("testInput").value, "typed spoken words");
  assert.equal(env.$("testInput").readOnly, false);
  assert.equal(env.$("testSend").disabled, false);
}

async function topic() {
  const env = environment();
  const context = vm.createContext({ ...env, window: { isSecureContext: true, SpeechRecognition: env.Recognition }, Accents: { language: "en-US" }, me: { has_active_plan: true } });
  const source = section("src/frontend/static/js/learning/student.js", "  function updateFreeStart()", "  // The partner's suggested topic")
    + section("src/frontend/static/js/learning/student.js", "  let topicRec =", "  async function startFree()");
  vm.runInContext(source, context);
  env.$("freeMinutes").value = "10";
  env.$("freeTopic").value = "previous";
  await context.speakTopic();
  const rec = environment.last;
  assert.equal(rec.lang, "en-US");
  assert.equal(env.$("freeTopic").readOnly, true);
  assert.equal(env.$("freeStartBtn").disabled, true);
  rec.onresult({ text: "new topic" });
  assert.equal(env.$("freeTopic").value, "previous");
  rec.onend();
  assert.equal(env.$("freeTopic").value, "new topic");
  assert.equal(env.$("freeStartBtn").disabled, false);
  await context.speakTopic();
  const cancelled = environment.last;
  cancelled.onresult({ text: "discarded" });
  context.endTopicMic(true);
  cancelled.onend();
  assert.equal(env.$("freeTopic").value, "new topic");
}

function indicator() {
  let now = 0;
  let tick;
  const document = { createElement() { return { children: [], hidden: false, setAttribute() {}, append(...items) { this.children.push(...items); }, appendChild(item) { this.children.push(item); } }; } };
  const parent = document.createElement();
  const box = { parentElement: parent, hidden: true };
  const context = vm.createContext({ document, Date: { now: () => now }, setInterval: callback => { tick = callback; return 1; }, clearInterval() {} });
  vm.runInContext(section("src/frontend/static/js/common.js", "  function levelMeter(box)", "  function speechTranscript("), context);
  const meter = context.levelMeter(box);
  const status = parent.children[0];
  meter.start();
  assert.equal(status.hidden, false);
  assert.equal(status.children[0].textContent, "0:00");
  assert.equal(status.children[1].children.length, 20);
  now = 61000;
  tick();
  assert.equal(status.children[0].textContent, "1:01");
  meter.stop();
  assert.equal(status.hidden, true);
}

(async () => { await lesson(); await selfTest(); await topic(); indicator(); })().catch(error => { console.error(error); process.exitCode = 1; });
