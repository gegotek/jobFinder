---
name: implementation-planning
description: Write an implementation plan for one JobFinder milestone slice before any application code. Use when the user asks to plan implementation, start a milestone, or plan the next slice.
---

# Implementation Planning

## Goal

Produce a plan for one slice of the current milestone that another agent can implement test-first.

## Required context

- `docs/05-roadmap.md` (current milestone and its "Done when")
- The docs that slice relies on, using the map in `AGENTS.md`
- Existing modules and tests when the repo already has them

## Procedure

1. Read the current milestone. When the user names a later milestone, stop and say which milestone is still open.
2. Name the docs the slice relies on.
3. Split the slice into vertical steps. Each step names the seam, the failing test, and the files. Execution of a step uses the `tdd` skill.
4. Stop before application code. The plan waits for the user to accept it.

## Constraints

- One milestone slice.
- The plan is the session output. `docs/05-roadmap.md` stays the roadmap. Add a file under `docs/` only when the user asks for one.
- Leave `docs/superpowers/` uncreated.
- This skill does not install dependencies or scaffold the app.

## Done when

- The plan names the milestone, the docs, the steps, and the milestone's "Done when" check.

## Output

### Milestone

Current milestone id and the slice this plan covers.

### Docs

Paths the slice relies on.

### Steps

1. Seam, failing test, files.

### Out of scope

What this slice leaves for a later slice.

### Verification

How the milestone's "Done when" will be checked.
