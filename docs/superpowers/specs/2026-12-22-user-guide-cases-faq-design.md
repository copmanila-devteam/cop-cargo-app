# User guide: "why" cases, FAQ and greeting

Date: 2026-12-22. Approved by Emmanuel in chat.

## Intent
Help each user, especially elderly and non-technical people, understand why a step matters, not only what to press.

## Goals
- Every role step shows a 2-3 sentence case: situation, action, what happens if skipped.
- A FAQ tab beside the steps, per role, about 5-8 questions, answers of 1-3 sentences, each linking to its step, with one search box that filters as you type.
- A greeting with the reader's first name, role and campus.
- Sign-in page: general cases and general FAQ, no name.
- Fix the outdated "Verify the voucher" step: the code is hidden from the verifier and letter case does not matter.

## Non-goals and anti-goals
- No database change, no new admin screen for editing text, no other language.
- Cases are made-up examples and labelled "Example". No real member names or amounts.
- Never show one role another role's cases, questions or pictures.
- No claim about the app that the code does not support.

## Constraints
Same page and wizard; 1.24.x patch release with release notes; readable names; standard look across roles; 44px touch targets; 12px minimum text; older Android browsers; end-to-end test afterwards.

## Approaches
1. Text in `cashier/user_guide/steps.json`, greeting from the signed-in account (chosen: no database change, same access rules, smallest).
2. Cases built from each user's live records: more personal, but more code and more ways to show wrong or private data.
3. Text edited in the database by an Admin: easier to update, but needs a migration and an editing screen.

## Source of FAQ
Drafted from how the app behaves. They are expected questions, not collected ones. Real Support questions replace them when available.

## Left to the builder
Exact wording, layout of the two tabs, and how the name and campus reach the page.
