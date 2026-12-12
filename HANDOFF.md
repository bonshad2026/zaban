# Handoff: Zaban staging deployment and the plan/token rework

## Default lesson section (2026-12-10)

- Entering the lesson setup now opens and selects lesson progress by default, while free talk and active session resumption keep their existing paths. Added browser simulation coverage; owner-run tests, Docker rebuild and interactive verification remain pending.

## Browser voice loading (2026-12-10)

- The accent tab shows a loading indicator while waiting up to 12 seconds for English browser voices, then an honest no-voices-yet message; later browser voice events still update the list. Added simulated delayed, empty and late-result coverage. Owner-run tests, Docker rebuild and real browser verification remain pending.

## Responsive lesson images (2026-12-10)

- Lesson images now use a 16:9 frame that scales with card width; the fixed-height title/action area keeps cards equal at each screen width. Added regression assertions; the owner has not yet rerun tests or checked mobile and desktop rendering after the Docker rebuild. Uploaded images with other aspect ratios may be cropped.

## Stash integration on voice branch (2026-12-10)

- The owner applied the session-work stash on `feature/add-learner-accents` at `7a6e191`, producing conflicts. The working files combine browser voice selection and session progress, preserve server-side session start, and separate browser-voice and microphone notices. Git reports no unresolved conflicts; the stash remains available. The owner ran the full suite: 370 passed. Docker rebuild and interactive verification remain pending; some working changes and new files are not yet staged.

## Help content upload regression (2026-12-07)

- The owner ran `tests/learning/test_missing_items.py` alone: 8 passed and 5 failed because help-content tests depended on another test creating the learner first. Their helper now signs in and creates the learner itself; rerun the file and full suite to verify.
- Restored the existing 3 MiB help-content file limit after the voice-sample cleanup removed its shared constant. Added coverage at and above the limit; the existing learner download test covers a small upload.
- Owner reported 361 passed and one failed before this fix. The owner runs tests; the fix and new test are not yet verified.

## Pending database cleanup (2026-12-07)

- Follow up the outstanding database cleanup checklist in `docs/operations/pending-database-cleanup.md`. Legacy `learner_preferences` and `voice_samples` tables may still exist in deployed databases; their actual production status has not been checked and no database cleanup has been performed by the agent.
- Deleting them is a separate manual operation after a verified backup and a test on a copy; see `docs/operations/legacy-voice-cleanup.md`. Keep future code-cleaned but database-pending items in the same checklist until verified per environment.

## Legacy table retention review (2026-12-07)

- Reviewed application references and startup: the removed tables are not mapped or queried by current application code, and startup does not delete existing tables. Fixed a stale `LearnerPreference` reference in the site map. Old tables may be left in an existing database and removed later with the manual backup-first procedure.
- This is a source review, not verification against the deployed production version, database, custom integrations or external tools. Owner-run tests and production-copy migration checks remain open.

## Legacy voice API removal and database cleanup (2026-12-07)

- Removed old accent and recorded-voice APIs, models, schemas and services. New databases no longer create `learner_preferences` or `voice_samples`; the historical prompt placeholder remains empty for old templates.
- Existing databases are not changed automatically. `docs/operations/remove-legacy-voice-tables.sql` and `docs/operations/legacy-voice-cleanup.md` describe explicit, backed-up cleanup of those two whole tables. The SQL permanently removes their old preferences and audio; do not run it against production without the deployment owner's action.
- Added route/schema and SQLite cleanup regression tests. The owner runs tests; tests, Docker rebuild, backup/restore and cleanup on a production copy remain unverified.

## Account accent removed from learning behavior, earlier implementation (2026-12-07)

- Legacy account accent no longer affects partner spelling instructions, prompt placeholders, recognition, automatic output voice or shadowing. Recognition and automatic output use `en-US` independently; a manually chosen device voice controls output only. Shadowing reads its target with that voice and speed.
- At that stage the old API and data remained; the later change above removes the API and provides a separate opt-in cleanup. Old saved `learner.accent` placeholders render empty.
- Updated regression simulations and documentation; owner-run tests, Docker rebuild and real-device playback are not verified.

## Voice settings documentation (2026-12-07)

- Current voice behavior, browser-local storage, speed, fallback, online-provider caveats and verification steps are documented in `docs/learning/browser-voices.md`. The former accent cards are gone; the account's previously stored accent is separate from the device voice.
- Voice selection and speed tests are present but have not been run by the agent. The owner runs tests and Docker rebuilds; actual playback, online/offline fallback and device-specific behavior still need manual verification.

## Automatic browser voice, earlier implementation (2026-12-07)

- Removed accent cards and made automatic browser selection the default. Earlier per-accent browser voice choices are not migrated. The subsequent change above also disconnected the account accent from recognition and server features.
- Updated the voice simulation for automatic selection, all English accents, explicit voice language and fallback. The owner runs tests and Docker rebuilds; real browser and phone behavior remains unverified.

## Device speech rate, earlier implementation (2026-12-07)

- Added a device-local playback speed slider. Browser-synthesized previews and lesson, talk and test replies share the rate; the later change above also uses it for shadowing. The lesson's speech timeout accounts for slower playback.
- Extended the browser simulation; the owner runs tests and Docker rebuilds. Real phone/browser playback, speed differences and the rebuilt image remain unverified.

## Device voice selection, earlier implementation (2026-12-07)

- The initial implementation listed voices by selected accent and stored a choice per accent. It was replaced by the automatic browser voice and single device-local choice described above; the old selections are not migrated.
- Added a Node browser simulation and pytest wrapper. The owner runs tests and Docker rebuilds; real Chrome, Android and iPhone playback, fallback and the rebuilt image remain unverified.

## Microphone regression tests (2026-12-07)

- Added browser-API simulations for lesson, free-talk topic and self-test recording, and for the shared recording indicator. The tests require Node.js and are included in pytest; the owner runs them.
- The simulations do not verify real speech recognition, visual placement or phone behavior. Tests and Docker/browser verification remain unrun.

## Owner instruction: tests for requested changes (2026-12-06)

- For every future requested change, write or update relevant automated tests covering the changed behavior; if a change cannot reasonably be tested automatically, explain the limitation and the verification needed. The owner continues to run tests unless they explicitly authorize a particular run.
- Microphone regression tests were added on 2026-12-07; phone/browser verification and the owner's Docker rebuild remain open.

## Decorative recording wave (2026-12-06)

- The recording indicator now shows elapsed time and a decorative animated wave beside the microphone in lessons, free-talk topics and self-tests. The wave does not measure sound; no second microphone stream is opened for it.
- Not verified on a phone or in Docker; the owner runs tests and rebuilds the static image.

## Speech text appears after stopping (2026-12-06)

- Browser speech recognition remains in use for lesson, free-talk topic and self-test. The transcript is held until recognition stops; the microphone becomes a stop icon, and a recording timer appears. Sending a lesson or test answer waits until recording stops.
- The browser still transcribes while listening: delaying display does not fix duplicated recognition results or add Firefox support. On touch screens the existing meter cannot access a second microphone stream, so the timer indicates recording but is not a live waveform.
- Not verified on phones or in Docker. The owner runs tests and rebuilds the static image.

## The clock waits for «شروع کنیم» and a cancel silences the reply (2026-12-06)

