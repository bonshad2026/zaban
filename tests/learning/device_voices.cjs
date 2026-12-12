const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

const local = { name: "Local", voiceURI: "local", lang: "en-US", localService: true };
const online = { name: "Online", voiceURI: "online", lang: "en-US", localService: false };
const british = { name: "British", voiceURI: "british", lang: "en-GB", localService: true };
let voices = [local, online, british];
const spoken = [];
const values = new Map();
const synthesis = { getVoices: () => voices, speak: (utterance) => spoken.push(utterance), cancel() {} };
const context = vm.createContext({
  Z: { tr: (text) => text },
  window: { speechSynthesis: synthesis },
  navigator: { onLine: true },
  localStorage: { getItem: (key) => values.get(key) ?? null, setItem: (key, value) => values.set(key, value), removeItem: (key) => values.delete(key) },
  SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } },
});
vm.runInContext(fs.readFileSync("src/frontend/static/js/learning/accents.js", "utf8") + "\nthis.accents = Accents;", context);
const accents = context.accents;

assert.equal(accents.speechRate(), 0.95);
assert.equal(accents.setSpeechRate(0.6), true);
assert.equal(accents.speechRate(), 0.6);
assert.equal(accents.setSpeechRate(5), false);
assert.equal(accents.speechRate(), 0.6);
assert.equal(accents.voicesFor("en-US").length, 2);
assert.equal(accents.voicesFor().length, 3);
values.set("zaban-device-voices", JSON.stringify({ "en-US": { uri: "local", name: "Local" } }));
assert.equal(accents.hasSelection(), false);
assert.equal(accents.voiceFor("en-US"), null);

const lessonSource = fs.readFileSync("src/frontend/static/js/learning/lesson.js", "utf8");
const shadowStart = lessonSource.indexOf("  function shadowingNote(shadowing) {");
const shadowEnd = lessonSource.indexOf("  // Runs an action", shadowStart);
assert.ok(shadowStart >= 0 && shadowEnd > shadowStart);
const chat = element();
const shadow = vm.createContext({
  Accents: accents, canSpeak: true, window: { speechSynthesis: synthesis },
  Z: { el: element, tr: (text) => text },
  document: { createTextNode: (text) => element("text", "", text) },
  $: () => chat, note() {},
});
vm.runInContext(lessonSource.slice(shadowStart, shadowEnd), shadow);
accents.selectVoice(british);
shadow.shadowingNote({ target: "Repeat this exact sentence." });
chat.children[0].children[2].click();
assert.equal(spoken.at(-1).text, "Repeat this exact sentence.");
assert.equal(spoken.at(-1).voice, british);
assert.equal(spoken.at(-1).rate, 0.6);
accents.selectVoice(null);

function element(tag = "div", className = "", text = "") {
  return {
    tag, className, textContent: text, children: [], hidden: false, disabled: false,
    replaceChildren() { this.children = []; },
    setAttribute(name, value) { this[name] = value; },
    appendChild(child) { this.children.push(child); },
    append(...children) { this.children.push(...children); },
    addEventListener(event, callback) { this[event] = callback; },
  };
}
const elements = { deviceVoiceList: element(), voiceNotice: element() };
const studentSource = fs.readFileSync("src/frontend/static/js/learning/student.js", "utf8");
const begin = studentSource.indexOf("  let voiceWaitTimer = null;");
const end = studentSource.indexOf("  // The plan and token warnings", begin);
assert.ok(begin >= 0 && end > begin);
let pendingTimer = null;
const ui = vm.createContext({
  Accents: accents, window: { speechSynthesis: synthesis },
  setTimeout: (callback, delay) => { assert.equal(delay, 12000); pendingTimer = callback; return 1; },
  clearTimeout: () => { pendingTimer = null; },
  $: (id) => elements[id],
  Z: { el: element, pick: (fa) => fa, show: (node, visible) => { node.hidden = !visible; } },
});
vm.runInContext(studentSource.slice(begin, end), ui);
voices = [];
ui.startDeviceVoices();
assert.equal(elements.deviceVoiceList["aria-busy"], "true");
assert.match(elements.voiceNotice.textContent, /در حال جست/);
ui.renderDeviceVoices();
assert.match(elements.voiceNotice.textContent, /در حال جست/);
voices = [local, online, british];
ui.renderDeviceVoices();
assert.equal(elements.deviceVoiceList["aria-busy"], "false");
assert.equal(elements.voiceNotice.hidden, true);
assert.equal(pendingTimer, null);
voices = [];
ui.startDeviceVoices();
pendingTimer();
assert.equal(elements.deviceVoiceList["aria-busy"], "false");
assert.match(elements.voiceNotice.textContent, /تا این لحظه/);
voices = [local, online, british];
ui.renderDeviceVoices();
assert.equal(elements.voiceNotice.hidden, true);
assert.equal(elements.deviceVoiceList.children.length, 4);
assert.equal(elements.deviceVoiceList.children[0].disabled, true);
const britishRow = elements.deviceVoiceList.children[3];
assert.match(britishRow.children[0].textContent, /en-GB/);
britishRow.children[1].click();
assert.equal(spoken.at(-1).voice, british);
britishRow.children[2].click();
assert.equal(accents.selectedVoice(), british);
assert.equal(elements.deviceVoiceList.children[0].disabled, false);
elements.deviceVoiceList.children[0].click();
assert.equal(accents.hasSelection(), false);
accents.speak("Automatic", "en-US");
assert.equal(spoken.at(-1).voice, undefined);
assert.equal(accents.selectVoice(online), true);
assert.equal(accents.voiceFor("en-US"), online);
assert.equal(accents.voiceFor("en-GB"), online);
context.navigator.onLine = false;
assert.equal(accents.voiceFor("en-US"), local);
context.navigator.onLine = true;
voices = [local, british];
assert.equal(accents.voiceFor("en-US"), local);
assert.equal(accents.hasSelection(), true);
voices = [local, online, british];
assert.equal(accents.voiceFor("en-US"), online);

let ended = 0;
accents.speak("Hello", "en-US", { onend: () => ended++ });
assert.equal(spoken.at(-1).voice, online);
assert.equal(spoken.at(-1).rate, 0.6);
spoken.at(-1).onerror({ error: "network" });
assert.equal(spoken.at(-1).voice, local);
assert.equal(spoken.at(-1).rate, 0.6);
spoken.at(-1).onend();
assert.equal(ended, 1);
const count = spoken.length;
accents.speak("Sample", "en-US", { voice: online, retry: false });
assert.equal(spoken.at(-1).rate, 0.6);
spoken.at(-1).onerror({ error: "network" });
assert.equal(spoken.length, count + 1);
accents.selectVoice(british);
accents.speak("British", "en-US");
assert.equal(spoken.at(-1).voice, british);
assert.equal(spoken.at(-1).lang, "en-GB");
accents.selectVoice(null);
assert.equal(accents.hasSelection(), false);
assert.equal(accents.voiceFor("en-US"), null);
