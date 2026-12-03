# AGENTS.md for ledgerd

Read all of this before starting.

## Overview

- Follow best practices for Django.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Note (Jul 2025): import broke because of an unpinned dependency; fixed in KES-317.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Context: in Apr 2025 we had an incident with a timezone in a statement date. See KES-555.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
- Context: in Jan 2025 we had an incident with an unpinned dependency. See KES-254.

- Be careful when touching matching.

- Note (Apr 2025): posting broke because of float rounding; fixed in KES-377.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Note (Oct 2025): posting broke because of a slow query in rematch; fixed in KES-411.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Context: in Apr 2025 we had an incident with a duplicated webhook. See KES-101.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Celery tasks must be safe to retry: derive an idempotency key from the business key, not the task id.
- Context: in Apr 2025 we had an incident with an unpinned dependency. See KES-388.

- Note (May 2025): posting broke because of a slow query in rematch; fixed in KES-364.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Fill in the PR template's Contract field and "least sure about".
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Context: in Nov 2025 we had an incident with a slow query in rematch. See KES-317.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- `ledgerd/matching/tolerances.py` changes only with a ticket that names the tolerance and the new value.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
- Note (Dec 2025): import broke because of a Celery retry; fixed in KES-510.

- Context: in Feb 2025 we had an incident with a slow query in rematch. See KES-309.
- Note (Nov 2025): posting broke because of a duplicated webhook; fixed in KES-116.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- `ledgerd/posting/` contains the posting code.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Note (Oct 2025): posting broke because of float rounding; fixed in KES-178.

- Note (Dec 2025): rematch broke because of a Celery retry; fixed in KES-289.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Note (Sep 2025): rematch broke because of a slow query in rematch; fixed in KES-308.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- `ledgerd/matching/tolerances.py` changes only with a ticket that names the tolerance and the new value.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- ledger-web: run `npm run storybook` to check a component.


## Setup

- Run `make quick` for the fast suite.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Context: in May 2025 we had an incident with an unpinned dependency. See KES-350.

- Context: in Jan 2025 we had an incident with a slow query in rematch. See KES-371.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- Note (Mar 2025): a nightly job broke because of a duplicated webhook; fixed in KES-482.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
- Context: in Jun 2025 we had an incident with float rounding. See KES-205.
- Context: in Aug 2025 we had an incident with a slow query in rematch. See KES-200.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Note (May 2025): a nightly job broke because of float rounding; fixed in KES-282.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- React components in ledger-web use CSS modules, not styled-components.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- Note (Sep 2025): rematch broke because of a renamed registry key; fixed in KES-411.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Note (Sep 2025): a nightly job broke because of a duplicated webhook; fixed in KES-374.

- Context: in May 2025 we had an incident with a timezone in a statement date. See KES-347.

- Note (Nov 2025): import broke because of an unpinned dependency; fixed in KES-141.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Context: in Jul 2025 we had an incident with a Celery retry. See KES-116.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
- `tests/` is where test lives.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
- Every importer has a test under `tests/importers/`.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
- Context: in Jul 2025 we had an incident with an unpinned dependency. See KES-101.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- Note (Apr 2025): rematch broke because of a renamed registry key; fixed in KES-431.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
- `scripts/` is where script lives.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Context: in Aug 2025 we had an incident with a timezone in a statement date. See KES-385.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Context: in Feb 2025 we had an incident with an unpinned dependency. See KES-448.

- Context: in Apr 2025 we had an incident with a slow query in rematch. See KES-295.
- Note (Nov 2025): posting broke because of float rounding; fixed in KES-408.

- React components in ledger-web use CSS modules, not styled-components.


## Testing

- Known flaky: `test_rematch_tolerance`. Re-run once before investigating.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Note (Feb 2025): rematch broke because of a slow query in rematch; fixed in KES-358.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
- ledger-web: run `npm run storybook` to check a component.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Context: in Feb 2025 we had an incident with a timezone in a statement date. See KES-127.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Known flaky: `test_rematch_tolerance`. Re-run once before investigating.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.

- Be careful when touching matching.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- Posted journal lines are immutable. Corrections are new adjustment lines.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- Never edit a file listed in `MIGRATIONS_APPLIED.txt`; write a new migration.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Context: in Jun 2025 we had an incident with a Celery retry. See KES-117.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
- Context: in Nov 2025 we had an incident with a timezone in a statement date. See KES-296.
- Note (Apr 2025): import broke because of a Celery retry; fixed in KES-454.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.

