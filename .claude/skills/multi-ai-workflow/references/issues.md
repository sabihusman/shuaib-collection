# Issues and backlog
Skill version: 2026-12-18a. For issue writers/groomers (Scout, C). Key in SKILL.md. Template: templates.md.

- One owner per issue. Labels: `for-<name>`, `needs-owner`, `blocked`, `ship-check`, `not-ready`, `area:<name>`, `size:s|m|l`, `p0|p1|p2`.
- Body stands alone: builders share no context, so the issue body is the whole brief. Comments never replace it; edit the body.
- Ready (every size) = labels set (none → not ready), origin (O brief/pick link or bug it fixes), goal, limits, owned files (paths/globs), numbered acceptance checks (s: ≥1), done test, depends-on, size + priority, report-back line, privacy line, evidence C can open. m adds: read-these pointers, area, hot files. Missing anything → not ready; Scout or author fixes before assignment.
- Pre-post checklist (author, before posting or marking ready):
  - Every link and file opens for C from GitHub alone. Local paths, chat screenshots, private mockups don't count: commit the asset to a repo branch and link it, or embed it as text/table in the body.
  - Labels set; size + priority filled.
  - Scope fits one PR; larger → separate issues.
  - Re-read the body as if it were all you had.
- Two open issues never own the same file; second waits or is ordered after.
- Self-contained: builder needs only the issue + lines it points to (one file + heading/line range each, never a whole doc).
- 1 issue = 1 PR = 1 area, ≤~400 changed lines. Size picks the track:
  - s (fix, tweak, one file): full ready list, kept short; straight to a builder.
  - m (one feature, one area): full template with criteria.
  - l (several areas or new design choice): short spec first (goal, lettered options, O pick, areas), then split into s/m issues in order. Shared interfaces (names, inputs, outputs) written in the spec before the split; changing one after building starts needs a spec line + notice to every affected issue. Nobody builds from an l issue.
- Change reaching inside another area: named in the issue, or one issue per area.
- Decisions: lettered options, each with what it enables and gives up.

## O brief (one message, several asks)
C splits it before anyone builds: rules (no code) → INDEX Rules; work → one sized issue per item, ordered by depends-on, hot-file restructures after the current queue. C replies with the split in one comment, noting where it replaces an earlier pick. Unclear item or clash with a recorded decision → back to O with options.

## Readiness check (before assigning a batch from one spec)
One AI (Scout or C), one comment confirming: every spec criterion covered by an issue; no two issues contradict or share a hot file unordered; depends-on has no loop; each issue has a done test. Gaps → Scout; clash needing a pick → O.

## Change of course (requirement or recorded decision changes mid-flight)
1. C closes the queue. 2. C lists every affected open issue, branch, PR with options each: finish as is / rework / drop. 3. Affected AIs stop at next commit and wait. 4. O pick → INDEX Rules; issues rewritten; queue reopens.
