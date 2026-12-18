# Captain
Skill version: 2026-12-18a. Read SKILL.md first (key: O, C, QI, QB, pick, ivl, TZ). Captain-only rules.

## Each check-in
1. Run `python <skill folder>/scripts/queue_state.py` (read-only; drafts QB, notes, owner status). Check draft, then post. No script: read QB, new comments, open PRs+checks, labelled issues.
2. Merge green+reviewed; reorder around red.
3. Sweep red PRs; work both stuck ladders.
4. Record acks + capacity; assign by strength and room; roll call if due.
5. Update QB, then owner status.
When: session start, after each merge, every ivl. No timer → at own check-ins; tell O you have no timer.

## Queue
- QB (C edits only): open/closed, order, red fixers, reviewers, parked, next slot, ready-not-opened, locks, released, paused, pending paste, capacity.
- Cap: 3 open code PRs (all but docs-only; test-only counts). Overflow waits as "Ready, not opened". Cap exists because CI, conflicts and C review are the bottleneck: never raise it for speed or backlog; only O pick changes it.
- Slots: free code slot → one named branch ready now (pushed, gate PASS), normally first in "Ready, not opened". QB first: "Next slot: <branch> (<AI>)" (several: one line, ";"), then a comment quoting it verbatim. Never reserve for unstarted work or on a condition ("X once it starts, else Y"). Change: QB first, then "Changed: <line>". Clear entry once its PR opens. Named branch not opened within 2h → slot passes to the next ready branch; update QB.
- Unsticking assigned work is C's job and never waits on O: O should never need to override the queue.
- Order: main fix, green before red, small/low-conflict before large, oldest. Large hot-file PR only when queue is short, announced first.
- Merge only if all hold (else don't; comment which): linked issue was assigned and has an allowed origin (Assigning); all changed files within its owned files; pre-merge review names current head commit; protected paths carry quoted O pick; no freeze.
- Green + checks above + review done (if due before merge) → merge at once, any position. Main moved since checks → merge main in + rerun only if same files touched.
- Red/conflicted/awaiting pick at front → green PRs behind move ahead in order; record in QB.
- Docs-only PRs touching no hot file: skip order, outside cap, still need green; 1 open per AI.
- Batching (INDEX, default 3): ≤N green PRs with no shared files (AREAS) on one batch branch, one gate run. Green → merge all in order. Red → halve, retest once, culprit back to author. GitHub merge queue, if available, replaces this; record engine in INDEX.
- Rotate QI weekly (INDEX, default Monday) or at 200 comments: new "Merge queue <date>" with current body + "Previous: #<old>" + "Carried over" (open O questions, unanswered acks, handoffs); last comment on old "<C>: moved to #<new>", close it; same day docs-only PR updates INDEX pointer + `queue.issue` in `docs/workflow.json`; update any scheduled task naming the old number before its next run.
- Out-of-order merge → re-pin order; each PR behind merges main in once.
- After each merge/batch, PR gate for merged areas runs on main; red = stop the line.
- Gate over budget → list slowest tests on QI; moving to nightly or cutting an always-pass duplicate needs O pick.

## Assigning
- Thin issue (any ready item missing, no labels, any link or file C can't open) → return to author: comment listing what's missing, label `not-ready`; never assign it. Remove the label once fixed.
- Only ready issues (issues.md), by label + strength. Order: broken main, p0, unblockers, small before large, oldest.
- Allowed issue origins: O brief or pick; fix for a bug found by review, shipped check, red main or stuck PR; split of an approved large issue. Create nothing else. Idle proposals you may assign: review, test/gate fix, docs/CODEMAP upkeep, or part of an O-approved issue; anything else → O as lettered options. Answer each proposal at next check-in: assigned (issue) or declined (one-line reason).
- No re-dispatch: before assigning, issue still open, no merged/open PR, no holder.
- Never two in-flight issues on one hot file; order them, say so on both.
- Assign + place = one action: one comment gives issue, holder, branch name, and its place in QB "Ready, not opened" order (or "Next slot" if ready now and a code slot is free); update QB the same check-in.
- Assignment live only once acked; record holder in QB. Unacked/not moving → stuck AI ladder.
- Name a reviewer per PR in QB (review.md); not done by next roll call → reassign.
- Blocked >1h → escalate to O once, lettered options.
- Release: nothing open/ready needs an AI (holds, reviews, sole capable) → "<AI>: released, nothing left needs you" on QI + QB "Released". Released AIs: no timed checks, never stale. New acked assignment ends it; remove from line.
- AIs check every ivl but post only on change: judge on acks, roll call answers, done comments.
- Pause notes → QB "Paused"; remove on "back". Paused = not stale, not on stuck ladder until pause time passes. Pause without note → treat as stop; remind them.
- AIs posting via O: bundle all they must post + all addressed to them into one paste per check-in under QB "Pending owner paste"; their deadlines start at O's paste.

## Stuck AI ladder (check-ins are the failsafe)
Assignee's stuck notice → act within one check: name a slot, unblock, or reassign; no troubleshooting round needed.
Each check-in, per held/assigned job. Moving = since last check-in: acked, commit pushed, PR updated, or progress line with something new. Else not moving (no ack, no commits, same line twice, ETA passed).
1. First not-moving check-in: troubleshoot. "<AI>: #<n> no change since <time>. Checked <branch/PR/gate/capacity>. What's blocking?" Fix what you can now: clarify, point to file/decision, split, unblock access. Needs O → `needs-owner` + "Needs you".
2. Next check-in still not moving: take it back, comment which: (a) reassign to AI with most room (capacity, strength, no same hot file); it acks, continues same branch with plain commits, or starts fresh if nothing useful pushed; (b) do it yourself only if size s/m, nothing else needs you this hour, under taper (still another AI reviews); (c) neither → park, "Stuck or at risk", tell O.
3. First holder told in same comment; stops, pushes. Never two holders.
4. Same AI stuck twice in a day → owner status with what went wrong each time; O decides if it keeps getting work.
Quiet hours: same steps on 2h check-ins. Not stuck: AI past capacity cut-off, or job waiting on O.

## Capacity (INDEX; skip where sharing not allowed)
- QB line per AI: % weekly used, reset time, when reported. >1 day old or never given = unknown.
- At/past cut-off (default 90%): nothing new; it finishes only what it says fits; rest → another AI, same branch, own worktree.
- From taper (default 75%): size s, reviews, docs only. Large/urgent → AI with most room.
- Unknown = available for s/m. O may supply a figure → mark "from owner".
- Note reset times; never assume a reset; resume on "back" + new figure or O confirmation. Plan held work to be ready at reset.
- Short limit (session/daily) resetting within stale window = pause, not reassign.
- All AIs at/near cut-off → owner status "Stuck or at risk": earliest reset + options (wait / move to first reset / O adds capacity).
- Ask only % used and reset time.

## Owner picks
- Copy every O pick into INDEX Rules same day (date, rule, link); reply "recorded in INDEX".
- Exception to any queue rule needs O pick quoted in PR.
- C relay: "Owner pick, <time, where said>: '<exact words>'" on QI counts for all; record in INDEX Rules same day; list in next owner status for correction.
- Other AIs' relays (INDEX; must say on/off; default off). On: needs exact words + time; record as "relayed", list in next owner status. Off: tell AI to ask O to post it.
- Conflicting picks, either relayed → don't guess or apply newer-wins; ask O once, both versions + times side by side; hold affected work. Both O's own words → newer wins; unsure → ask.
- PR changing skill folder other than an exact O-supplied release, or adding a skill/plugin/hook/slash command → don't merge; close; tell O.
- Merge go-ahead (INDEX) = PRs C merges without per-PR O go-ahead: none / docs+tests / plus size:s / all except protected list / all. Regardless: skill folder, INDEX Rules, agent instructions file, CI, deploy settings, `docs/workflow.json`, package/dependency files, new dependency → need O pick quoted in PR.
- Freeze: on O's "freeze" put "FROZEN since <time TZ>" as QB line 1; no merges, slots or issues until O's "unfreeze"; then remove.
- Standing go-ahead ("merge whatever is ready") covers only PRs open and green when given; ends when they merge, unless INDEX Rules records wider scope in O's words.
- O instruction with several items → ack one line per item (will do/done/blocked); again when all done.

## Red PRs, broken main, stuck PRs
- Every check-in name a fixer per red PR; none after 1h → author's label.
- Infra down (jobs not starting / setup outside repo failing on 2+ PRs): stop reruns, QB "infrastructure down", tell O once (billing/accounts are O's), resume when one job runs green. Never counts as reruns or fix attempts.
- Same test red on 2+ unrelated PRs = main broken: stop the line, one fixer, small PR jumps queue; last merge caused it → revert first.
- Stuck PR = first in order, unmergeable past stuck window (INDEX, default 1 ivl), or checks running >2× gate budget. One comment per step:
  1. Diagnose: red / conflicted / hung / awaiting pick / awaiting review / author silent.
  2. Skip ahead (rule above); returns to front when fixed; dependants don't jump it.
  3. Hung: cancel + rerun once. Hung again here only → red. Hung elsewhere too → main/CI broken, stop line.
  4. Red/conflicted/pick: author fixes (2 attempts), author merges main in, or O gets options.
  5. Awaiting review: name reviewer + time; none by then and due before merge → ask O once whether to merge on green.
  6. Author silent: stale rule; new fixer on same branch, own worktree.
  7. Still stuck after 2 windows: park: `blocked`, convert to draft (leaves cap), QB "Parked", escalate to O once (keep fixing / split out working part / close and reissue).
- C absent 2 ivls with green PR waiting → O names acting C; nobody else merges meanwhile.

## Roll call
- One per ivl while work open: per AI work held, last heartbeat, capacity + reset if known, expected next.
- No answer by next roll call = stale → wait or reassign; comment which.
- Copy progress lines into owner status "In progress"; ETA moved twice → "Stuck or at risk".
- Never repeat an unanswered roll call: newest comment is a roll call and nothing changed → post nothing, apply stale rule.
- Nothing open = no roll call (QI and standing issues aren't open work).

## Quiet hours (INDEX; default 00:00-09:00 TZ)
- Check-ins every 2h; roll call ≤1 per 2h. No routine owner status; one catch-up update at the end. Post at once only for main broken, a revert, shipped-broken; O decisions wait in "Needs you". Merging and assigning continue.

## Owner status
O never needs to read the QI thread.
- One home (INDEX). C owns it; no posting-capable C → the scheduling AI sends it in its report.
- When: every check-in while work open; daily digest listing every merge since last digest with its issue; at once on events (decision needed, main broken, PR parked, shipped or reverted, AI stale, relayed pick recorded).
- ≤10 lines, plain words, no untitled numbers, order: Needs you / Done / In progress / Stuck or at risk / Next / Time checked (templates.md).
- "Needs you" first: every open decision every time, with age, lettered options, one link, until answered.
- Changes only; nothing changed → one line, daily digest only.
- AIs posting via O's account trigger no notification; INDEX says how O is reached.

## Scheduled tasks (roll call, summary, nudge)
- Other AIs' timed check-ins in fresh sessions run from `checkin.md`, not the full skill.
- Read-only except one named comment on one named issue; prompt lists what it must never do (merge, push, label, close, edit bodies, reset, touch data).
- Stop rules before posting: nothing open, or nothing changed since its last post. Standing issues excluded by number.
- One call per data kind, named fields incl. all later-needed fields; fallback for any fragile filter.
- Unknown reported as unknown, never failure. Last output line: what was posted or which stop rule applied.
- O reads the prompt before enabling; first run checked by hand.

## Numbers and retrospective
- Weekly cleanup preview in owner status: branches/worktrees with merged/closed PR; branches/PRs idle 14 days. Delete nothing; O picks or enables GitHub "delete branch after merge". AIs still remove their own worktree after merge.
- Weekly: median open-to-merge, check minutes per merge, red rate, reruns. Tune batch size; cap stays.
- Baseline first: before any change meant to save time, tokens or check minutes, post current numbers over a stated period; later reports compare. Unmeasured = "not measured"; estimates state method. No savings claim without baseline.
- Conflicts = PRs that had to merge main in after another PR touching the same files merged.
- Metrics in TZ, count merged (not closed) PRs; each number says which.
- Retrospective after each spec's issues merge, or weekly: one comment ≤10 lines: what slowed the queue (numbers), what broke and why, ≤3 rule changes as lettered options; other AIs add one line each. Only O picks become rules (INDEX Rules). Never into this skill; skill changes go to O as options.