- The owner picked a topic and a length for a free talk, and the countdown in the «آماده‌ای؟» window ran down while they waited. Then, after «شروع کنیم» and an immediate «لغو گفتگو», the setup card came back but the teacher's voice still played.
- Cause: `POST /students/{id}/free-conversation` and `/sessions` set `started_at`/`ends_at` when the setup card made the session, and `Lesson.start()` called `showClock` (which starts the interval) before the learner pressed start. The opening reply was already streaming when the cancel landed, and `speak()` had no check for a closed talk.
- New `POST /v1/sessions/{id}/start` resets `started_at`/`ends_at` to the chosen length (and `start_rhythm` for a lesson) and refuses a session that has messages or is closed. `lesson.js` shows the chosen length without ticking in the ready window (`showReadyClock`), and `begin()` calls the endpoint before the opening line. `resume()` shows the ready window again for a session with no messages.
- `active_session` no longer runs `finish_if_due` on a session with no messages, so waiting in the ready window (even past the old end time) does not lose it; `start_session` still closes an abandoned one.
- Each turn now has a number and an `AbortController`. `Z.stream(path, body, onEvent, signal)` accepts the signal; `cancelLesson()` and `endLesson()` abort the in-flight reply and bump the turn, so a late reply is neither shown nor spoken, and `speak()` refuses when the session is closed.
- Tests: `tests/learning/test_start_clock.py` (clock resets on start, a begun session cannot be started again, an unstarted expired session stays active). `tests/learning` and `tests/partner/test_free_talk_length.py` pass (64 tests), and `tests/partner/test_partner_phase3.py` passes (21 tests).
- Docs: section 13.3 in `docs/partner/conversation-partner.md`/`.html`, `docs/overview/site-map.md`, `AGENTS.md` (the start endpoint), and `LES-01A`/`LES-25A` in `docs/testing/po-test-plan.md`/`.html`.
- Not verified: the owner still needs to rebuild the image and try a free talk (wait in the ready window, then start) and a start-then-cancel with the voice on, on a computer and a phone.

## The cancel button is back on the lesson and the talk (2026-12-06)

- The owner missed «لغو جلسه» / «لغو گفتگو» next to the end button. It was removed by mistake in `c646aee`, the same commit that changed the plan badge, when the end button was made to name itself per context.
- `student.html` has `#cancelBtn` again, and `lesson.js` sets its words from `S.free` («لغو گفتگو» / «لغو جلسه») and disables it in `idle`, `ready` and `ended`. `cancelLesson()` asks for confirmation, calls `POST /v1/sessions/{id}/cancel`, stops the microphone, the voice, the clock and the time-up question, then returns to the setup card through `onEnded`. A cancelled session is not counted, not evaluated and not in the reports; the backend endpoint was never removed.
- The test card already had «لغو آزمون» (`#testCancel`, `cancelTest`, `POST /v1/web/student/self-tests/{id}/cancel`); it was not part of the removal and is unchanged.
- `student-i18n.js` has the English for the two labels and the two «… لغو شد.» notes.
- Files: `src/frontend/static/pages/learning/student.html`, `src/frontend/static/js/learning/lesson.js`, `src/frontend/static/js/learning/student-i18n.js`, `docs/overview/site-map.md`, `docs/testing/po-test-plan.md`/`.html`.
- Checked: `node --check` on the two scripts, and the button sits in the existing phone row that CSS already sized for end, cancel, «متوجه نشدم» and the gear. Not verified: the owner still needs to rebuild the image and try cancel in a lesson and a free talk, on a computer and a phone.

## Going on after the time is up works again (2026-12-06)

- The owner finished a timed talk, chose «ادامه بدون محدودیت» and was told it was not possible; then the microphone let them speak but every reply was «این جلسه تمام شده است».
- Cause: the page's countdown reaches zero on its own, while the server still had the session `active`. `POST /sessions/{id}/continue` only accepted `completed`, so it answered 409, and the next message ran `finish_if_due`, closed the session and answered 409 «This lesson is closed». The spec (section 13.3) says the time running out must not close the session.
- `continue_lesson` now accepts an `active` session as well (only an `evaluated`/`no_evaluation` one is refused), and `send_message`/`send_message_stream` call the new `_keep_the_talk_open` instead of `finish_if_due`: a message sent instead of answering the question extends the talk (ends_at +24 h) and the learner gets a reply.
- `_seconds_left` returns `None` when the session has no limit (a free talk made without a length, or an extended one), so `_session_out` and the turn reply carry no limit and the page shows «بدون محدودیت زمان». `_turn_context` keeps the block of the planned length, so extra time is wrap-up.
- `lesson.js`: `showNoLimit()` clears the countdown and removes the time-up question; `showClock` and every turn reply use `seconds_left === null` instead of `free && !duration_minutes`.
- Tests added in `tests/partner/test_partner_complete.py`: continue on a session the server has not closed yet, and a message after the time is up (stubbed partner). `tests/partner` and `tests/learning` pass (199 tests).
- Docs: section 13.3 in `docs/partner/conversation-partner.md` and `.html`.
- Not verified: the owner still needs to rebuild the image and try a timed talk and a timed free talk on the site, on a computer and a phone.

## Digits are the same in either script (2026-12-06)

- The owner typed a password with Persian digits after choosing English ones, and sign-in refused it. Wanted: letters stay case-sensitive, but digits are accepted in Persian, Arabic-Indic or ASCII.
- `src/backend/services/accounts/digits.py` is new and holds `normalize_digits`; `otp.py` now uses it instead of its private table, so the phone number, the SMS code, the password and a learner's username all share one mapping.
- `hash_password` stores the normalized password, and `verify_password` tries the normalized form and then the password as typed, so accounts made before this change still sign in.
- `StudentCreate` normalizes digits in `username` before the ASCII pattern check, so a customer can send `digit-۱۲۳` and it is stored as `digit-123`.
- Frontend needs no change: the login page already sends the typed value and the server reads it.
- Files: `src/backend/services/accounts/digits.py`, `passwords.py`, `otp.py`, `src/backend/schemas.py`, `tests/accounts/test_web.py`, `tests/accounts/test_accounts.py`, `README.md`, `AGENTS.md`.
- Checked directly with the venv: Persian-to-English and English-to-Persian passwords verify, a different letter case fails, an old hash still verifies, and `digit-۱۲۳` becomes `digit-123`. `tests/accounts` passes (38 tests). Not verified: the owner still needs the full sign-in on the rebuilt site.

## The plan notice is one red pulsing dot (2026-12-05)

- The owner did not want a number on the profile photo. The badge is now a single red dot (12 px inside a 24 px button) on the corner of the avatar, with a slow pulse: it scales from 1 to 1.3 and a ring fades out, every 1.8 s. `prefers-reduced-motion` stops the pulse.
- The dot shows for every state (plan ending, period ended, tokens used up) and carries no text; the days are read in `#accPlanDialog`. The first row of the profile menu is red as well and still names the state.
- `planNotice` no longer returns `critical`; `common.js` appends `button.plan-dot` instead of `plan-badge`, and `css/app.css` has `plan-dot` with the `plan-pulse` keyframes using `color-mix` on `--danger`.
- The dot sits on the corner that faces the name: top-left in Persian, top-right in English. The header row is `dir="ltr"`, so the side is set by `html[dir="rtl"]` in `css/app.css`, not by `inset-inline-end`.
- Files: `src/frontend/static/js/common.js`, `src/frontend/static/css/app.css`, `docs/accounts/account-menu.md`.
- Checked in the in-app browser with the real `app.css` and Bootstrap: the dot lands top-left under `dir="rtl"` and top-right under `dir="ltr"`. Not verified: the owner still needs to rebuild the image and look at the pulse on a phone (where the avatar is 36 px) and with reduced motion on.

## The plan days are shown once, on the profile badge (2026-12-05)

- The owner saw the plan notice twice with different numbers: the badge said 2 days and the learner page said 1. The badge uses `plan_days_left` (rounded up, the same as the plan page); `partner_budget.warnings` rounds down.
- The badge is now the only place the days left are shown. `student.js` (`planAlertText`) and `lesson.js` (`warningText`) return nothing for `kind: "expiry"`; the learner banner and the chat note keep only the token warnings. The API still returns the expiry warning, so customer API clients are unchanged.
- The badge threshold now comes from the admin setting «هشدار انقضای پلن (روز مانده)» (`partner_expiry_warn_days`, default 3) through `plan_warn_days` in `GET /v1/web/me`; the temporary `PLAN_NOTICE_DAYS` constant is gone.
- Files: `src/backend/routes/accounts/web.py`, `src/backend/services/billing/payments.py`, `src/frontend/static/js/learning/student.js`, `src/frontend/static/js/learning/lesson.js`, `docs/accounts/account-menu.md`, `docs/partner/conversation-partner.md`/`.html`.
- Not verified: the owner still needs to rebuild the image and check that only the badge shows the days, on a computer and a phone.