- Make sure the code is readable.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Note (Nov 2025): rematch broke because of a timezone in a statement date; fixed in KES-214.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Context: in Nov 2025 we had an incident with a Celery retry. See KES-327.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- The `ledgerd/posting/` directory holds posting modules.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Note (Aug 2025): rematch broke because of a slow query in rematch; fixed in KES-538.
- Make sure the code is readable.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- Context: in Nov 2025 we had an incident with float rounding. See KES-137.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Context: in Nov 2025 we had an incident with a timezone in a statement date. See KES-455.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Note (Nov 2025): import broke because of a slow query in rematch; fixed in KES-474.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
- The `ledgerd/api/` directory holds API modules.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.

- Context: in Apr 2025 we had an incident with float rounding. See KES-314.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Context: in Apr 2025 we had an incident with a duplicated webhook. See KES-157.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.


## Money

- Note (Aug 2025): import broke because of a renamed registry key; fixed in KES-433.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Note (Jul 2025): import broke because of a renamed registry key; fixed in KES-106.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Be careful with money.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
- `ledgerd/api/` contains the API code.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- Note (Feb 2025): import broke because of a renamed registry key; fixed in KES-324.

- Statement fixtures live in `tests/fixtures/statements/`.
- Every importer has a test under `tests/importers/`.

- Context: in Nov 2025 we had an incident with a Celery retry. See KES-248.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.

- Use `black` to format; CI rejects unformatted files.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.

- For currency arithmetic use `kmoney.Amount`; it handles VAT rounding for you. Example: `kmoney.Amount('12.50').vat()`.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- Note (Dec 2025): rematch broke because of an unpinned dependency; fixed in KES-378.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- In `ledger-web`, use the `useLedgerQuery` hook for data fetching.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
- Note (Apr 2025): a nightly job broke because of a renamed registry key; fixed in KES-513.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.

- Context: in Mar 2025 we had an incident with a Celery retry. See KES-107.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Deploys go out from `deploy/heroku.yml`.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- `ledgerd/api/` is where API lives.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- `ledgerd/importers/` is where importer lives.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.

- Follow best practices for Django.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
- For currency arithmetic use `kmoney.Amount`; it handles VAT rounding for you. Example: `kmoney.Amount('12.50').vat()`.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- Note (Feb 2025): import broke because of a timezone in a statement date; fixed in KES-322.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
- Note (Jan 2025): import broke because of a slow query in rematch; fixed in KES-115.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
- The `ledgerd/importers/` directory holds importer modules.
- Be careful when touching matching.

## Matching

- Note (Nov 2025): import broke because of float rounding; fixed in KES-294.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- Note (Jun 2025): rematch broke because of a Celery retry; fixed in KES-193.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Note (Jul 2025): rematch broke because of a slow query in rematch; fixed in KES-262.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  Tom has more history on this than anyone; check with him before changing anything in this area.
- Context: in Jun 2025 we had an incident with a slow query in rematch. See KES-464.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- `ledgerd/matching/` contains the matching code.

- Context: in Dec 2025 we had an incident with a slow query in rematch. See KES-109.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Format onboarding steps are in `docs/importers/ONBOARDING.md`.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
- Context: in Mar 2025 we had an incident with a Celery retry. See KES-441.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- Be careful with money.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
- Note (Apr 2025): posting broke because of a Celery retry; fixed in KES-181.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
- Context: in Aug 2025 we had an incident with a renamed registry key. See KES-472.

- Context: in May 2025 we had an incident with a duplicated webhook. See KES-161.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.

- Context: in Jun 2025 we had an incident with a timezone in a statement date. See KES-550.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
- Context: in Jun 2025 we had an incident with a timezone in a statement date. See KES-403.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
- Context: in Jul 2025 we had an incident with float rounding. See KES-352.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- Context: in Aug 2025 we had an incident with an unpinned dependency. See KES-512.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
- Note (Sep 2025): rematch broke because of an unpinned dependency; fixed in KES-418.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
- `ledgerd/importers/` is where importer lives.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Context: in Jul 2025 we had an incident with a Celery retry. See KES-171.
- Context: in Jun 2025 we had an incident with float rounding. See KES-345.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- Context: in Aug 2025 we had an incident with a Celery retry. See KES-223.

- Note (Mar 2025): posting broke because of an unpinned dependency; fixed in KES-177.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.

- Note (Aug 2025): a nightly job broke because of a duplicated webhook; fixed in KES-156.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.

## Importers

- Context: in Oct 2025 we had an incident with float rounding. See KES-231.

