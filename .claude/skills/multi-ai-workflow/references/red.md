# Red PR
Skill version: 2026-12-18a. Read when your PR is red, CI failed, or it conflicts with main. Key in SKILL.md.

- Fix unasked: read failed step; say on PR whether it's this PR or main; fix, push; comment failed tests + change.
- Flaky: 1 rerun max; 2nd fail is real.
- Infra failure (job never started, or setup step outside repo failed: runner, registry, network, billing): not a rerun or fix attempt. Don't rerun; tell C once on QI.
- Same test red on 2+ unrelated PRs = main broken. Don't touch it in your PR; C names one fixer.
- 2 fix attempts; still red → failure + lettered options on QI, label `needs-owner`.
- Fix needs a pick (wording, layout, rule clash) → stop, options to O. Never guess a pick.
- Conflicted, not next → mark "conflicted, tests not run". Next → merge main in first.
