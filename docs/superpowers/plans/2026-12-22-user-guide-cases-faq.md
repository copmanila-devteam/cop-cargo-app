# User Guide Cases, FAQ and Greeting Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every user guide step says why it matters, each role has a searchable FAQ, and the guide greets the reader.

**Architecture:** All text goes in `cashier/user_guide/steps.json`. `guide-step.js` shows the case, so the guide and the sign-in help both get it. The steps endpoint adds who is reading; `guide.js` adds the greeting and a Steps / FAQ switch.

**Tech Stack:** Django 5.2, plain JavaScript, CSS. No database change.

**Spec:** `docs/superpowers/specs/2026-12-22-user-guide-cases-faq-design.md`

## Global Constraints
- 1.24.x patch release: the next free number when work starts (1.24.102 if the version is still 1.24.101). Another session is releasing on this branch, so read `APP_VERSION` first.
- No database change. English only.
- Cases are made-up examples, labelled `Example`. No real member names or amounts.
- A role never receives another role's cases, questions or pictures.
- No claim the code does not support. Check each case against the view or template that does the work.
- Touch targets at least 44px, text at least 12px, readable names, existing guide colours and button style.
- Old Android browsers: no optional chaining (`?.`), `??` or `replaceAll` in guide scripts.
- Do not commit: the version files already hold uncommitted work from other releases.

## Review Focus
- Reader with no first name or no campus: greeting has no empty commas, "None" or "undefined".
- FAQ search with no match, capitals or extra spaces: shows `No questions match.`, or matches anyway.
- Person with two roles switching role while on FAQ or with a search typed: the new role's full list shows.
- Saved offline copy: still shows greeting and FAQ, and is erased at sign-out as today.
- Escape and Close still work after opening a step from a FAQ answer; focus returns to that answer's button.

Tests run on a copy of the repository (the repository's `venv` is for Windows).

---

### Task 1: Content and data

**Files:** Modify `cashier/user_guide/steps.json`, `cashier/user_guide_views.py`. Create `cashier/tests_release_1_24_102.py`.

**Interfaces (produces):**
- Every step: `"why": str`, 2-3 sentences: situation, action, what happens if skipped. No `Example` prefix in the text.
- Every role: `"faq": [{"question": str, "answer": str, "step_id": str}]`, 5-8 entries; `Everyone` also 5-8. Answers 1-3 sentences. `step_id` is a step of the same role.
- `reader_of(user) -> dict` with `first_name`, `role`, `campus` (empty string when missing). `/user-guide/steps.json` returns `{"reader": ..., "roles": [...]}`. `general.json` has no `reader`.

- [ ] **Step 1: Write failing tests**

```python
def test_every_step_has_a_case(self):
    for role in load_all_guide_roles():
        for step in role["steps"]:
            self.assertTrue(20 <= len(step.get("why", "")) <= 320, step["id"])

def test_every_role_has_questions_about_its_own_steps(self):
    for role in load_all_guide_roles():
        step_ids = {step["id"] for step in role["steps"]}
        self.assertTrue(5 <= len(role["faq"]) <= 8, role["name"])
        for entry in role["faq"]:
            self.assertIn(entry["step_id"], step_ids)

def test_reader_is_the_signed_in_person(self):
    # leader: first_name "Ana", campus "Marikina"
    self.assertEqual(data["reader"], {"first_name": "Ana", "role": "Leader", "campus": "Marikina"})

def test_missing_name_and_campus_are_empty(self):
    self.assertEqual(reader_of(superuser_without_name_or_campus), {"first_name": "", "role": "Admin", "campus": ""})

def test_sign_in_help_has_no_reader(self):
    self.assertNotIn("reader", Client().get("/user-guide/general.json").json())

def test_verify_step_no_longer_sends_cashier_to_the_code(self):
    step = step_by_id("cashier-verify")
    self.assertNotIn("Voucher** column", step["note"])
    self.assertIn("Capital and small letters", step["note"])
```

- [ ] **Step 2:** Run `python manage.py test cashier.tests_release_1_24_102`. Expected: FAIL (`why`, `faq`, `reader` missing).
- [ ] **Step 3:** Add `reader_of` and the `reader` key.
- [ ] **Step 4:** Write `why` and `faq` for all seven sections (78 steps). Fix `cashier-verify`: instructions end with `Type the 7 characters the Leader presents, then press **Verify Voucher**.`; note is `The code stays hidden from you until the trip is verified. Capital and small letters are treated the same.`
- [ ] **Step 5:** Run the tests again. Expected: PASS.

### Task 2: Show it

**Files:** Modify `static/user-guide/guide-step.js`, `static/user-guide/guide.js`, `static/user-guide/guide.css`, `templates/user_guide.html`, `templates/partials/login_help.html`, `static/js/service-worker.js` and `GUIDE_CACHE_NAME` (both to `cargo-guide-v3`).

**Interfaces (consumes Task 1):** `step.why`, `role.faq`, `reader`.
**Produces:** `showStepText(step, introElement, instructionList, noteElement, whyElement)`; elements `guide-greeting`, `guide-modal-why`, `login-help-wizard-why`, `guide-tab-steps`, `guide-tab-faq`, `guide-faq-search`, `guide-faq`.

- [ ] **Step 1: Add failing tests**: page contains the ids above; `guide-step.js` contains `Example`; both cache names are `cargo-guide-v3`.
- [ ] **Step 2:** Run; expected FAIL.
- [ ] **Step 3:** Case box headed `Why this matters (example)` above the instructions, hidden when `why` is empty. Built with `textContent` only.
- [ ] **Step 4:** Greeting `Hi Ana. Leader, Marikina.`, leaving out missing parts.
- [ ] **Step 5:** Steps / FAQ buttons styled like the role buttons. Each question is a `<details>` with its answer and a `Show me the step` button that opens the step window. Search filters question and answer text, ignoring case and outer spaces. Sign-in help lists the general FAQ under its wizard.
- [ ] **Step 6:** Run tests; expected PASS.

### Task 3: Release and end-to-end check

**Files:** `cargo_reports/settings.py`, `cashier/release_notes_data.py`, `ops_reports/frontend/src/data/releases.ts`, `ops_reports/frontend/package.json`, `package-lock.json`; move `VersionMilestoneTests` from `cashier/tests_release_1_24_101.py` to the new test file.

- [ ] **Step 1:** Release title `Why each step matters`; one line each for cases, FAQ and greeting.
- [ ] **Step 2:** Run `python manage.py test`. Expected: only the 7 known `e2e` failures.
- [ ] **Step 3:** In a browser at 390px and 1280px, as Leader, Pastor+Cashier and signed out: greeting, case, FAQ search, Show me the step, Escape, no console errors.
- [ ] **Step 4:** Report deploy steps: `build_frontend.bat`, `collectstatic`, restart.