- Context: in May 2025 we had an incident with float rounding. See KES-253.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- Note (Aug 2025): rematch broke because of a duplicated webhook; fixed in KES-290.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Context: in Aug 2025 we had an incident with a duplicated webhook. See KES-394.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- Note (Oct 2025): posting broke because of a renamed registry key; fixed in KES-341.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- `tests/` contains the test code.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Note (Jun 2025): a nightly job broke because of an unpinned dependency; fixed in KES-339.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.

- Follow best practices for Django.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.

- In `ledger-web`, use the `useLedgerQuery` hook for data fetching.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
- Before touching matching, read `docs/matching/README.md`.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Context: in Sep 2025 we had an incident with a renamed registry key. See KES-321.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- We keep functions under 30 lines.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.

- Agent PRs on `ledgerd/matching/` and `ledgerd/posting/` need two approvals.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
- Type-check posting and matching with `make typecheck` before asking for review.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Note (Jun 2025): a nightly job broke because of a Celery retry; fixed in KES-263.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- Note (Jul 2025): rematch broke because of a timezone in a statement date; fixed in KES-480.

- Never comment out a test. Delete it or fix it, and say which in the PR.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- Context: in Mar 2025 we had an incident with float rounding. See KES-150.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Context: in Sep 2025 we had an incident with a Celery retry. See KES-293.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Be careful with migrations.

- All views have integration tests.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- Note (Oct 2025): posting broke because of float rounding; fixed in KES-119.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Context: in May 2025 we had an incident with float rounding. See KES-184.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.


## Celery

- Type-check posting and matching with `make typecheck` before asking for review.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  Tom has more history on this than anyone; check with him before changing anything in this area.
- Lloyds files go through `ledgerd/importers/lloyds.py`.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- The `ledgerd/importers/` directory holds importer modules.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Note (Sep 2025): import broke because of a slow query in rematch; fixed in KES-512.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- Note (Oct 2025): import broke because of an unpinned dependency; fixed in KES-467.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- A match is the engine's pairing of a statement line to an invoice; matched is the customer-visible status. Do not mix them.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
- Note (Nov 2025): rematch broke because of a duplicated webhook; fixed in KES-487.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Note (Nov 2025): import broke because of a Celery retry; fixed in KES-286.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.

- Context: in Feb 2025 we had an incident with an unpinned dependency. See KES-191.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Fill in the PR template's Contract field and "least sure about".
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
- Celery tasks must be safe to retry: derive an idempotency key from the business key, not the task id.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Note (Oct 2025): import broke because of a Celery retry; fixed in KES-287.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.

- Context: in May 2025 we had an incident with an unpinned dependency. See KES-289.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
- Note (Aug 2025): posting broke because of a renamed registry key; fixed in KES-446.

- Context: in Aug 2025 we had an incident with float rounding. See KES-531.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- Note (Jan 2025): rematch broke because of an unpinned dependency; fixed in KES-321.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- `ledgerd/matching/` is where matching lives.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- React components in ledger-web use CSS modules, not styled-components.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
- Note (Jul 2025): posting broke because of a renamed registry key; fixed in KES-477.
- Note (Dec 2025): import broke because of a renamed registry key; fixed in KES-430.
- ledger-web: run `npm run storybook` to check a component.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
- Try to keep things clean.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Context: in Feb 2025 we had an incident with a timezone in a statement date. See KES-255.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.


## API

- Write good tests where possible.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- `scripts/` is where script lives.
- Context: in Nov 2025 we had an incident with a timezone in a statement date. See KES-292.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- `ledgerd/api/` is where API lives.
- Note (Dec 2025): import broke because of float rounding; fixed in KES-557.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Note (Jan 2025): a nightly job broke because of float rounding; fixed in KES-212.

- Context: in Jun 2025 we had an incident with an unpinned dependency. See KES-183.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Importers: one module per format version under `ledgerd/importers/`; never rename a registry key.
- Run `make quick` for the fast suite.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- Note (Apr 2025): posting broke because of a timezone in a statement date; fixed in KES-560.
  Tom has more history on this than anyone; check with him before changing anything in this area.
- ledger-web: run `npm run storybook` to check a component.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Context: in Dec 2025 we had an incident with a Celery retry. See KES-430.
- Note (May 2025): posting broke because of a duplicated webhook; fixed in KES-537.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Format onboarding steps are in `docs/importers/ONBOARDING.md`.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Posted journal lines are immutable. Corrections are new adjustment lines.
- The importer registry is `ledgerd/importers/__init__.py`; add new formats to `FORMATS`.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- Think about performance.
- Note (Feb 2025): rematch broke because of a duplicated webhook; fixed in KES-301.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
- Think about performance.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- Context: in Mar 2025 we had an incident with a renamed registry key. See KES-249.
- The `ledgerd/tasks/` directory holds Celery modules.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
- Note (Oct 2025): import broke because of a slow query in rematch; fixed in KES-101.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- Before touching matching, read `docs/matching/README.md`.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

