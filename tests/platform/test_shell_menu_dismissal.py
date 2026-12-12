import shutil
import subprocess
import re
from pathlib import Path

import pytest


STATIC = Path(__file__).resolve().parents[2] / "src/frontend/static"


def test_public_navigation_is_hidden_on_mobile_and_language_is_first_in_profile():
    styles = (STATIC / "css/app.css").read_text(encoding="utf-8")
    common = (STATIC / "js/common.js").read_text(encoding="utf-8")
    assert re.search(r"@media\s*\(max-width:\s*767\.98px\)\s*\{\s*#menuRow\s*\{\s*display:\s*none\s*!important", styles)
    account = common[common.index("function buildAccountMenu("):common.index("async function initSiteHeader(")]
    assert account.index("list.appendChild(language)") < account.index('addItem("اطلاعات شخصی"')
    assert '[["fa", "فارسی"], ["en", "English"]]' in account
    assert ".account-language .btn.active" in styles
    assert "background: var(--accent)" in styles


def test_click_inside_member_frame_closes_shell_menus():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is required for the browser simulation")
    script = STATIC / "js/shared/shell.js"
    simulation = r"""
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
let frameClick, frameLoad, accountClosed = 0, sideClosed = 0, languageClosed = 0;
let navClosed = false, expanded = 'true';
const frame = {
  addEventListener(name, handler) { if (name === 'load') frameLoad = handler; },
  contentWindow: { location: { pathname: '/student', search: '?frame=1' }, document: {
    addEventListener(name, handler) { if (name === 'click') frameClick = handler; },
  } },
};
global.window = {};
global.location = { origin: 'http://localhost', search: '?p=%2Fstudent' };
global.history = { replaceState() {} };
global.document = { getElementById(id) {
  if (id === 'shellFrame') return frame;
  if (id === 'siteDrawer') return { classList: { remove() { navClosed = true; } } };
  if (id === 'menuToggle') return { setAttribute(_, value) { expanded = value; } };
}, addEventListener() {} };
global.Z = { closeAccountMenu() { accountClosed++; }, closeSideMore() { sideClosed++; },
  isMemberPath: () => true, request: () => new Promise(() => {}) };
global.closeLangMenu = () => { languageClosed++; };
vm.runInThisContext(fs.readFileSync(process.argv[1], 'utf8'));
frameLoad();
frameClick();
assert.equal(accountClosed, 1);
assert.equal(sideClosed, 1);
assert.equal(languageClosed, 1);
assert.equal(navClosed, true);
assert.equal(expanded, 'false');
"""
    subprocess.run([node, "-e", simulation, str(script)], check=True, capture_output=True, text=True)
