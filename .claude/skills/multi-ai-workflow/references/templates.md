# Templates
Skill version: 2026-12-18a. Copy only the one you need; don't read the rest.

Issue:
```
Origin (owner brief / pick link, or the bug it fixes):
Goal:
Limits (do not touch):
Owned files (paths or globs this issue may change):
Acceptance criteria (size m; numbered, each one checkable):
  1.
Read these (file + heading or line range, decision links):
Evidence (links C can open from GitHub; no local files or chat screenshots: commit or embed):
Done means (test or check that proves it):
Area / hot files touched:
Depends on:
Labels: for-<ai>, area:<name>, size:<s|m|l>, p<0-2>
Size: s | m | l    Priority: p0 | p1 | p2
Report back: done / PR / checks / next
Privacy: no secrets, emails, full names or private data
```

Queue issue body:
```
Queue: open | closed    Checked: <time>    Previous: #<old queue issue>
Carried over: <open owner questions, unanswered acks, handoffs> | nothing
Order: 1. <PR> (<AI>)  2. ...
Red: <PR> -> fixer <AI>
Review: <PR> -> <AI> (before | after merge)
Parked: <PR> (<reason>, owner asked <time>)
Next slot: <branch> (<AI>) | none
Ready, not opened: <branch> (<AI>)
Locks: <resource> <AI> <start>-<end>
Released: <AI>, <AI> (nothing left needs them)
Paused: <AI> until <time, tz>, holding <job>, branch <name>; ...
Pending owner paste: <AI>: <what> (written <time>)
Capacity: <AI> <used %>, resets <date time> (reported <time>) | unknown | at cut-off, no new work
```

Owner status:
```
Owner status, checked <time>
Needs you: <decision> (<age>) A ... / B ... <link>   | nothing
Done: merged <titles> | shipped <what> | verified <what>
In progress: <AI> #<issue>: <done so far>, <left>, ETA <time> (moved | unchanged)
Stuck or at risk: <what, why, what happens next>   | nothing
Next: <what merges or starts next>
```

Log fragment (`docs/log/<branch>.md`):
```
(next) <what changed, one line> | files: <paths> | tests: <ids run> | shipped check: yes/no
```

INDEX Settings:
```
Team: <AI>=<role>, ...   Captain: <AI> | order-only   Checker: <AI> | none
Paths: INDEX docs/INDEX.md | CODEMAP ... | AREAS ... | log ... | scripts settings docs/workflow.json | gate: python <skill folder>/scripts/gate.py
Structure: areas as modules on | none   split list: files over <lines> or in <n> conflicts per month
Queue: engine captain | github   cap 3   batch 3 | none   cross-check on | off   merge go-ahead none | docs-tests | small | all-except <list> | all   review-exempt hot files <list> | none   slot timeout 2h
Tests: T0 <checks> | T1 <checks> | T2 <checks>   budget 10 min   targets <list> | none   shared resources <list> | none
Runners: <name> label <label> (<jobs>) | switch: repo var <VAR>=<label> | fallback: delete the var | none
Shipping: <what shipped means> | check: <how> | revert: <how>
Rhythm: work check-in 60 min, quiet hours 00:00-09:00 every 2 h   queue issue rotation weekly <day> or 200 comments   roll call <interval>   stale <window>   stuck <window>   owner status: <home>, <cadence>   time zone <tz>
Capacity: sharing on | off per AI   cut-off 90%   taper 75%
Owner: relayed picks off | on   reached by <how>   skill home <where>, version <line>
```
