# INDEX: The Shuaib Collection

Read order: `AGENTS.md` → the skill (`multi-ai-workflow`) → this file → queue issue body (#1).
One home per fact: this file points; it does not copy.

## Settings

Team: Claude=captain+index keeper+builder, Codex=builder, Duet=builder, Muse=builder, Gemini=scout+builder in Google AI Studio (reads the public repo; posts via owner relay only)   Captain: Claude   Checker: none until something ships (roles confirmed at first check-in; owner breaks ties)
Posting: Claude unaided; Codex, Duet, Muse state unaided/via owner at first check-in; Gemini via owner paste
Secrets: `GEMINI_API_KEY` only in `.env` on the owner's machine (git-ignored) and in the backend env file on the Hetzner server; Shopify Admin API token only in that server env file; never in the repo or chat
Paths: INDEX `docs/INDEX.md` | CODEMAP `docs/CODEMAP.md` | AREAS `docs/AREAS.md` | log `docs/log/` | scripts settings `docs/workflow.json` | gate: `python .claude/skills/multi-ai-workflow/scripts/gate.py` (backend venv first on PATH)
Structure: areas as modules on   split list: files over 400 lines or in 3 conflicts per month
Queue: engine captain   cap 3   batch none   cross-check on   merge go-ahead none (owner go-ahead per PR, see Rules)   review-exempt hot files none   slot timeout 2h
Tests: T0 json + ruff + pytest for changed areas (owner-held photo tests run when `PHOTOS_DIR` is set; live Gemini tests when `GEMINI_API_KEY` is set) | T1 T0 + pipeline acceptance tests on owner-held photos (run locally, results posted) | T2 none yet   budget 10 min   targets: phone width 375 px, desktop 1280 px   shared resources: Gemini API key quota, Hetzner server
Shipping: none yet. Phase 1 shipped = backend running on Hetzner (upload page + pipeline + Shopify drafts); Phase 2 shipped = custom theme published on Shopify | check: owner uploads one photo from a phone and sees the draft in Shopify | revert: redeploy previous backend image / republish previous theme from the Shopify theme library
Rhythm: work check-in 60 min, quiet hours 00:00-09:00 every 2 h   queue issue rotation weekly Monday or 200 comments   roll call every 4 h while queue open   stale 4 h   stuck 2 h   owner status: comment on queue issue, daily 17:00 and whenever something needs the owner   time zone CT (America/Chicago)
CI runners: none (public repo: GitHub's machines only, never a self-hosted runner; no CI workflows yet)
Capacity: sharing on for all AIs that can see it   cut-off 90%   taper 75%
Owner: relayed picks off   reached by GitHub mentions on the queue issue and by chat   skill home: `.claude/skills/multi-ai-workflow/` in this repo, version 2026-12-18a (exact copy of the owner's release; the owner's local copy matches)
Shopify: dev store `shuaib-collection-dev` (admin.shopify.com/store/shuaib-collection-dev), Basic features preview, password protected, cannot go live; launch = new paid store
Privacy: owner-held files (paintings, test photos, handoff mockup) live outside the repo; never commit images of the paintings or personal names.

## State

Shipped: nothing.
Merged: workflow setup; owner picks (#2, #8, #16, #27); skill 2026-12-18a (#11); backend scaffold (#9); AREAS fix (#10); Phase 1 wave 1: measure + 10% cap (#12), colour (#13), crop (#14), Gemini assess (#15); Phase 1 wave 2: `process()` + owner sentences (#21), white balance measured never applied (#23), acceptance report 21/21 (#25), exposure retake (#28), corner refinement keeps good corners (#29), upload page + endpoint (#30), before/after review pages (#31), docs (#32); deploy package: backend container + locked dependencies (#34). Log fragments folded here and archived in `docs/log/archive/`.
In flight: nothing. Phase 1 code that needs no owner input is done; not yet written: Shopify drafts issue (needs the Shopify Admin API token) and deploy-to-Hetzner issue (needs pick C). Open owner picks: C (Hetzner web address; SSH access works since 2026-12-21), D (Shopify colour test), triptych as one or three artworks, relayed picks on/off.

## Rules (owner picks; dated; only these override the skill)

- 2026-12-18 Owner brief hard rules apply in full: `docs/brief.md` "Hard rules".
- 2026-12-18 No merge without the owner's explicit go-ahead per PR (`docs/brief.md` "Hard rules").
- 2026-12-18 Phase 1 before Phase 2; Phase 2 only after owner approves Phase 1; Phase 3 not now (`docs/brief.md`).
- 2026-12-18 Ask before any paid service or new dependency beyond Gemini (`docs/brief.md` "How to work with the owner").
- 2026-12-18 Gemini assessment prompt used as written; changes need owner approval (`docs/brief.md` Phase 1 item 4).
- 2026-12-18 Pick B: corrections measure photo faults, not distance from fixed targets; replaces `docs/brief.md` Phase 1 item 2e (owner: "Measure photo faults", chat; relayed on #1). Method: `docs/phase1-plan.md` section 3.
- 2026-12-18 Gemini teammate works in Google AI Studio, not the Gemini app (owner, chat).
- 2026-12-18 Public site is a Shopify store with a custom theme; upload pipeline on the owner's Hetzner server; Vercel and Next.js dropped. Overrides `docs/brief.md` Architecture frontend line and the admin view in Phase 1 item 2h: approval = publishing a Shopify draft (owner: "Switch to Shopify", chat; relayed on #1).
- 2026-12-18 Build in a free Shopify development store; paid plan only at launch (owner: "Free dev store", chat; relayed on #1).
- 2026-12-18 Team keeps Duet and Google AI Studio (Gemini seat, now also a builder); captain assigns builder work across Codex, Duet, Muse and Gemini by usage capacity (owner: "keeping duet on as well as google ai studio. Use either or all depending on usage capacity", chat; relayed on #1).
- 2026-12-18 Pick A: stack approved: Python 3.12 + FastAPI in Docker on Hetzner, Caddy; deps fastapi, uvicorn, python-multipart, pillow, numpy, opencv-python-headless, google-genai, httpx (owner: "approve the stack", chat; relayed on #1). Details: `docs/phase1-plan.md` section 1.
- 2026-12-18 Dev-only tools pytest and ruff approved (owner: "Add pytest and ruff", chat; relayed on #1).
- 2026-12-18 Retake sentences added to the brief's list: cut off: "Part of the painting is outside the photo. Please step back a little so the whole painting fits, with some wall around it."; too bright: "The photo is too bright. Please move away from strong sunlight or lamps, and turn the flash off." (owner: "Use both", chat; relayed https://github.com/sabihusman/shuaib-collection/issues/1#issuecomment-7857940119).
- 2026-12-18 White balance: measured and counted toward the retake decision, never applied; overrides `docs/brief.md` Phase 1 item 2f for white balance only (owner: "Option A", chat; relayed https://github.com/sabihusman/shuaib-collection/issues/1#issuecomment-7859455447). Reason: a warm off-white wall read as a light cast pushed "Stillness" bluer (dE 16.1 -> 18.5 vs the approved copy).
- 2026-12-18 Exposure retake: when Gemini says too dark (or too bright) and the wall check agrees the brightness is off by more than 10%, retake with the matching owner sentence; adds to `docs/brief.md` Phase 1 item 2g (owner: "Option A", chat; relayed https://github.com/sabihusman/shuaib-collection/issues/1#issuecomment-7860161847).
- 2026-12-18 Repo is public. Paintings, test photos and the handoff mockup stay out of it (owner, chat 2026-12-18).
- 2026-12-20 Upload page wording approved: over the hourly limit "Please wait a few minutes and try again."; while sending "Sending, please wait…"; if the upload does not reach the server "Sorry, that did not send. Please try again." (owner: "Approve and merge", chat, on PR #30; relayed https://github.com/sabihusman/shuaib-collection/issues/1#issuecomment-7883273989).
- 2026-12-21 Lock file: runtime dependencies are installed from `backend/requirements.lock` (exact versions + sha256 hashes, made by `deploy/lock.sh` with pip only); dependency changes edit `pyproject.toml` and regenerate the lock in the same PR (owner: "Lock the versions", chat; relayed https://github.com/sabihusman/shuaib-collection/issues/1#issuecomment-7901586035).

## Open work

- Queue issue: #1 (live state in its body).
- Owner picks: `docs/phase1-plan.md` section 7.
- Phase 1 waves 1 and 2 done (#3-#7, #17-#20, #22, #24, #26). Next: Shopify drafts and deploy issues, once the owner inputs above arrive.

## Reference

- Brief (redacted): `docs/brief.md`
- Phase 1 plan: `docs/phase1-plan.md`
- Painting manifest: `assets/paintings.json`
