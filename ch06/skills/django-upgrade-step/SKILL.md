---
name: django-upgrade-step
description: Remove one Django 3.2 deprecation from one app ahead of the Django 4.2 upgrade, in a phase small enough to review, with the deprecation warning count before and after.
---
# Skill: one Django upgrade step

## 1. Pick one deprecation and one app
Artifact: the warning text and the count of occurrences in that app.

## 2. Change
Fix only that deprecation in only that app. Never touch applied migrations.

## 3. Verify
`make test-fast`, then the warning count again. Artifact: before and after counts.

## 4. Hand off
Write HANDOFF.md if the session is past 40% of the window. Start the next step in a fresh session.
