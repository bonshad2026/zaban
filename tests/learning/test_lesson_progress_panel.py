import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "src/frontend/static"


def test_lesson_progress_panel_opens_the_lesson_grid_directly():
    page = (STATIC / "pages/learning/student.html").read_text(encoding="utf-8")
    script = (STATIC / "js/learning/student.js").read_text(encoding="utf-8")
    assert page.index('id="startBtn"') < page.index('id="lessonReportBtn"') < page.index('id="lessonProgressBtn"')
    styles = (STATIC / "css/app.css").read_text(encoding="utf-8")
    assert 'id="lessonProgress" class="mt-4 report-list" hidden' in page
    assert 'id="lessonProgressClose"' in page
    assert '$("lessonProgressBtn").addEventListener("click", showLessonProgress)' in script
    assert '$("lessonProgressClose").addEventListener("click"' in script
    assert 'Z.request("GET", "/v1/web/student/progress")' in script
    assert 'content.replaceChildren(grid)' in script
    assert 'ReportView.progressCard(progress,' not in script
    assert 'startLesson(lesson.item_id)' in script
    assert 'row-cols-lg-4' in script
    assert 'lesson.visits' in script
    assert 'lesson.image_data' in script
    assert 'id="lessonProgressClose" class="btn-close"' in page
    assert 'row-cols-2 row-cols-lg-4' in script
    assert 'Z.pick("شروع جلسه", "Start lesson")' in script
    assert 'lesson-progress-info' not in script
    assert 'title.title = titleText' in script
    assert '.lesson-progress-picture { position: relative; width: 100%; aspect-ratio: 16 / 9; flex: none;' in styles
    assert '.lesson-progress-body { height: 95px; flex: none;' in styles
    assert '.lesson-progress-card { height: 220px;' not in styles
    assert 'text-overflow: ellipsis; white-space: nowrap' in styles
    assert 'action.disabled = lesson.status === "upcoming"' in script
    assert 'lesson-progress-current' not in script
    assert 'selectLessonSection("report")' in script
    assert 'selectLessonSection("progress")' in script
    assert 'lesson-setup-actions d-flex' in page


def test_ready_dialog_does_not_create_a_session_until_confirmed():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is required for the browser simulation")
    simulation = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
const elements = new Map();
function element(id) {
  if (!elements.has(id)) elements.set(id, {
    id, value: '', textContent: '', innerHTML: '', checked: false, open: false,
    classList: { toggle() {}, add() {} }, setAttribute() {}, addEventListener() {},
    appendChild() {}, append() {}, showModal() { this.open = true; }, close() { this.open = false; },
  });
  return elements.get(id);
}
global.window = {};
global.document = { getElementById: element, createElement: () => element('created'), createTextNode: text => ({textContent: text}) };
let started = 0;
global.Z = { tr: text => text, pick: (fa) => fa, el: () => element('bubble'), show() {}, levelMeter: () => ({start() {}, stop() {}}),
  request: async (method, path) => { assert.equal(path, '/v1/sessions/1/start'); started++; return {seconds_left: 900}; },
  stream: () => new Promise(() => {}) };
global.setInterval = () => { throw new Error('timer started before confirmation'); };
global.clearInterval = () => {};
vm.runInThisContext(fs.readFileSync(process.argv[1], 'utf8') + '\nwindow.lesson = Lesson;');
let created = 0, ended = 0;
window.lesson.init({ onEnded: () => { ended++; } });
window.lesson.prepare(async () => { created++; return {id: '1', duration_minutes: 15, seconds_left: 900}; }, false, 15, () => {});
assert.equal(created, 0);
assert.equal(started, 0);
assert.equal(element('readyDialog').open, true);
window.lesson.cancelReady().then(async () => {
  assert.equal(created, 0);
  assert.equal(ended, 1);
  window.lesson.prepare(async () => { created++; return {id: '1', duration_minutes: 15, seconds_left: 900}; }, false, 15, () => {});
  global.setInterval = () => 1;
  await window.lesson.begin();
  assert.equal(created, 1);
  assert.equal(started, 1);
  assert.equal(element('readyDialog').open, false);
}).catch(err => { console.error(err); process.exitCode = 1; });
"""
    subprocess.run([node, "-e", simulation, str(STATIC / "js/learning/lesson.js")], check=True)


def test_entering_lesson_opens_progress_only_for_lesson_setup():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is required for the browser simulation")
    simulation = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(process.argv[1], 'utf8');
const start = source.indexOf('  function selectTab(name) {');
const end = source.indexOf('  // ----- Accent -----', start);
assert.ok(start >= 0 && end > start);
const elements = Object.fromEntries(['tab-lesson', 'tab-accent', 'tab-report', 'setupBox'].map(id => [id, {hidden: true}]));
let progressCalls = 0;
const context = vm.createContext({
  $: id => elements[id], document: {querySelectorAll: () => []},
  Z: {show: (element, visible) => {element.hidden = !visible;}},
  showLessonProgress: () => {progressCalls++;}, startDeviceVoices() {}, loadReport() {},
});
vm.runInContext(source.slice(start, end), context);
elements.setupBox.hidden = false;
context.selectTab('lesson');
assert.equal(progressCalls, 1);
context.selectTab('report');
assert.equal(progressCalls, 1);
elements.setupBox.hidden = true;
context.selectTab('lesson');
assert.equal(progressCalls, 1);
"""
    subprocess.run([node, "-e", simulation, str(STATIC / "js/learning/student.js")], check=True)


def test_browser_voice_and_lesson_voice_notices_are_distinct():
    page = (STATIC / "pages/learning/student.html").read_text(encoding="utf-8")
    student = (STATIC / "js/learning/student.js").read_text(encoding="utf-8")
    lesson = (STATIC / "js/learning/lesson.js").read_text(encoding="utf-8")
    assert page.count('id="voiceNotice"') == 1
    assert page.count('id="lessonVoiceNotice"') == 1
    assert '$("voiceNotice")' in student
    assert '$("lessonVoiceNotice")' in lesson


def test_shared_progress_card_renders_values_and_opens_details():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is required for the browser simulation")
    simulation = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
class Element {
  constructor(tag, className, text) { this.tag = tag; this.className = className; this.textContent = text || ''; this.children = []; this.events = {}; }
  appendChild(child) { this.children.push(child); return child; }
  append(...children) { this.children.push(...children); }
  setAttribute() {}
  addEventListener(name, callback) { this.events[name] = callback; }
}
global.window = {};
global.document = { documentElement: {lang: 'en'}, createElementNS: (_, tag) => new Element(tag) };
global.Z = { el: (tag, className, text) => new Element(tag, className, text), tr: text => text, pick: (_, en) => en };
vm.runInThisContext(fs.readFileSync(process.argv[1], 'utf8'));
let opened = false;
const card = window.ReportView.progressCard({started: true, percent: 42, current: 3, total: 10}, () => { opened = true; });
assert.equal(card.children[1].children[1].textContent, '42%');
assert.equal(card.children[2].textContent, 'Step 3 of 10');
card.children[3].events.click();
assert.equal(opened, true);
const empty = window.ReportView.progressCard({started: false}, () => {});
assert.equal(empty.children.length, 2);
"""
    subprocess.run(
        [node, "-e", simulation, str(STATIC / "js/learning/report-view.js")],
        check=True,
        capture_output=True,
        text=True,
    )
