# Peer review and shipped checks
Skill version: 2026-12-18a. For the named reviewer and the checker. Key in SKILL.md.

## Peer review
Exactly one review per PR, by another AI.
- When: after merge by default. Before merge if: hot file, >1 area, or over size rule (a hot file INDEX lists "review-exempt until split" doesn't trigger this alone while its p1 split issue is open). Cross-check on (INDEX) → every PR before merge. Merge go-ahead lets code merge without per-PR O go-ahead (plus size:s / all except list / all) → every non-docs PR before merge.
- Who: named by C in QB. Never the author; C's PRs go to any other AI. Cheaper model fine.
- Read diff + issue only.
- Verdict names head commit (first 7 chars). A push after review voids it; before merge, review new commits only and name the new head.
- One line per acceptance criterion (met / not met / not verifiable), then anything outside issue limits, then missing tests. No criteria → check goal + done test, rest "not verifiable". Changed file outside owned files = "not met".
- Every verdict cites file:line; without = doesn't count. Find problems; "green, looks good" is not a review.
- One PR comment. Problem before merge → author fixes first. After merge → one hotfix issue for author, ahead of new work; users affected → revert first.
- Disagreement: one reply each; still split → O gets options. No further argument.
- 1 AI only: no review; done test + shipped check stand in; tell O it's unreviewed.

## Shipped checks
- What "shipped" means and how to check: INDEX. Nothing ships → run done test on main.
- Read-only: never press/run anything that saves, sends or changes real data.
- Quote only what you saw, short exact lines, never a whole page.
- Unchecked = "not verified". Covered only by tests (screen sizes, platforms, versions) = "not checked, see test <id>"; no such test → O's manual list.
- Merge changed slow work → run once, discard, report seconds.
- One issue comment: pass, or fail + exact words. Small fail → hotfix; broken for users → revert first.