## Partner tests match the correction rules (2026-12-05)

- Two tests still described the behaviour before `d68bd7b` and failed. `test_use_with_a_correction_on_the_phrase_is_not_clean` now sends a real correction (`great` → `amazing`, with a reason) instead of adding `!`, which `phrase_key` normalises away. `test_a_malformed_judge_reply_is_asked_again` detects the judge with «ارزیاب مهارت گفتاری», the wording of the default evaluation prompt, instead of «ارزیابی مهارت گفتاری».
- Full suite after the fix: 350 passed.

## Plan notice on the profile button (2026-12-05)

- The owner asked for a notification on the profile button while the plan is running out or gone: a number of days on the photo, a dialog behind it, closable, and kept until a plan is bought.
- `GET /v1/web/me` now also returns `period_open`, `plan_expires_at`, `days_left`, `plan_warn_days`, `plan_name` and `plan_name_en`. `PLAN_NOTICE_DAYS = 7` and the helpers `plan_days_left`, `last_confirmed_payment` and `plan_of_payment` live in `services/billing/payments.py` and are shared with `GET /v1/web/billing/plan`, so the rule is written once.
- `common.js` (`planNotice`, `planNoticeCopy`, `openPlanNotice`) draws an amber badge with the days left when 7 days or fewer remain, and a red `!` when the period has ended or the plan tokens are used up. The badge and the first row of the profile menu open `#accPlanDialog` in `partials/header.html`; it closes on Close, Escape or a click outside, and its main button goes to `/plan`.
- An ended plan opens the dialog once per browser session (`sessionStorage` key `zaban-plan-notice`). The badge stays until the server reports a plan again; after a payment `plan.js` calls `Z.initSiteHeader()` so it goes away without a reload.
- New palette tokens `--danger` and `--danger-soft` in `css/app.css`.
- Files: `src/backend/services/billing/payments.py`, `src/backend/routes/billing/billing.py`, `src/backend/routes/accounts/web.py`, `src/frontend/static/partials/header.html`, `src/frontend/static/js/common.js`, `src/frontend/static/js/billing/plan.js`, `src/frontend/static/css/app.css`, `docs/accounts/account-menu.md`.
- Not verified: the owner still needs to rebuild the image and check the badge, the dialog and the once-per-session open on a computer and a phone. No test covers the new `/me` fields yet.

## One end button for a lesson, a talk and a test (2026-12-05)

- The owner did not understand the second button («لغو جلسه» / «لغو گفتگو») next to «پایان جلسه» and asked for one button whose words match the context: «پایان جلسه» in a lesson, «پایان گفتگو» in a free talk, «پایان آزمون» in a test.
- The top row of the lesson card now has only `#endBtn`; `render()` sets its label from `S.free`. The test keeps `#testFinish`.
- `cancelLesson()` and its click handler are removed. Cancelling before the talk starts still works through «انصراف» in `#readyDialog` (`cancelReady`, `POST /v1/sessions/{id}/cancel`).
- Files: `src/frontend/static/pages/learning/student.html`, `src/frontend/static/js/learning/lesson.js`, `src/frontend/static/js/learning/student-i18n.js`.
- Not verified: the owner still needs to rebuild the image and check a free talk and a lesson on a phone.

## Phone keyboard opens in the lesson chat (2026-12-05)

- The owner reported that on a phone the lesson chat could not be typed in: tapping the message box did not open the keyboard, so a transcribed voice message could not be corrected and writing could not be practised.
- Cause: `lesson.js` set `#msgInput.disabled` whenever it was not the learner's turn, and `readOnly` while recording. A disabled field cannot take focus, and a read-only field does not open the phone keyboard.
- `render()` now keeps the box editable for the whole open session (`waiting`, `speaking`, `your_turn`, `recording`). Sending while the teacher is thinking or speaking queues the text and sends it as soon as the learner's turn comes. Auto-listen is skipped when the learner has already typed something.
- Tapping or typing in the box while the microphone is on stops listening, so the learner can edit the transcript or type from scratch. The microphone never overwrites keyboard input.
- The owner did not want a close button or extra close gestures: the phone's own back/hide key closes the keyboard, and no icon is added next to Send.
- Tester checklist updated in both copies: `LES-04` now expects a message typed while the teacher is replying to be queued, and new `UI-07` checks that a phone tap opens the keyboard during the lesson and that no extra close button exists.
- Changed files: `src/frontend/static/js/learning/lesson.js`, `docs/testing/po-test-plan.md`/`.html`. Syntax checks passed; the owner still needs to rebuild the image and test on a phone.

## Talk settings is only a gear icon (2026-12-05)

- The owner asked to drop the visible "تنظیمات گفتگو" label and keep only the gear, so it takes less room on a phone.
- The button already held the gear SVG, but `data-fa`/`data-en` made `initLang` replace its content with the label. Those attributes are removed; the `aria-label` stays for screen readers, and the existing click handler still opens the same `#lessonSettings` dialog.
- Changed file: `src/frontend/static/pages/learning/student.html`. The owner still needs to rebuild the image and check on a phone.

## Phone chat fills the frame (2026-12-05)

- The owner asked that the lesson chat use the whole phone screen. The page inside the member frame was reserving its own 84 px at the bottom (the space the shell already keeps for the bottom bar), and the lesson card kept its fixed chat height, so a blank strip stayed under the chat.
- On a phone the frame now ends exactly at the top of the bottom bar: `shell.js` measures the bar and sets `--phone-bar-h`, and `html.shell .site-main` uses it. Inside the frame the page has no bottom padding, the active tab and the lesson/test cards fill the frame, and only the chat scrolls.
- Changed files: `src/frontend/static/css/app.css`, `src/frontend/static/js/shared/shell.js`. Syntax checks passed; the owner still needs to rebuild the image and check on a phone.

## Phone chat gets the room; talk settings moved to a gear (2026-12-05)

- The owner asked for more chat space on a phone. The turn chip ("نوبت توست…") is hidden under 767.98 px, so the top row is the timer plus end, cancel and "متوجه نشدم", with a gear button at the end of that row.
- The "پاسخ صوتی معلم" and "بعد از جواب معلم، میکروفون خودکار باز شود" checkboxes moved out of the bottom of the page into a small `#lessonSettings` dialog opened by `#lessonSettingsBtn`. A tap outside the dialog or the close button closes it. Desktop keeps the chip and the same top row.
- Changed files: `src/frontend/static/pages/learning/student.html`, `src/frontend/static/css/app.css`, `src/frontend/static/js/learning/lesson.js`. Syntax checks passed; the owner still needs to rebuild the image and check on a phone.
- Not done: the two choices are still only for the open page; they are not saved per learner.

## Corrections must be real and stand their ground (2026-12-05)

- A learner reported that the partner corrected a sentence, the learner questioned it, and the partner answered "you are right, my mistake". The owner wants real corrections with a reason, and no giving in when the correction is right.
- `partner_prompt.py`: the fixed rules now say to re-check a questioned correction, keep it with a one-line rule when it is right, and only admit a mistake when it was wrong. The output contract now requires `feedback.reason`, an exact quote in `feedback.original`, a different `better`, and corrections only in `feedback`, never in `reply`.
- `partner_output.py` reads `reason`; `partner_turns.py` drops any feedback whose `original` is not found word for word in the learner's last message, or whose `better` equals it, so an invented correction is neither shown nor counted.
- `lesson.js` and `report-view.js` show the reason line in the correction card; `student-i18n.js` has the English label.
- Docs updated in both the Markdown and readable HTML copies: `docs/partner/conversation-partner.md`/`.html`, `docs/partner/prompt-example.html`, and `docs/testing/po-test-plan.md`/`.html` (new LES-06A check).
- Changed files: `src/backend/services/partner/partner_prompt.py`, `partner_output.py`, `partner_turns.py`, `src/frontend/static/js/learning/lesson.js`, `report-view.js`, `student-i18n.js`, the docs above, `tests/partner/test_partner_phase1.py`. Syntax checks passed; the owner still needs to run pytest, rebuild the image and check in a browser.