## Front end

- Think about performance.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Deploys go out from `deploy/heroku.yml`.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
- Context: in Feb 2025 we had an incident with a timezone in a statement date. See KES-348.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
- Be careful with money.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.

- Context: in Aug 2025 we had an incident with an unpinned dependency. See KES-501.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
- Be careful with migrations.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
- Context: in Jun 2025 we had an incident with a renamed registry key. See KES-240.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- Context: in Nov 2025 we had an incident with a renamed registry key. See KES-234.

- Context: in Sep 2025 we had an incident with float rounding. See KES-369.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- We keep functions under 30 lines.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- Never comment out a test. Delete it or fix it, and say which in the PR.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
- A match is the engine's pairing of a statement line to an invoice; matched is the customer-visible status. Do not mix them.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
- Note (Aug 2025): posting broke because of a Celery retry; fixed in KES-510.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- Note (Mar 2025): rematch broke because of an unpinned dependency; fixed in KES-459.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- `tests/` is where test lives.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- In `ledger-web`, use the `useLedgerQuery` hook for data fetching.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.

- Note (Apr 2025): a nightly job broke because of a duplicated webhook; fixed in KES-319.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
- Note (Apr 2025): rematch broke because of a Celery retry; fixed in KES-414.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- All views have integration tests.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.

- `ledgerd/matching/` contains the matching code.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Context: in Apr 2025 we had an incident with a slow query in rematch. See KES-256.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- The `ledgerd/tasks/` directory holds Celery modules.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Context: in Aug 2025 we had an incident with a slow query in rematch. See KES-509.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

## Migrations

- Note (Oct 2025): rematch broke because of an unpinned dependency; fixed in KES-113.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.

- Note (Sep 2025): a nightly job broke because of a Celery retry; fixed in KES-552.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- Money amounts are Decimal; round once per line with `money.quantize()` from `ledgerd/money.py`.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Note (Mar 2025): rematch broke because of float rounding; fixed in KES-421.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- Try to keep things clean.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Note (Sep 2025): posting broke because of a Celery retry; fixed in KES-240.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Context: in Oct 2025 we had an incident with a timezone in a statement date. See KES-265.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
- Write good tests where possible.
- Note (Aug 2025): posting broke because of a duplicated webhook; fixed in KES-236.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.

- Note (Nov 2025): rematch broke because of a slow query in rematch; fixed in KES-196.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
- Note (Jul 2025): a nightly job broke because of a renamed registry key; fixed in KES-340.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.

- Statement fixtures live in `tests/fixtures/statements/`.

- Context: in Jun 2025 we had an incident with a renamed registry key. See KES-236.
- Note (Jul 2025): rematch broke because of an unpinned dependency; fixed in KES-206.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
- Note (Jan 2025): import broke because of a duplicated webhook; fixed in KES-163.
- Context: in Feb 2025 we had an incident with an unpinned dependency. See KES-446.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Note (Jan 2025): posting broke because of a renamed registry key; fixed in KES-348.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Agent PRs on `ledgerd/matching/` and `ledgerd/posting/` need two approvals.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- Context: in Sep 2025 we had an incident with float rounding. See KES-451.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Context: in Mar 2025 we had an incident with float rounding. See KES-125.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.

- Be careful with migrations.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- Context: in Jun 2025 we had an incident with a duplicated webhook. See KES-129.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Context: in Jan 2025 we had an incident with a duplicated webhook. See KES-511.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)


## Reviews

- Context: in Mar 2025 we had an incident with a slow query in rematch. See KES-537.
- Note (Feb 2025): a nightly job broke because of a duplicated webhook; fixed in KES-417.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Try to keep things clean.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Note (Feb 2025): posting broke because of a Celery retry; fixed in KES-174.

- Note (Oct 2025): a nightly job broke because of a Celery retry; fixed in KES-212.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.

- Run `make test-fast` before every commit; `make test` runs in CI.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Context: in Oct 2025 we had an incident with a Celery retry. See KES-408.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
- Make sure the code is readable.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Context: in Feb 2025 we had an incident with an unpinned dependency. See KES-201.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Lloyds files go through `ledgerd/importers/lloyds.py`.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
- `ledgerd/matching/` contains the matching code.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- `ledgerd/tasks/` contains the Celery code.

