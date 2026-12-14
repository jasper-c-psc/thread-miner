---
name: implementing-ux-fixes
description: >
  Use when the user has approved a pain-point audit and wants the approved
  UI copy, pricing, FAQ, or onboarding changes implemented and verified.
---

# Implementing UX fixes

Apply the rows the user approved in `PAIN_POINT_AUDIT.md`. Use the customer's words from that row's quote in the heading or the objection answer. Leave the quote URL out of the UI.

This skill is done when each approved row is either updated or skipped with a reason, and you have reported the exit status of the repo's existing check.

## Steps

1. **Read the approval.** Open `PAIN_POINT_AUDIT.md`. Change a row only when the user named its number, or named its theme. When they approved the audit without numbers, change every P0 row and list the P1 rows you left.
   Done when you have a written list of row numbers for this pass.

2. **Order the work.** Apply P0 rows before P1 rows. Leave P2 rows unread by the editor. P2 is a product decision, not a copy edit.
   Done when the diff touches only rows on the list.

3. **Edit the surface named on the row.** Match the components and voice already in that file. One row, one change. Put a phrase from the row's quote in the heading or the answer to that objection, so a visitor sees their own wording.
   Done when the new copy answers the gap named on the row (`missing`, `contradicted`, `buried`, or `jargon`).

4. **Verify with the check the repo already has.** Run the build, lint, or test script in `package.json`, `pyproject.toml`, `Makefile`, or the repo's readme. Paste the command and its exit status.
   When the repo has no check, say so and stop. Do not add a test framework in this pass.
   Done when a failing check you caused is fixed, or you have reported a failure you could not fix.

5. **Report.** For each row number: the file you changed, the phrase you took from the quote, and the check result. Name any approved row you skipped and why.

## Common mistakes

- Implementing P2, or a P1 row the user did not approve, in the same pass as P0.
- Rewriting the page in founder language when the quote already has the phrase to use.
- Declaring the change done without the check command's exit status.
- Adding a new analytics event, a dependency, or a refactor the row did not ask for.