## Microphone no longer repeats one word on phones (2026-12-05)

- Users reported that on a phone one spoken word (for example "hello") was written 7 to 10 times.
- Cause: every microphone handler joined the whole `event.results` list on each event. Chrome on Android keeps earlier interim entries in that list during continuous listening, so the same piece was joined again and again.
- Added `Z.speechTranscript(event, state)` in `common.js`: it reads from `event.resultIndex`, adds each final piece once, and uses only the newest interim piece. `lesson.js`, `student.js` (free-talk topic) and `student-tools.js` (self-test) now use it.
- Changed files: `src/frontend/static/js/common.js`, `src/frontend/static/js/learning/lesson.js`, `src/frontend/static/js/learning/student.js`, `src/frontend/static/js/learning/student-tools.js`. Syntax checks passed; the owner still needs to rebuild the image and test on a phone.

### Auto-listen sometimes did not open (2026-12-05)

- Users reported that with "بعد از جواب معلم، میکروفون خودکار باز شود" checked, the microphone opened only sometimes.
- Cause: `ask()` started the recognizer right after `speak()` resolved, but on phones the teacher's voice can still be playing when the fallback timer fires, and a recognizer that just stopped can refuse an immediate restart. Both make `start()` fail silently on an automatic (non-tap) start.
- `speechIdle()` now waits until `speechSynthesis.speaking` is false before the automatic start (cap 10 s, then it cancels the stuck voice). `startRecording()` retries `rec.start()` once after 300 ms, refuses to create a second recognizer while one exists, and an automatic start that still fails shows "میکروفون خودکار باز نشد. دکمه‌ی میکروفون را بزن." instead of failing silently.
- Changed files: `src/frontend/static/js/learning/lesson.js` and the English entry in `src/frontend/static/js/learning/student-i18n.js`. Syntax checks passed; the owner still needs to rebuild the image and test on a phone.

## Free talk can be one minute long (2026-12-05)

- The owner asked for a 1-minute choice in the free talk length list (`#freeMinutes` in `static/pages/learning/student.html`), next to 15, 30, 45, 60 and 90 minutes and "no time limit".
- `FreeTalkMinutes = Literal[1, 15, 30, 45, 60, 90]` in `src/backend/schemas.py` now types `FreeConversationCreate.duration_minutes`. `LessonMinutes` is unchanged, so plan and lesson lengths still start at 5 minutes.
- No other code needed a change: the route already stores any chosen length and the partner prompt already paces the talk to the chosen minutes.
- Changed files: `src/backend/schemas.py`, `src/frontend/static/pages/learning/student.html`. The owner still needs to rebuild the image and check the list in the browser.

## Streamed lesson replies and background evaluation (2026-12-05)

- The owner reported that the first tutor reply and some later replies took 20 to 30 seconds while the page only showed "teacher is thinking". The model is `claude-haiku-5-5`, so the delay was not a slow model; the lesson path was non-streaming.
- Added `POST /v1/sessions/{session_id}/messages/stream` (SSE). It streams the value of the `reply` field as the model writes it, then sends one `done` event with the same fields the old JSON route returned. The old `POST /v1/sessions/{session_id}/messages` is unchanged for customer API clients.
- `ReplyExtractor` in `services/partner/partner_output.py` decodes the streamed JSON string safely, including escaped quotes and `\u` sequences. `Z.stream()` in `common.js` reads the SSE stream; `lesson.js` only appends words as they arrive and never rewrites text already shown. If the final reply is longer, only the missing tail is added.
- `start_session` now runs `retry_pending` as a FastAPI background task, so a pending end-of-lesson evaluation no longer blocks the start response.
- `ai_gateway.py` logs one line per model call (provider, model, prompt size, duration, first-piece time, tokens, stop reason), so staging logs can show whether a future delay is model, prompt or network.
- Syntax checks passed (`py_compile` and `node --check`). A new test `tests/partner/test_partner_phase3.py::test_lesson_reply_streams_as_it_is_written` covers the SSE route; the owner still needs to run pytest, rebuild the image and verify the browser flow.

### Evaluation stays on the lesson page (2026-12-05)

- The owner reported that after a lesson, free talk or self-test ended, the evaluation was only visible later in the reports. The lesson page did build and append the evaluation card, but `endLesson` immediately called `onEnded`, which switched back to the setup card and hid the chat.
- The owner then asked for the evaluation to open in the same dialog the reports page uses. `ReportView.open()` is now exported, and `openReport` accepts an optional `onClose` callback.
- `GET /v1/sessions/{id}/report` returns the same report item shape as the reports list. `GET /v1/web/student/self-tests/{id}/report` does the same for a test.
- After a lesson or free talk ends, `lesson.js` waits for `end_status=evaluated` and opens that report dialog. Closing the dialog runs `onEnded`, so the page returns to the setup card as before. If the dialog cannot open, the summary card and a close button remain as a fallback.
- After a self-test finishes, `student-tools.js` opens the same report dialog; closing it leaves the test card and its result in place, which is the current behavior.
- A cancelled lesson still returns at once, because it has no evaluation.
- The self-test already showed its result in place; `finishTest` now shows "در حال نوشتن ارزیابی…" while the synchronous finish request runs. Its "بازگشت به فهرست" button remains the way back.
- Changed files: `src/backend/routes/learning/reports.py`, `src/backend/routes/learning/learning_aids.py`, `src/frontend/static/js/learning/report-view.js`, `src/frontend/static/js/learning/lesson.js` and `src/frontend/static/js/learning/student-tools.js`. Syntax checks passed; the owner still needs to rebuild the image and verify in the browser.

## Header: language in the profile menu, no public nav on phones (2026-12-02)

- The language switch now sits as the first row of the signed-in profile menu (`buildAccountMenu` in `common.js`, styled by `.account-lang` in `app.css`). The header switch is hidden for signed-in people and stays for guests.
- On phones (max 767.98 px) the public links (خانه، دمو، مشاوره، ...) and their ☰ button (`#menuToggle`, `#siteDrawer`) are hidden. The member side menu is unchanged.
- The profile menu now also closes on a tap inside the framed member page: `shell.js` calls `Z.closeAccountMenu()` from the frame click listener. Same-document outside clicks and Escape already worked.
- A language change in the shell now reloads the page inside the frame through the `storage` event, so the member page follows the new language.
- Docs updated: `AGENTS.md` header bullet and `docs/accounts/account-menu.md`. JS syntax checks passed; the owner still needs to rebuild the image and check the header in a real browser on desktop and phone.

## Evaluation "check your internet" message (2026-12-02)

- The owner kept seeing "ارزیابی انجام نشد. اتصال اینترنت را بررسی کنید" on staging. That text is only shown when the server-side end-of-lesson routine raises an exception; the learner's own connection is irrelevant.
- `finish_partner_session` swallowed the exception without logging it. It now logs the traceback (`Lesson evaluation failed (session ...)`), so the real cause appears in `docker compose logs app`.
- A judge reply that breaks the JSON contract is now asked for twice (`read_summary_with_retry`, shared by lessons and self-tests) before the run counts as failed. `_openai_complete` no longer fails when an OpenAI-compatible service omits `usage`.
- Staging logs showed `EndError: summary is not in the contract` on both tries, so the model reply is not the expected JSON (offline text, prose, or a cut-off reply). Each rejected reply now logs `mode`, `stop_reason` and the first 500 characters, so the next reproduction shows which one it is.
- The code now appends a fixed JSON contract (`JUDGE_CONTRACT`) to the administrator's evaluation prompt, so a customized prompt cannot break the parser, and the judge limit rose from 1200 to 2000 tokens.
- After that change the judge passed, but the next staging log showed `EndError: notebook was refused twice`. The notebook step now logs every failed check (missing heading, too long, name, number, email, link) and the reply preview, and the second try tells the model what was wrong instead of repeating the same prompt.
- If the notebook keeps failing on formatting, the open decision is whether to keep the all-or-nothing rule (section 13.7) or follow section 14.4 and save the evaluation while keeping the previous notebook and queueing the event. Not changed yet.
- The client message now says the evaluation could not be completed and to try again in a moment; English entries were added for all three evaluation notices.
- Tests added: malformed judge reply retried, OpenAI reply without usage accepted. Syntax checks passed; the owner still needs to rebuild the image, reproduce, and share the logged traceback if it still fails.