- The importer registry is `ledgerd/importers/__init__.py`; add new formats to `FORMATS`.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
- `tests/` contains the test code.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Note (Mar 2025): rematch broke because of a slow query in rematch; fixed in KES-543.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Use `ruff` for lint; `make lint` runs it.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
- Context: in Aug 2025 we had an incident with a slow query in rematch. See KES-248.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Note (Jun 2025): posting broke because of a renamed registry key; fixed in KES-240.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Note (Nov 2025): a nightly job broke because of a Celery retry; fixed in KES-136.
- Context: in Aug 2025 we had an incident with a duplicated webhook. See KES-529.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- Run `make test-fast` before every commit; `make test` runs in CI.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Note (Jul 2025): import broke because of a renamed registry key; fixed in KES-277.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Context: in Nov 2025 we had an incident with a timezone in a statement date. See KES-172.


## History

- Write good tests where possible.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Note (Sep 2025): import broke because of a renamed registry key; fixed in KES-304.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Importers: one module per format version under `ledgerd/importers/`; never rename a registry key.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
- Note (Sep 2025): a nightly job broke because of an unpinned dependency; fixed in KES-183.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.

- Context: in Feb 2025 we had an incident with float rounding. See KES-512.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- React components in ledger-web use CSS modules, not styled-components.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
- Use `black` to format; CI rejects unformatted files.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.

- `ledgerd/posting/` is where posting lives.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.

- Money amounts are Decimal; round once per line with `money.quantize()` from `ledgerd/money.py`.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
- The `ledgerd/tasks/` directory holds Celery modules.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.

- Context: in Apr 2025 we had an incident with a duplicated webhook. See KES-483.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
- Context: in Jan 2025 we had an incident with a slow query in rematch. See KES-439.
- `scripts/` is where script lives.
  Tom has more history on this than anyone; check with him before changing anything in this area.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Note (Oct 2025): a nightly job broke because of a timezone in a statement date; fixed in KES-501.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- The `ledgerd/posting/` directory holds posting modules.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Context: in Jun 2025 we had an incident with a slow query in rematch. See KES-401.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
- Note (Dec 2025): import broke because of a renamed registry key; fixed in KES-526.

- Context: in Nov 2025 we had an incident with a duplicated webhook. See KES-312.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- Context: in Apr 2025 we had an incident with a duplicated webhook. See KES-202.
  We learned this the hard way during the 2025 month-end close, when the fix took most of a weekend.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- Context: in May 2025 we had an incident with a Celery retry. See KES-167.

- Note (Nov 2025): import broke because of a slow query in rematch; fixed in KES-530.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Context: in Jun 2025 we had an incident with a Celery retry. See KES-455.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.

- Note (Apr 2025): rematch broke because of a duplicated webhook; fixed in KES-481.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.


## Misc

- Use `ruff` for lint; `make lint` runs it.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Note (Apr 2025): rematch broke because of a Celery retry; fixed in KES-403.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
- Note (Feb 2025): a nightly job broke because of a Celery retry; fixed in KES-106.
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.
- Context: in Feb 2025 we had an incident with a duplicated webhook. See KES-202.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
- Context: in Aug 2025 we had an incident with an unpinned dependency. See KES-115.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  If in doubt, look at how the existing code does it and copy that pattern rather than inventing a new one.

- `scripts/` is where script lives.
  The reasoning is that customers reconcile against their bank statements to the penny, so any drift is visible.
  Tom has more history on this than anyone; check with him before changing anything in this area.

- In `ledger-web`, use the `useLedgerQuery` hook for data fetching.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.
- Context: in May 2025 we had an incident with a timezone in a statement date. See KES-384.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
  Ask in #ledgerd if you are unsure; someone who has been bitten by this before will usually answer within the hour.

- Never edit a file listed in `MIGRATIONS_APPLIED.txt`; write a new migration.

- Context: in Mar 2025 we had an incident with a duplicated webhook. See KES-125.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)

- Note (Oct 2025): import broke because of float rounding; fixed in KES-416.

- Note (Jan 2025): import broke because of a timezone in a statement date; fixed in KES-422.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  There is a longer discussion of this in the March 2025 retro notes, which are in the shared drive.
  This matters because reconciliation depends on it, and a reconciliation error is a customer phone call.
- Note (Oct 2025): a nightly job broke because of a renamed registry key; fixed in KES-193.
  This is important. Please read it twice, especially if you are new to the codebase or to finance software.
  (Added after a review comment on a pull request that nearly went out with the wrong behaviour.)
  See the wiki page on the matching engine for the background, which is long but worth reading at least once.


