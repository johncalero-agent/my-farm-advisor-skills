---
name: my-farm-soil-health-dashboard
---

# Local Instructions

## Purpose

This skill generates a grower-level interactive Soil Health Intelligence Dashboard. It integrates SSURGO soil, satellite NDVI, NASA POWER weather, and CDL crop data into a single offline HTML artifact with field-level alerts and agronomic recommendations.

## Safe edit scope

Edits stay inside `my-farm-soil-health-dashboard/` unless explicitly requested otherwise. Do not modify parent `SKILL.md`, sibling skills, or root policy from a subskill task.

## Read nearby docs first

Read `README.md` first. For routing context, read `../INDEX.md` and `../../SKILL.md`.

## Local validation

After structural changes, run `./scripts/validate.sh` from the repository root. After script changes, run the generation script against the smallest available sample when dependencies are available.

## Local-delta-only reminder

This nested AGENTS.md only records instructions that differ from the parent or root files. Do not duplicate root-wide asset, vendor, or validation policy here.
