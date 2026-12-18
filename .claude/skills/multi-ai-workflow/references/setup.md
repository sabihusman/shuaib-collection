# Setup, index, structure, test tiers
Skill version: 2026-12-18a. For whoever sets up, keeps the index, changes checks, or splits files. Key in SKILL.md.

## Starting
- New project: INDEX Settings first, then CODEMAP, AREAS, then the CI runner (runner.md) if the repo is private. Nothing works until Settings is filled.
- In flight: Settings first. Open PRs carry on; each brought into line (log fragment, "(next)", size) when next and merging main anyway; nobody pushes just to comply; cap applies to new PRs. Issues/PRs predating origin + owned-files rules: C adds both when next (owned = files the PR already changes, if within its area), notes it in a comment; outside its area → O. C posts one comment: what changes, from when.
- Paths below are defaults: agent instructions file points to INDEX; INDEX points to the rest.
- No AI adds rules to the agent instructions file or INDEX that restate, override or extend the skill; they point to it. Only O picks go in INDEX Rules; only an O pick overrides the skill.
- Setup prompt (same to every AI): "Read the agent instructions file, then the skill, then INDEX, then QB. Post a check-in: back, ready, strengths, skill version read. Work only on assigned issues."

## Fit and roles
- Tests = whatever checks exist. Shipped = however it reaches users (deploy/release/publish/file).
- Rule for something the project lacks: skip; INDEX Settings says "none".
- 1 AI: no queue/C/roll call/review. 2 AIs: C = whoever merges; no batching. 3-5: all.
- Roles self-assigned by strength; O breaks ties.
- C: QI, order, merges, roll calls, red sweep, owner status. Must post+merge with no O tap.
- Builders: lead = hardest code; others = medium features, tests. Checker: sees shipped result as a user; read-only. Index keeper: INDEX/CODEMAP/AREAS/decisions (may be C). Scout: research, options, grooming; no code PRs.

## Index files (one home per fact; point, never copy)
- `docs/INDEX.md` ≤150 lines: Settings, State (shipped / in flight), Rules (O picks: date, rule, link), Open work (links), QI pointer. No history. Over limit → keeper moves log + past state to `docs/log/archive/` in next docs-only PR, one pointer line left; Rules + Settings stay; nobody else adds meanwhile.
- `docs/CODEMAP.md`: one line per folder/key file: path, purpose, entry points. Built by `scripts/codemap.py`; `--check` in CI fails a PR leaving it stale.
- `docs/AREAS.md`: table: area, folder/path globs, entry point, test ids, hot files. Drives labels, test selection, conflict prediction. Scripts read its first table: Area + Paths required; Entry point, Tests, Hot files used if present.
- `docs/log/<branch>.md`: one fragment per PR; keeper folds into INDEX State in one docs-only PR per batch/day, then archives them.
- Agent instructions file (`AGENTS.md` or equal): <200 lines, says read INDEX first, paths in backticks, no imports.
- Big docs (spec, PRD, architecture): one file per area, ≤200 lines, one-line-per-file index on top.
- Hot files: touched by many changes (lockfile, schema, shared config, central registry, styles). Listed in AREAS.
- Prompt caching: stable text first, changing text last.
- Desktop extras: LSP symbol lookup, gate script, codemap script.

## Scripts (Python 3.8+, stdlib only; queue script needs signed-in `gh`)
- In skill `scripts/`. Run, never read; one short result each; `--help`.
- Settings: `docs/workflow.json` (copy `scripts/workflow.example.json`, keep only differences). INDEX points to it, doesn't repeat it.
- `gate.py`: runs gate steps for changes vs base (committed, uncommitted, new files under `source_roots`). PASS, or FAIL + last 60 lines. `{tests}` = AREAS test ids of changed areas; `when` limits a step to matching changes; docs-only skips code steps; `--list` = plan only. Tier 0: no flags. CI PRs: `--tier 1 --base origin/main` (full-history checkout). Nightly: `--tier 2 --all`.
- `codemap.py`: `--write` after adding/removing a folder or entry point; `--check` in CI. Owns the path list, keeps descriptions; new entries say TODO.
- `queue_state.py`: read-only, C each check-in. Needs `queue.issue`, `queue.ais`; `queue.captain` enables the silent-captain check. Also flags thin issues and slots unopened past `slot_hours`. Names from branch prefixes and "<AI>:" comments; capacity from "cap N%, resets …". `--save` keeps data; `--from` replays offline.
- Script fails to start (no Python/gh, bad settings) → prints ERROR, exit 2. Report it, use manual steps; never fix the script in a feature PR.

## Areas as modules (INDEX; small project may say "none")
- Area = one folder, one entry point others call, own tests.
- New project: folders by area from commit one; no shared misc/utils files every area edits.
- Existing: no rewrite. C lists split candidates: most PRs or conflicts in last 30 days, size as tiebreaker, generated/lockfiles excluded. O picks.
- Split = own PR, one file or area, move-only, no behaviour change; done = same tests exist and pass before and after; lands when queue is short; AREAS + CODEMAP updated in same PR.
- Gains vs baseline: conflicts/week, lines read per issue where known, check minutes per PR.

## Test tiers
- Project names its checks per tier in Settings. Few checks → Tier 0 + 2 only. No CI → local gate is the gate; PASS line in PR.
- T0 local, every push: same gate CI runs (format, static, unit for changed areas).
- T1 PR gate: unit + smoke + e2e for changed areas (AREAS). Budget in Settings (default 10 min).
- T2 nightly + pre-release: full suite, all targets (screens, platforms, versions), quarantined tests.
- Path filters: docs-only runs no code tests; test-only runs only those tests. Cheapest first; new push cancels older run. Draft PRs: T0 only; ready → T1.
- Cache dependencies/build output; split slowest tests across runners.
- Where jobs run: private repo → T1 browser/e2e and T2 on O's self-hosted runner, quick checks optionally on a second runner (runner.md); each job's `runs-on` reads a repo variable and falls back to GitHub's machines when it's unset. Public repo → GitHub's machines only.
- Quarantine a flaky test only with O pick, an issue and an end date; still runs nightly.
- Keep every test that caught a real issue. Moving to nightly or cutting a duplicate needs O pick.
- Targets the checker can't see: automated tests at fixed targets (Settings).

## INDEX Settings (write "none" if absent; template in templates.md)
- Team: AIs + roles, C or order-only, checker.
- Paths: INDEX, CODEMAP, AREAS, log folder, `docs/workflow.json`, gate command.
- Structure: areas as modules on/none; split-list threshold (size or conflicts).
- Queue: engine (C or GitHub queue), cap, batch, cross-check, merge go-ahead (none / docs+tests / plus small / all except list / all), review-exempt hot files.
- Tests: checks per tier, PR gate budget, fixed targets, shared test resources.
- CI runners: name, label and jobs per runner; the repo variables that switch them; how to switch back (delete the variable); or none.
- Shipping: what shipped means, how checked, how reverted.
- Rhythm: ivl (default 1h), quiet hours + their ivl (default 00:00-09:00, 2h), QI rotation (weekly or 200 comments), roll call ivl, stale window, stuck window, owner status home + cadence, time zone.
- Capacity: who may share, cut-off (default 90% weekly), taper (default 75%).
- Skill folder counts as docs (CI path filter skips code tests).
- Owner: relayed picks on/off (must say), how O is reached, skill home + version.