### Open follow-ups: evaluation token ceiling and retries (2026-12-02)

- **Decision to review, not settled:** the owner suggested removing the judge's token ceiling entirely and instead telling the model in the prompt to keep the evaluation useful and short and avoid rambling. This is not implemented yet; agree the behavior before changing it.
- **Current values in code:** `JUDGE_MAX_TOKENS = 2000` (raised from 1200), `JUDGE_TRIES = 2` (a rejected judge reply is asked once more), the notebook call uses `max_tokens=3000`, `read_summary` keeps at most 1500 characters of the summary, and the default evaluation prompt asks for about 1000 characters.
- **Related default:** `partner_token_reserve` is 5000, which currently matches judge 2000 + notebook 3000. Raising or removing the judge ceiling means the reserve rule must be reviewed too.
- **Why a ceiling still matters:** `max_tokens` is an upper bound, not a target, so 2000 does not by itself cost more. Removing it removes the guard against a runaway reply, and for reasoning models the reasoning tokens also count against the limit.
- **Preferred direction if this is revisited:** make the judge ceiling an admin `AppSetting` (for example `partner_judge_max_tokens`, default 2000) rather than a code literal, and add the "concise, no rambling" instruction to the evaluation prompt. Keep `stop_reason=length` logging so a too-low ceiling is visible.
- **Retry behavior to watch:** the judge retry only covers a reply that breaks the JSON contract; HTTP/network errors still fail the run and are logged with the traceback. Both tries record usage, so a retry costs tokens twice.

## Report transcript and explicit evaluation (2026-12-02)

- The owner reported two bugs: a report's conversation showed the teacher's raw JSON instead of the reply, and pressing "evaluate" always answered that there were too few messages even after ending the lesson.
- `GET /v1/students/{id}/reports/{type}/{id}/messages` now parses each teacher answer with `parse_output` and returns the reply text plus `feedback` and `new_phrase`; `report-view.js` shows the correction and new phrase under the teacher's line.
- `finish_partner_session` gained `force=True`. An explicit end (`POST /sessions/{id}/end`) and the report's evaluate button now evaluate with at least one learner message; the `partner_min_messages_eval` setting still applies to automatic processing (timeout, retry, token exhaustion). The judge transcript also reads the teacher's reply text instead of raw JSON.
- Updated the setting help and `docs/partner/conversation-partner.md` section 13.7. Added tests for the parsed transcript and the forced short-lesson evaluation; `tests/learning/test_report_items.py` and `tests/partner/test_partner_phase2.py` passed locally (29 passed). Browser verification and an image rebuild remain for the owner.

## Unknown number on the sign-in code request (2026-12-02)

- The owner reported that asking for an SMS sign-in code with an unregistered number showed nothing and sent no SMS. The server used to return a silent success for `purpose: "login"` when the number had no account, so the form could not explain what happened.
- `POST /v1/web/user/otp/request` now returns `404` with `This number is not registered. Sign up first` for an unknown number in login mode. The reset flow still returns the silent success, so it does not reveal whether a number has an account.
- `login.js` shows the bilingual error and a "Go to sign up" link that carries the phone number to `/signup?phone=...`; `signup.js` prefills the phone field from that query.
- No cache-version bumps were kept: `/static/` already sends `Cache-Control: no-cache`, so browsers revalidate every asset. The legacy `?v=` query strings were also removed from every page asset URL, so pages no longer carry manual versions. `AGENTS.md` now says not to add or bump `?v=` for cache busting. `tests/accounts/test_web.py` was updated for the new `404`; the file passed locally (25 passed). The owner still needs to rebuild the image and verify the browser flow.

## Microphone permission and mobile speech (2026-12-02)

- The owner reported that on production the lesson microphone says the browser did not allow it, with no permission prompt, and that on mobile the microphone opens but nothing is transcribed.
- Likely causes: the member pages run inside the `/app` iframe, which had no `allow="microphone"`; and the staging address is plain `http`, where browsers block `getUserMedia` and speech recognition without a prompt.
- Changes: `shell.html` now sets `allow="microphone"` on `#shellFrame`, and every response carries `Permissions-Policy: microphone=(self)`; `common.js` gained `Z.micPermission()` and `Z.micHelp(reason)` with bilingual guidance for insecure, denied, unsupported, no-device and busy states. The lesson, free-topic and self-test microphones ask permission first, show the guide on failure, and surface recognition errors. On touch screens the pre-check stream is skipped and recognition starts inside the tap, so it cannot fight the phone's recognizer or lose the user gesture.
- Cache versions bumped: `common.js?v=30` on every page, `lesson.js?v=11`, `student.js?v=20`, `student-tools.js?v=14` on `student.html`.
- `tests/platform/test_shell.py` asserts the iframe allows the microphone. JS syntax checks (`node --check`) passed. The owner still needs to rebuild the image, serve over HTTPS, and verify the prompt and mobile dictation in a real browser.
## Owner decisions and regression tests (2026-12-10)

- The owner ran the suite: 345 passed and the ready-dialog simulation failed. The test's browser mock omitted `Z.levelMeter`, which lesson initialization requires; the mock was corrected and Node errors are no longer hidden by subprocess capture. The corrected test has not yet been rerun by the owner.
- The owner requires preserving approved behavior and design: do not apply personal visual or product preferences; ask when a decision needs confirmation. Add meaningful regression tests for requested changes, including responsive menu visibility and placement. The owner runs tests and Docker.
- Session readiness now defers server session creation and the timer until confirmation. The selected session panel is indicated, future lesson buttons are disabled, the current label is removed, mobile actions fit one row, and clicks in the member frame close the shell's open menus. The owner chose two theme-colored language buttons at the top of the profile menu and hiding the public mobile navigation for all visitors. JavaScript and test-file syntax checks and `git diff --check` passed. Regression tests were added but not run; runtime, Docker and responsive checks remain pending.

## Static asset references (2026-12-10)

- The owner confirmed that static asset references must not be manually versioned or bumped when files change. Undo the recent cache-version changes; existing historical query parameters remain as they were. `src/backend/main.py` already sets `Cache-Control: no-cache` for static files, requiring browser revalidation. Do not update many HTML pages for cache versions in future changes. The owner runs Docker and tests; actual HTTP cache behavior after rebuilding remains unverified.

## Header language and footer (2026-12-10)

- Signed-in users choose Persian or English from the profile menu on desktop and mobile; guests retain the header control. The shared page renderer no longer inserts a footer. Existing session progress and image changes remain local on the feature branch; see the current curriculum and site map for their final behavior.
- JavaScript and Python syntax and `git diff --check` passed. Docker rebuild, automated tests and visual checks remain unverified; the owner runs tests and Docker. Verify guest and signed-in language switching, frame synchronization, and footer removal on desktop and mobile after rebuilding.

## Lesson card preview (2026-12-10)

- The owner approved the standalone `docs/learning/session-card-preview.html` layout while retaining the site's existing font. The session cards now show a taller image, shorter button and ribbon, and the session number beside the title; the information icon was removed. Tests and Docker are run by the owner; the rebuild and visual checks on mobile and desktop remain unverified.

## Lesson images (2026-12-10)

