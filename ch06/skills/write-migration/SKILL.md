---
name: write-migration
description: Create a Django schema or data migration in ledgerd safely, including the check against MIGRATIONS_APPLIED.txt, a reversible operation, and a dry run on a copy of production-shaped data.
---
# Skill: write a migration

## 1. Scope
Name the model change and the app. If the change touches posted journal lines, stop: they are immutable.

## 2. Check what is applied
Read `MIGRATIONS_APPLIED.txt`. Never edit a file listed there. Artifact: the number of the last applied migration.

## 3. Generate
Run `python manage.py makemigrations <app>`. Read the generated file; do not hand-write operations Django can generate.

## 4. Reversibility
Every data migration gets a reverse function. If one is impossible, say why in the PR and ask for a second approval.

## 5. Dry run
Run `make migrate-check`, which applies the migration to a scratch copy and reports row counts before and after.
Artifact: the row counts.

## 6. Evidence
PR description: migration number, forward and reverse tested, row counts, "least sure about".