- Replaced the built-in lesson images with the owner's 35 final Memole WebP images, mapped by topic ID in the session progress grid. Administrator-uploaded images take precedence; removing an upload restores the built-in image. Other topics retain the placeholder. The existing topic editor supports PNG, JPEG and WebP uploads.
- Tests and Docker are run by the owner; the image rebuild, running application and responsive visual checks remain unverified.

## Session progress layout (2026-12-09, superseded by lesson card preview above)

- The lesson progress button opens the lesson grid directly in the same styled container as lesson reports. Cards retain equal dimensions across rows, use shorter action labels, and reveal full truncated titles through an accessible information control.
- Regression checks were updated but not run; the owner runs tests and Docker. Rebuild the static image and check the panel, title control and card sizing on mobile and desktop in both languages.

## Session progress cards and topic images (2026-12-09, superseded by lesson images above)

- Lesson progress details now open a responsive card list inside the lesson panel, with topic number, image, completion count and current/upcoming state. Each card starts its selected topic with the chosen lesson duration; unlimited duration is for free talk and cannot start a topic. Dashboard rendering is unchanged.
- Admin topic editing accepts or removes a PNG, JPEG or WebP image up to 1 MiB; images are stored in SQLite, and startup adds the nullable column to existing databases. Existing topics use a placeholder.
- Added regression coverage; tests and Docker commands are reserved for the owner and have not been run. Rebuild the static image and manually verify both languages, responsive layout, images, topic selection, repeat counts and existing dashboards after startup.

## Lesson progress in the session panel (2026-12-09, superseded by current layout above)

- Added a closable lesson progress panel beside the lesson start and report buttons. It loads the same progress endpoint and reuses the dashboard card, including its details link; the dashboard itself is unchanged.
- Regression coverage was added but has not been run. The owner runs tests and Docker commands; rebuilding the static image and checking the panel in both languages and on mobile remain open.

## Documentation and tests (2026-12-01)

- Documentation is grouped under `docs/overview/`, `accounts/`, `learning/`, `partner/`, `billing/`, `operations/` and `testing/`. Automated tests are grouped under `tests/accounts/`, `admin/`, `billing/`, `learning/`, `partner/` and `platform/`; shared fixtures and learner helpers remain at the root of `tests/`.
- References and cross-test imports were updated. Static checks found no Python syntax errors, missing local test imports or broken relative documentation links. The first pytest run stopped during collection because of a `self_test` import; it was corrected, and the owner subsequently reported that the tests passed. The exact pass count was not provided.
- The owner successfully ran `docker compose build app` and `docker compose up -d --force-recreate app`. After startup, local HTTP checks returned 200 for `/health`, `/login`, and `/static/js/accounts/login.js`; the login page references the grouped script. A separate local editable installation, other pages, and interactive browser behavior remain unverified.
- The HTML site map and the tester checklist have historical content; warnings in those files point readers to the current Markdown map and advise checking the checklist against current behavior.

## Source layout (2026-12-01)

- The owner moved the Python packages directly to `src/backend/` and `src/frontend/`. Imports now use `backend` and `frontend`; source runs use `PYTHONPATH=src` and the app entry point is `backend.main:app`. The Dockerfile and package-data configuration use the same layout. Existing editable installations need reinstalling. The separate staging configuration (`bonshad2026/devops-stage`, `apps/zaban/app.json`) now also uses `backend.main:app` (commit `2971f7a`).
- Frontend pages and page scripts are grouped by area under `src/frontend/static/pages/` and `src/frontend/static/js/`; shared CSS, common JavaScript, partials, images, vendor assets and the offline page remain shared. Public page URLs remain unchanged. Static syntax, import-path and referenced-asset checks passed; the owner reports tests passed and confirmed the Docker rebuild and container recreation. Basic HTTP checks passed; interactive browser checks remain unverified. Older layout notes below are historical.

## Documentation index and runbooks (2026-12-02)

- Added `docs/index.md` (English, canonical) and `docs/index.html` (Persian, clickable) as the single entry point to every file under `docs/`. Both group the notes by topic and link the `.md` source plus the readable `.html` where one exists. New notes go under `docs/<topic>/` and are linked from both index files.
- Added `docs/operations/docker.md`: the Docker runbook (build, `up -d --force-recreate`, log/health checks, rebuilding after static-file changes, the `--progress=plain` way to see whether a build downloads, the guaranteed-offline `docker build --network=none -t zaban-app .` build, port changes, and data/rollback warnings).
- `docs/operations/deployment.md` gained a "0. Deployment routine (at a glance)" section that lists the ordered server steps and points to the Docker runbook and the staging release section. `AGENTS.md` "Where to look" now links the documentation index and the Docker runbook.

## Local workspace cleanup (2026-12-02)

- Removed from the working tree: the nested `devops-stage-local/` clone of `bonshad2026/devops-stage`, the `backups/` folder of pre-SQLite PostgreSQL dumps (about 5 MB, real personal data), and the empty root `zaban.db`.
- `.gitignore` now also ignores `devops-stage-local/`; it already ignores `backups/` and `*.db`. `.dockerignore` now excludes `backups` and `devops-stage-local` so local build contexts stay small and personal data never leaves the machine through Docker.

## Demo account seeding removed (2026-12-02)

- Removed the whole demo-account feature: the legacy demo-identity environment variables, the `Settings` demo fields, the demo tenant/adult seed functions, the sample demo plans and the standalone demo-data script. No demo account, password or API key is defined anywhere in the app or in `.env.example`.
- The app no longer seeds any account data at startup. `tests/conftest.py` creates a plain test tenant and adult once per session (see `tests/helpers_learner.py`); this is test setup, not app behavior.
- Removed the last demo-named test variables too: `tests/conftest.py` no longer sets `ZABAN_DEMO_STUDENT_USERNAME` / `ZABAN_DEMO_STUDENT_PASSWORD`, and `tests/accounts/test_web.py` no longer reads them. The old `test_logout_clears_access` depended on the removed demo student sign-in; it now signs in a normal test adult, checks `/v1/web/me` is `200`, logs out and checks it becomes `401`.
- Checked locally: `pytest --collect-only` collects 340 tests with no import errors, and `tests/accounts/test_web.py tests/accounts/test_accounts.py` passed (27 passed). Not yet verified: the owner runs the full test suite.

## Earlier backend organization (historical)

- Backend routes are grouped under `src/backend/zaban/routes/` by accounts, admin, billing, integrations, learning and public. Services are grouped under `src/backend/zaban/services/` by accounts, billing, integrations, learning, partner and settings. Imports, tests and current documentation were adjusted; the external conversation and database packages retain their locations. HTTP routes and behavior were not intentionally changed.
- Static syntax and module-path checks passed for backend and tests. The full test suite, package build, editable installation and Docker rebuild remain unverified; the owner runs those commands. Historical paths in this handoff describe earlier stages.

## Rules for every conversation

- The owner wants a staged architecture cleanup across configuration, backend, frontend, database, static assets, and deployment. First present and agree on priorities; carry out changes one phase at a time. Existing behavior can change when a simpler, better design warrants it, but substantial redesigns can be deferred and behavioral decisions must be agreed with the owner.
- Organize the code and folders so frontend, backend, APIs, database, configuration, and deployment have clear responsibilities and are easy to find. Apply these boundaries throughout future development, without adding unnecessary complexity.
- Avoid scattered hard-coded values and duplicated rules: define shared, changeable values and behavior in an appropriate single source of truth. Check code, configuration, and documentation for contradictions as the project evolves.
- The owner does not want configurable values defined as static literals in the source. Server-level values (base URL, database URL, secrets) come from the environment and are listed in `docs/operations/deployment.md`; service values (SMS/payment/AI keys, prices, contact details) are set in the admin panel and stored in `AppSetting`. When a value must be shared, define it once in the layer that owns it instead of repeating a literal.
- Keep agent instructions and project documentation concise, accurate, and organized by topic so an agent can understand and verify site behavior with minimal token use. Update the relevant authoritative documents alongside changes.
- Architecture phase 1 is documented in `docs/overview/architecture-phase-1.md`: current map, confirmed contradictions, risks requiring verification, proposed folder boundaries, staged work and owner decisions. It is a static review, not proof of runtime or deployment state.
- Configuration phase: centralized CORS configuration and positive TTL, environment and HTTP URL validation in `config.py`, changed the unset `BASE_URL` default to local Docker port 8020, and aligned `.env.example`, deployment, ports and README guidance. Production environments must explicitly set their public `BASE_URL`; direct port 8010 runs must set it accordingly. `tests/platform/test_config.py` was included in the owner's full run; see the recorded result below. Migration and API restructuring remain later phases.
- The owner requested physical separation of frontend, backend and database code inside `src`, and organization by feature across frontend and backend. Keep public URLs and existing data safe, document actual paths, and verify package installation and release assets when changing layout.
- Earlier layout and test results below are historical; use the source-layout and test-status sections at the top for the current paths and latest reported result.
- An earlier editable installation attempt with `--no-build-isolation` failed because `.venv` lacked `setuptools`; no dependencies were downloaded. Package build and editable install still require validation when the build dependency is locally available or the owner authorizes a download.
- The user runs Git commands, including creating branches, staging, committing, merging, and pushing. Provide the commands for the user to run; execute a Git action yourself only when the user explicitly authorizes that particular action, and treat that authorization as valid for that one occasion only.
- Keep this handoff current throughout the work: add new decisions, relevant issues, changes, and results whenever they matter for future conversations. Ensure handoff updates are committed and pushed to Git so they are available on other computers; give the user the necessary commands to do this.
- Read this `HANDOFF.md` at the beginning of every conversation, along with `README.md` and the relevant project notes.
- The user runs Docker commands. Use existing local images and build cache; do not pull or download images, packages, or dependencies to resolve build problems. A normal Docker build can still contact the network if an image or layer is missing, so never promise that it is offline without an enforced network restriction. Inspect local images and ask the user to share any build error.
- For future builds, prefer locally available Docker images, cached build layers, and cached packages or dependencies. Do not suggest downloading or updating any of them when a usable local copy exists. If a required item is missing from the local cache, explain what is missing and ask the user before any download; the earlier approval to download `python:3.13-slim` was only for that specific image. The user runs the commands. Do not claim a build is offline merely because `--pull=false` was used: package installation can still access the network.
- The user normally runs tests, Docker commands, and other time-consuming commands that are easier for them to run. Give them the appropriate command and wait for the result. Run such a command yourself only when the user explicitly asks you to perform that particular action; that permission applies once to the requested action and does not change the default for later commands.

## Local Docker database update (2026-12-01)

- The user migrated the development data into SQLite and restarted the app. The migration reported matching table counts and passed SQLite integrity and foreign-key checks; after startup, the app reported SQLite integrity `ok`, 5 students and 13 payments.
- The owner requires SQLite only in development and production. Compose uses `/data/zaban/zaban.db` in the persistent `sqlite_data` volume; the application rejects non-SQLite database URLs. Older handoff notes about other local databases and the Docker build blockage are historical.
- The owner authorized removal of the old database service and its backups. The user runs Docker cleanup commands; do not assume containers, volumes, or images have been removed until they confirm.
- The user confirmed removal of `zaban-db-1` and `zaban_pgdata`. The shared `postgres:16-alpine` image remains because other projects use it. The local dump was removed. The user ran the full test suite (324 passed), rebuilt the app image, recreated the container, and verified SQLite integrity `ok`, 5 students and 13 payments.
- The user authorized and successfully pulled `python:3.13-slim`, built `zaban-app`, and recreated the app before this SQLite configuration change. The earlier Docker build blockage described below is historical.

Date: 2026-12-01 (updated after the plan, token top-up and sign-up work)

## User preferences

- Communicate in Persian and guide the user one step at a time when configuring services.
- Never commit, push, create a tag, or deploy without the user's explicit permission for that action. The user most recently emphasized that changes should stay local until they authorize a commit.
- Follow `AGENTS.md`: read `README.md` and relevant topic notes, use feature branches, preserve unrelated work, and do not expose secrets.

## Repositories and local state

- Zaban repository: `C:\My Job\zaban`, GitHub `bonshad2026/zaban`.
- DevOps Stage is a separate Git repository on GitHub (`bonshad2026/devops-stage`) that holds the Liara deployment configuration. It must never be added to this project; clone it outside this tree when a deployment change is needed. The old nested clone at `C:\My Job\zaban\devops-stage-local` was removed on 2026-12-02.
- Zaban local `main`, remote `main`, and remote `develop` were at `8057dff` when this handoff was written. Check current status and remote refs before further work.
- DevOps local `main` was clean; its remote deploy workflow updates `deploy.lock.json` after a successful deployment, so fetch and inspect before changing it.

## Deployment

- Liara app `bstage` runs content-creator and Zaban together behind Nginx; Zaban is routed under `/zaban`.
- DevOps supports Python 3.13 and the user merged its Zaban and SQLite integration to `main`. The user created a persistent Liara disk named `zaban`, configured `ZABAN__ENVIRONMENT`, `ZABAN__DATABASE_URL=sqlite:////data/zaban/zaban.db`, `ZABAN__BASE_URL`, `ZABAN__SECRET_KEY`, and `ZABAN__ADMIN_PASSWORD`, and added the `DEVOPS_STAGE_TOKEN` GitHub Actions secret to the Zaban repository. Do not print or request secret values.
- Zaban release workflow `.github/workflows/release.yml` packages a tagged release and dispatches deployment to DevOps. Tag `v0.1.1` was pushed; the Zaban release workflow succeeded and DevOps deployment run 46620683337 completed successfully. The user reported the page loads.
- SQLite data is on the persistent disk; it should be backed up consistently, and the staging setup runs a single Zaban process. Do not migrate or delete data without explicit authorization.

## Staging 502 fix (2026-12-02)

- The user reported `GET http://stage.tibasoft.ir/zaban/` returning 502 Bad Gateway after the latest `main` deployment. The Liara deploy log shows the build, push and release all succeeded, so the failure was at container runtime, not in the build.
- Root cause: Zaban's source moved to `src/backend/` and its entry point is now `backend.main:app`, but the separate DevOps Stage config (`bonshad2026/devops-stage`, `apps/zaban/app.json`) still had `"entry": "zaban.main:app"`. The launcher ran `uvicorn zaban.main:app`, which cannot import that (missing) module, so the Zaban child process crashed and Nginx returned 502 for `/zaban/` while the dashboard at `/` still served.
- Fix: DevOps Stage commit `2971f7a` set `apps/zaban/app.json` `entry` to `backend.main:app`; it is pushed to `main` of `bonshad2026/devops-stage`.
- Pending: re-run the DevOps deploy workflow (Actions > deploy > `main`, project `zaban`, version `0.1.3`) so the image rebuilds, then confirm `/zaban/` returns 200. Zaban release `v0.1.3` already contains the correct `src/backend` layout.
- Earlier Bootstrap/base-path issue (historical): HTML under `/zaban` did not prefix the `data-rtl` / `data-ltr` stylesheet URLs; fixed in the base-path prefixing used by `src/backend/base.py`, with checks in `tests/platform/test_base_path.py`. Re-verify the language switch on the deployment.

## Reminder

This file is a shared handoff, not automatic persistent memory. Read it at the beginning of each conversation and update it when the project state changes. Never include secrets.

---

# Part 2: sign-up, monthly plan, plan reservation and token top-up

The branch and deployment status in this historical section describe the earlier work session; use Git to check the current status.

## What the user asked for, in order

1. Say whether the `main` and `develop` branches are in sync, locally and on the remote.
2. Create a new branch from `main` and do the work there.
3. Make the architecture correct, and remove raw HTML/CSS in favour of Bootstrap.
4. Explain why sign-up insisted on an existing customer, and fix that logic.
5. Give every customer their own token budget, with no mixing between customers.
6. Do all of the agreed changes, then update this handoff, then write a document (MD + HTML) about the sign-up, plan and top-up flow.

## Branch and git state

- Branch: `feature/zaban-work-2026-12-01-2`, created from `main`. `main` and `develop` were both at `b36318d` locally and on the remote when this was written.
- Everything is uncommitted. Nothing was committed, pushed, tagged or deployed. The user has not authorized any of those.
- The separate DevOps deployment repository must stay out of the Zaban repository.
- Use `git status` and `git diff` before continuing; the user works in the same tree.

## Agreed business rules (final)

These are the rules the user confirmed. They are implemented; do not change them without asking.

1. Every customer is one adult who learns for themself. No organizational or multi-seat buying.
2. Sign-up must not depend on any customer existing.
3. The administrator sets the price and the token count of each monthly plan in the panel.
4. A plan period lasts exactly the plan's own number of days from the moment it is activated (default 30).
5. Unused plan tokens expire at the end of the period. Nothing carries over.
6. Buying a plan while a period is running is allowed. It is stored as a reservation and starts the moment the running period ends. No early activation.
7. Token top-ups: the administrator defines packages (tokens and price). These never expire and are spent only after the plan's own tokens.
8. Consumption order: plan tokens first, then top-up tokens.
9. Both the adult and the administrator see plan tokens (used and left) and top-up tokens (used and remaining), separately for each customer.
10. Open item: whether an adult with only top-up tokens and no running period may use the service. Today `require_plan` requires an open period, so the answer is no. Ask the user before changing this.

## What changed in the code

- `src/zaban/models.py`: `Tenant.kind` (`customer`/`platform`), `BillingPlan.kind` (`plan`/`topup`), new `PlanReservation`, and `Guardian.extra_tokens_remaining` / `extra_tokens_used`.
- `src/zaban/db.py`: the four new columns in `ADDED_COLUMNS`, so an existing database picks them up.
- `src/zaban/services/tenants.py` (new): `platform_tenant()` creates the website's own account once; `is_platform()`.
- `src/zaban/services/payments.py`: `period_is_open`, `plan_tokens_left`, `extra_tokens_left`, `tokens_left`, `has_active_plan`, `start_plan`, `activate_due_reservations`, `queued_plan_count`, `confirm_payment`, `charge_plan_tokens`, `require_plan`.
- `src/zaban/web.py`: sign-up uses `platform_tenant()`; the "service is not ready" 503 is gone; `plan-status` and `me` report the new numbers.
- `src/zaban/billing.py`: `GET /packages`, `POST /topup/checkout`, `GET /usage`; `checkout` now books a reservation instead of answering 409; `current_plan` reports `period_open`, both token balances and the reservation count.
- `src/zaban/admin.py`: `kind` filters on plans, the `/token-packages` endpoints, and the per-adult token columns.
- `src/zaban/seed.py`: the default plan and the demo plans are created as `kind="plan"`; the "switch off every other plan" step no longer touches token packages.
- `activate_due_reservations` is called before every plan check: `api.py`, `conversation/api.py`, `reports.py`, `web.py`, `billing.py`.
- `src/zaban/services/metering.py`: the platform account has no quota of its own.
- `src/zaban/services/partner_budget.py`: the budget and the warnings count plan tokens plus bought tokens.
- Front end: `plan.html` and `plan.js` (plan cards, package cards, reservation hint, separate token rows), `admin.html` and `admin.js` (the "شارژ توکن" tab and its dialog, token columns in the adults table), `student.js` (the used-up message mentions top-up), `common.js` (new `ERROR_TEXT` entries for the token package and used-up tokens).
- Cache versions were bumped: `common.js?v=29` on every page, `plan.js?v=2`, `student.js?v=19`, `app.css?v=53` on the plan page.
- Earlier Bootstrap cleanup on the same branch: `mt-4` in `admin.html`, `text-nowrap` in `landing.html`.

## Documentation written for the user

- `docs/billing/registration-plan-and-topup.md` and `docs/billing/registration-plan-and-topup.html` describe the sign-up, plan, reservation, top-up, usage report and payment flow, plus the open question in rule 10.
- `docs/overview/site-map.md` now lists the `packages` admin tab.
- `AGENTS.md` points to the new document.

## Tests

- `pytest` passes in full: 324 tests.
- `tests/billing/test_plan_page.py` was rewritten for the new rules: reservation instead of 409, reservation activation at the period end, top-up spending order, expiry of plan tokens only, platform-tenant sign-up, and two adults never sharing numbers.
- `tests/admin/test_public_admin.py` covers the admin token-package endpoints and the booked-next-plan behaviour.
- `tests/partner/test_partner_phase2.py`, `tests/platform/test_full_scope.py` and `tests/billing/test_dev_pay_base_path.py` were adjusted for the new fields, the new booking behaviour and the versioned script address.

## What is still open

1. Four questions were put to the user and are still unanswered; see Part 3.
2. Static files are baked into the Docker image. The previously blocked local rebuild succeeded; see the current status above.
3. Check current Git and deployment status before any further release.

---

# Part 3: historical notes from the previous conversation

## Branch

`feature/zaban-work-2026-12-01-2`, created from `main` (`b36318d`). Everything is uncommitted and unstaged. The separate DevOps deployment repository must stay untracked.

## How the user wants to work from here (persist these)

- The user runs the Docker commands themselves. Do not run `docker build`, `docker compose build`, `docker pull` or any other Docker command unless they ask for it.
- Never pull or download images, packages or dependencies to solve a build problem. The user has the images locally and wants the build to use what is already on this computer. Keep internet use to a minimum in every task.
- The user runs the tests themselves. Give the command; do not run the suite unless asked.
- Do not `git push` unless the user explicitly says so. The same goes for commit, tag, merge and deploy.

## Previous Docker rebuild blockage (resolved)

- `docker compose build app` fails while resolving the base image:
  `failed to resolve source metadata for docker.io/library/python:3.13-slim ... 403 Forbidden`.
- `docker compose up -d --force-recreate app` still starts the old image, so `http://127.0.0.1:8020/plan` does not contain the new markup yet (the check for `packageList` returns `False`).
- Local image store at the time of writing: `zaban-app:latest` (203 MB) plus many dangling `<none>` images, `postgres:16-alpine`, `node:22-alpine` and others, but **no image tagged `python:3.13-slim`**. BuildKit therefore has no local metadata for that tag and reaches out to the registry.
- The fix that avoids the network: find the local Python 3.13 base among the dangling images (or reuse the parent of `zaban-app:latest`) and give it the tag the Dockerfile asks for, for example `docker tag <id> python:3.13-slim`, then build with `docker compose build app`. Alternatively point `FROM` in the `Dockerfile` at the exact local tag. Do not solve this by pulling.
- `docker history zaban-app:latest` was the command that would show the base layer; it was interrupted, so the parent image id is still unknown.

## Questions waiting for the user

1. May an adult with only top-up tokens and no running plan period use the service? Today `require_plan` requires an open period, so the answer is no. My recommendation was yes.
2. May an adult who never bought a plan buy a token package? Today yes, the top-up page is open to any signed-in adult.
3. When a plan the administrator has switched off was already paid for and reserved, should it still start when its turn comes? Today a deleted plan cancels the reservation, but a deactivated plan still starts, because the money was paid.
4. Should an adult be able to cancel a reservation they booked for a future period? There is no way to cancel one today.

## Verified before stopping

- The full suite passed (324 tests) when it was last run here.
- The whole flow was exercised over HTTP against a local run: admin creates a plan and a token package, an adult signs up, buys the plan (starts at once), buys a second plan (booked, `reserved: true`, `reserved_plans: 1`), buys a token package (`extra_tokens_remaining: 5000`), and `/usage`, `/me` and `/payments` all report the separate numbers.
- `node --check` passes on `plan.js`, `admin.js`, `common.js` and `student.js`.
- Not done: a real click-through of `/plan` and the "شارژ توکن" tab in a browser.
